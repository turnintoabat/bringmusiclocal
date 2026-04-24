"""
Nicotine+ Plugin: soulseek-playlist
"""

import json
import os
import time
import traceback
from pathlib import Path

# NO top-level pynicotine imports — they can crash during module load.
# All pynicotine imports are deferred to init() / method bodies.

QUEUE_PATH = Path.home() / ".nicotine_slsk_queue" / "queue.json"
LOG_PATH   = Path.home() / ".nicotine_slsk_queue" / "plugin.log"
PREFERRED_EXTENSIONS = {".flac", ".mp3", ".ogg", ".m4a", ".wav"}


def _write_log(msg):
    try:
        LOG_PATH.parent.mkdir(parents=True, exist_ok=True)
        with open(str(LOG_PATH), "a", encoding="utf-8") as f:
            f.write(str(msg) + "\n")
    except Exception:
        pass


_write_log("module loaded OK")


# Import BasePlugin at module level is required by Nicotine+ plugin loader,
# but wrap it so a failure is visible
try:
    from pynicotine.pluginsystem import BasePlugin
    _write_log("BasePlugin imported OK")
except Exception:
    _write_log("BasePlugin import FAILED:\n" + traceback.format_exc())
    raise


class Plugin(BasePlugin):

    def __init__(self):
        _write_log("Plugin.__init__ start")

        # Connect BEFORE super().__init__() so our handler is first in the list,
        # before search.py's handler which nulls msg.token
        try:
            from pynicotine.events import events as _events
            _events.connect("file-search-response", self._on_file_search_response)
            _write_log("early event connect OK")
        except Exception:
            _write_log("early connect FAILED:\n" + traceback.format_exc())

        try:
            super().__init__()
        except Exception:
            _write_log("super().__init__ FAILED:\n" + traceback.format_exc())
            raise

        self.settings = {
            "queue_path":       str(QUEUE_PATH),
            "preferred_format": "flac",
            "min_bitrate":      0,
            "search_wait":      40,
            "search_gap":       90,   # seconds to wait between searches
        }
        self.metasettings = {
            "queue_path":       {"description": "Path to the queue JSON file", "type": "string"},
            "preferred_format": {"description": "Preferred audio format (flac, mp3, ogg, m4a)", "type": "string"},
            "min_bitrate":      {"description": "Minimum bitrate to accept (0 = any)", "type": "integer"},
            "search_wait":      {"description": "Seconds to collect results before picking best", "type": "integer"},
            "search_gap":       {"description": "Seconds to wait between searches (avoid rate limiting)", "type": "integer"},
        }

        self._active = {}
        self._last_search_time = 0.0
        self._poll_timer_id     = None
        self._finalize_timer_id = None
        _write_log("Plugin.__init__ OK")

    def init(self):
        _write_log("init() start")
        try:
            _write_log("init() OK")
            self.log("soulseek-playlist ready.")
        except Exception:
            _write_log("init() FAILED:\n" + traceback.format_exc())

    def loaded_notification(self):
        _write_log("loaded_notification() start")
        try:
            from pynicotine.events import events
            self._poll_timer_id     = events.schedule(delay=15, callback=self._poll_queue, repeat=True)
            self._finalize_timer_id = events.schedule(delay=5,  callback=self._finalize_ready_searches, repeat=True)
            _write_log("loaded_notification() timers OK")
            self.log("soulseek-playlist: timers started.")
        except Exception:
            _write_log("loaded_notification() FAILED:\n" + traceback.format_exc())

    def disable(self):
        try:
            from pynicotine.events import events
            if self._poll_timer_id is not None:
                events.cancel_scheduled(self._poll_timer_id)
            if self._finalize_timer_id is not None:
                events.cancel_scheduled(self._finalize_timer_id)
            events.disconnect("file-search-response", self._on_file_search_response)
        except Exception:
            _write_log("disable() FAILED:\n" + traceback.format_exc())

    # ------------------------------------------------------------------
    # Poll queue
    # ------------------------------------------------------------------

    def _poll_queue(self):
        try:
            # Don't start new searches while any are still in-flight
            if self._active:
                return

            # Enforce minimum gap between searches
            gap = self.settings["search_gap"]
            since_last = time.time() - self._last_search_time
            if since_last < gap:
                _write_log("_poll_queue: waiting " + str(int(gap - since_last)) + "s before next search")
                return

            queue   = self._load_queue()
            pending = [e for e in queue if e.get("status") == "pending"]
            if not pending:
                return

            _write_log("_poll_queue: " + str(len(pending)) + " pending")
            self.log("soulseek-playlist: " + str(len(pending)) + " pending.")

            # Group by search term
            term_to_entries = {}
            for entry in pending:
                search_term = self._build_search_term(entry)
                if search_term not in term_to_entries:
                    term_to_entries[search_term] = []
                term_to_entries[search_term].append(entry)

            # Only fire ONE search per poll cycle — wait for it to finish before next
            search_term, entries = next(iter(term_to_entries.items()))
            _write_log("searching: " + search_term)
            self.log("soulseek-playlist: searching: " + search_term)
            try:
                self.core.search.do_search(search_term, "global")
                token = self.core.search.token
                _write_log("search started, token=" + str(token))
                for entry in entries:
                    entry["status"] = "searching"
                    entry["_search_term_used"] = search_term
                self._active[token] = {
                    "entries": entries,
                    "entry": entries[0],
                    "started": time.time(),
                    "results": [],
                }
                self._last_search_time = time.time()
            except Exception:
                _write_log("do_search FAILED:\n" + traceback.format_exc())
                for entry in entries:
                    entry["status"] = "error"

            self._save_queue(queue)

        except Exception:
            _write_log("_poll_queue FAILED:\n" + traceback.format_exc())

    def _build_search_term(self, entry):
        artist = (entry.get("artist") or "").strip()
        album  = (entry.get("album")  or "").strip()
        title  = (entry.get("title")  or "").strip()
        if album:
            clean = album.split("[")[0].split("(")[0].strip()
            return (artist + " " + clean).strip()
        clean = title.split("[")[0].split("(")[0].strip()
        return (artist + " " + clean).strip()

    # ------------------------------------------------------------------
    # Search results — fires on network thread, snapshot immediately
    # ------------------------------------------------------------------

    def _on_file_search_response(self, msg):
        try:
            token = msg.token
            _write_log("_on_file_search_response called: token=" + str(token) + " active_tokens=" + str(list(self._active.keys())))

            if token is None:
                return
            if token not in self._active:
                return

            username  = msg.username
            file_list = list(msg.list) if msg.list else []
            _write_log("captured: token=" + str(token) + " user=" + str(username) + " files=" + str(len(file_list)))
            from pynicotine.events import events
            events.invoke_main_thread(self._process_search_results, token, username, file_list)
        except Exception:
            _write_log("_on_file_search_response FAILED:\n" + traceback.format_exc())

    def _process_search_results(self, token, username, file_list):
        try:
            if token not in self._active:
                return

            slot          = self._active[token]
            preferred_ext = "." + self.settings["preferred_format"].lstrip(".")
            min_bitrate   = self.settings["min_bitrate"]

            _write_log("results: token=" + str(token) + " user=" + str(username) + " count=" + str(len(file_list)))

            for fileinfo in file_list:
                try:
                    if not slot["results"]:
                        _write_log("fileinfo sample: " + repr(fileinfo))

                    # tuple: (code, name, size, ext_obsolete, attrs)
                    filepath = fileinfo[1]
                    size     = fileinfo[2] or 0
                    attrs    = fileinfo[4]
                    ext      = os.path.splitext(filepath)[1].lower()

                    if ext not in PREFERRED_EXTENSIONS:
                        continue

                    # attrs is a dict with int keys: {0: bitrate, 1: duration, 4: samplerate, 5: bitdepth}
                    # FLAC files won't have key 0 (bitrate) — use size as quality proxy
                    bitrate = 0
                    if isinstance(attrs, dict):
                        bitrate = attrs.get(0) or 0

                    if min_bitrate and bitrate < min_bitrate:
                        continue

                    slot["results"].append({
                        "username":   username,
                        "file":       filepath,
                        "ext":        ext,
                        "bitrate":    bitrate,
                        "size":       size,
                        "attributes": attrs,
                        "preferred":  ext == preferred_ext,
                    })
                except Exception:
                    _write_log("fileinfo parse FAILED:\n" + traceback.format_exc())
                    continue

        except Exception:
            _write_log("_process_search_results FAILED:\n" + traceback.format_exc())

    # ------------------------------------------------------------------
    # Finalize
    # ------------------------------------------------------------------

    def _finalize_ready_searches(self):
        try:
            wait = self.settings["search_wait"]
            now  = time.time()
            to_finalize = [(t, s) for t, s in list(self._active.items()) if now - s["started"] >= wait]
            if not to_finalize:
                return

            # Remove all finalized tokens immediately before processing
            for token, _slot in to_finalize:
                del self._active[token]

            queue    = self._load_queue()
            term_map = {e.get("_search_term_used"): e for e in queue if e.get("_search_term_used")}

            for token, slot in to_finalize:
                entries          = slot.get("entries", [slot["entry"]])
                results          = slot["results"]
                search_term_used = entries[0].get("_search_term_used", "")

                if not results:
                    _write_log("no results for: " + search_term_used)
                    self.log("soulseek-playlist: no results for: " + search_term_used)
                    for entry in entries:
                        q_entry = term_map.get(search_term_used + entry.get("title",""), entry)
                        entry["status"] = "not_found"
                    continue

                for entry in entries:
                    best = self._pick_best_for_track(results, entry)
                    if not best:
                        _write_log("no match for: " + entry.get("title", ""))
                        entry["status"] = "not_found"
                        continue

                    _write_log("downloading: " + best["file"] + " from " + best["username"])
                    self.log("soulseek-playlist: downloading " + os.path.basename(best["file"]))
                    try:
                        self.core.downloads.enqueue_download(
                            best["username"], best["file"],
                            size=best["size"], file_attributes=best["attributes"]
                        )
                        entry["status"] = "downloading"
                    except Exception:
                        _write_log("enqueue_download FAILED:\n" + traceback.format_exc())
                        entry["status"] = "error"

            self._save_queue(queue)

        except Exception:
            _write_log("_finalize_ready_searches FAILED:\n" + traceback.format_exc())

    def _pick_best_for_track(self, results, entry):
        title       = (entry.get("title") or "").lower()
        clean_title = title.split("[")[0].split("(")[0].strip()
        matched     = [r for r in results if clean_title and clean_title in os.path.basename(r["file"]).lower()]
        pool        = matched if matched else results
        preferred   = [r for r in pool if r["preferred"]]
        final_pool  = preferred if preferred else pool
        if not final_pool:
            return None
        return max(final_pool, key=lambda r: (r["bitrate"], r["size"]))

    # ------------------------------------------------------------------
    # Download finished
    # ------------------------------------------------------------------

    def download_finished_notification(self, user, virtual_path, real_path):
        try:
            filename = os.path.basename(real_path)
            _write_log("download done: " + filename)
            self.log("soulseek-playlist: done: " + filename)
            queue = self._load_queue()
            for entry in queue:
                if entry.get("status") == "downloading":
                    clean = (entry.get("title") or "").split("[")[0].split("(")[0].strip().lower()
                    if clean and clean in filename.lower():
                        entry["status"] = "done"
                        break
            self._save_queue(queue)
        except Exception:
            _write_log("download_finished FAILED:\n" + traceback.format_exc())

    # ------------------------------------------------------------------
    # Queue I/O
    # ------------------------------------------------------------------

    def _load_queue(self):
        path = Path(self.settings["queue_path"])
        if not path.exists():
            return []
        try:
            with open(str(path), "r", encoding="utf-8") as f:
                return json.load(f)
        except Exception as e:
            _write_log("_load_queue FAILED: " + str(e))
            return []

    def _save_queue(self, queue):
        path = Path(self.settings["queue_path"])
        path.parent.mkdir(parents=True, exist_ok=True)
        try:
            with open(str(path), "w", encoding="utf-8") as f:
                json.dump(queue, f, indent=2, ensure_ascii=False)
        except Exception as e:
            _write_log("_save_queue FAILED: " + str(e))
