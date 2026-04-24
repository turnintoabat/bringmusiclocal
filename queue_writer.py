"""
Writes the expanded track list to a JSON queue file that the Nicotine+ plugin watches.
"""

import json
import os
from pathlib import Path

DEFAULT_QUEUE_PATH = Path.home() / ".nicotine_slsk_queue" / "queue.json"


def write_queue(tracks: list[dict], queue_path: Path = DEFAULT_QUEUE_PATH) -> Path:
    queue_path.parent.mkdir(parents=True, exist_ok=True)

    # Build search terms: "Artist - Title" for each track
    entries = []
    for t in tracks:
        artist = t.get("artist", "").strip()
        title = t.get("title", "").strip()
        album = t.get("album")

        if not title:
            continue

        search_term = f"{artist} - {title}" if artist else title
        entries.append({
            "search_term": search_term,
            "artist": artist,
            "title": title,
            "album": album,
            "status": "pending",
        })

    # Merge with existing queue if present (avoid re-queuing already pending/done items)
    existing = _load_existing(queue_path)
    existing_terms = {e["search_term"] for e in existing}

    new_entries = [e for e in entries if e["search_term"] not in existing_terms]
    merged = existing + new_entries

    with open(queue_path, "w", encoding="utf-8") as f:
        json.dump(merged, f, indent=2, ensure_ascii=False)

    print(f"\nQueue written to: {queue_path}")
    print(f"  {len(new_entries)} new tracks added ({len(entries) - len(new_entries)} already queued)")
    print(f"  Total in queue: {len(merged)}")
    return queue_path


def _load_existing(queue_path: Path) -> list[dict]:
    if queue_path.exists():
        try:
            with open(queue_path, "r", encoding="utf-8") as f:
                return json.load(f)
        except (json.JSONDecodeError, OSError):
            pass
    return []
