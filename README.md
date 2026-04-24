# soulseek-playlist

CLI tool to download a YouTube Music playlist (+ full albums) via Soulseek/Nicotine+.

## How it works

1. You paste a YouTube Music playlist URL
2. The tool fetches all tracks, then expands each unique album to its full tracklist
3. A queue file is written to `~/.nicotine_slsk_queue/queue.json`
4. The Nicotine+ plugin reads the queue, searches Soulseek, and downloads the best result for each track

## Setup

### 1. Install Python dependencies

```bash
pip install -r requirements.txt
```

### 2. Install the Nicotine+ plugin

Copy the `nicotine_plugin` folder into your Nicotine+ plugins directory and rename it:

**Windows:**
```
%APPDATA%\nicotine\plugins\soulseek-playlist\
```

**Linux:**
```
~/.local/share/nicotine/plugins/soulseek-playlist/
```

Then in Nicotine+: **Settings → Plugins → enable "soulseek-playlist"**

### 3. Run

```bash
python main.py "https://music.youtube.com/playlist?list=PLxxxxxxxx"
```

**Dry run** (preview tracks without writing queue):
```bash
python main.py "https://music.youtube.com/playlist?list=PLxxxxxxxx" --dry-run
```

**Custom queue path:**
```bash
python main.py <url> --queue-path C:\Users\you\my_queue.json
```

## Plugin settings (in Nicotine+ Settings → Plugins)

| Setting | Default | Description |
|---|---|---|
| `preferred_format` | `flac` | Preferred audio format |
| `min_bitrate` | `0` | Minimum bitrate (0 = any) |
| `poll_interval` | `10` | Seconds between queue checks |
| `search_wait` | `15` | Seconds to collect search results before picking best |

## Queue file

The queue at `~/.nicotine_slsk_queue/queue.json` tracks status per track:
- `pending` → waiting to be searched
- `searching` → search in progress
- `downloading` → download started
- `done` → complete
- `not_found` → no results found
- `error` → something went wrong

Re-running the CLI with the same playlist won't re-queue already-queued tracks.
