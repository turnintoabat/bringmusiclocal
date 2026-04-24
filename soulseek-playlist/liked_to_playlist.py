#!/usr/bin/env python3
"""
Creates a new YouTube Music playlist from a liked songs CSV export.

Requires ytmusicapi with browser auth (needed to create playlists + add songs).

Setup (one-time):
    python -m ytmusicapi browser
    Follow the instructions — paste your browser headers when prompted.
    This creates a file called 'browser.json' in the current directory.

Usage:
    python liked_to_playlist.py "C:/Users/justt/Downloads/ytmusic_liked_songs_2026-04-12.csv"
    python liked_to_playlist.py <csv_path> --playlist-name "My Liked Songs"
    python liked_to_playlist.py <csv_path> --dry-run
"""

import argparse
import csv
import sys
import time
from pathlib import Path

from ytmusicapi import YTMusic


def load_video_ids(csv_path: str) -> list:
    """
    Read video IDs from the CSV. Tries these column names in order:
      - videoId, video_id, Video ID
    Falls back to searching by Title + Artist if no ID column found.
    """
    path = Path(csv_path)
    if not path.exists():
        print(f"Error: file not found: {csv_path}", file=sys.stderr)
        sys.exit(1)

    with open(path, newline="", encoding="utf-8-sig") as f:
        reader = csv.DictReader(f)
        rows = list(reader)

    if not rows:
        print("CSV is empty.")
        sys.exit(0)

    headers = list(rows[0].keys())
    print(f"CSV columns: {headers}")
    print(f"Total rows: {len(rows)}")

    # Try to find a video ID column
    id_col = next((h for h in headers if h.strip().lower().replace(" ", "_") in ("videoid", "video_id")), None)

    # Also check for a url column containing YouTube watch URLs
    url_col = next((h for h in headers if h.strip().lower() == "url"), None)
    if not id_col and url_col:
        import re
        ids = []
        for r in rows:
            url = r.get(url_col, "")
            match = re.search(r"[?&]v=([A-Za-z0-9_-]{11})", url)
            if match:
                ids.append(match.group(1))
        if ids:
            print(f"Extracted {len(ids)} video IDs from URL column")
            return ids

    if id_col:
        print(f"Using video ID column: '{id_col}'")
        ids = [r[id_col].strip() for r in rows if r.get(id_col, "").strip()]
        print(f"Found {len(ids)} video IDs")
        return ids

    # No ID column — search by Title + Artist
    title_col  = next((h for h in headers if "title" in h.lower()), None)
    artist_col = next((h for h in headers if "artist" in h.lower()), None)

    if not title_col:
        print("Error: could not find a videoId or Title column in the CSV.", file=sys.stderr)
        print(f"Available columns: {headers}", file=sys.stderr)
        sys.exit(1)

    print(f"No video ID column found. Will search by title/artist.")
    print(f"Title column: '{title_col}'" + (f", Artist column: '{artist_col}'" if artist_col else ""))
    return [
        {"title": r.get(title_col, "").strip(), "artist": r.get(artist_col, "").strip() if artist_col else ""}
        for r in rows
        if r.get(title_col, "").strip()
    ]


def search_for_ids(yt: YTMusic, tracks: list) -> list:
    """Search YT Music for each track and return video IDs."""
    ids = []
    for i, t in enumerate(tracks):
        query = f"{t['artist']} {t['title']}".strip() if t.get("artist") else t["title"]
        print(f"  [{i+1}/{len(tracks)}] Searching: {query}")
        try:
            results = yt.search(query, filter="songs", limit=1)
            if results:
                ids.append(results[0]["videoId"])
            else:
                print(f"    Not found: {query}")
        except Exception as e:
            print(f"    Error searching '{query}': {e}")
        time.sleep(0.3)  # be polite
    return ids


def chunk(lst, size):
    for i in range(0, len(lst), size):
        yield lst[i:i + size]


def main():
    parser = argparse.ArgumentParser(description="Create a YT Music playlist from a liked songs CSV")
    parser.add_argument("csv", help="Path to the liked songs CSV file")
    parser.add_argument("--playlist-name", default="Liked Songs Export", help="Name for the new playlist")
    parser.add_argument("--auth",    default="browser.json", help="ytmusicapi auth file (default: browser.json)")
    parser.add_argument("--dry-run", action="store_true", help="Show what would be added without creating playlist")
    args = parser.parse_args()

    # Load CSV
    data = load_video_ids(args.csv)

    if args.dry_run:
        print(f"\n--- Dry run: {len(data)} entries ---")
        for d in data[:20]:
            print(f"  {d}" if isinstance(d, str) else f"  {d.get('artist','')} - {d.get('title','')}")
        if len(data) > 20:
            print(f"  ... and {len(data)-20} more")
        return

    # Auth
    auth_path = Path(args.auth)
    if not auth_path.exists():
        print(f"\nAuth file '{args.auth}' not found.")
        print("Run this first to set up browser auth:")
        print("    python -m ytmusicapi browser")
        sys.exit(1)

    yt = YTMusic(str(auth_path))

    # Resolve to video IDs if needed
    if data and isinstance(data[0], dict):
        print(f"\nSearching for {len(data)} tracks...")
        video_ids = search_for_ids(yt, data)
    else:
        video_ids = data

    if not video_ids:
        print("No video IDs to add.")
        sys.exit(0)

    print(f"\nCreating playlist '{args.playlist_name}' with {len(video_ids)} tracks...")

    # Create playlist with first batch (YT Music API limit is 50 per call)
    batches = list(chunk(video_ids, 50))
    playlist_id = yt.create_playlist(
        args.playlist_name,
        description="Exported from liked songs",
        video_ids=batches[0],
    )
    print(f"Playlist created: https://music.youtube.com/playlist?list={playlist_id}")

    # Add remaining batches
    for i, batch in enumerate(batches[1:], 2):
        print(f"  Adding batch {i}/{len(batches)} ({len(batch)} tracks)...")
        try:
            yt.add_playlist_items(playlist_id, batch)
        except Exception as e:
            print(f"  Error on batch {i}: {e}")
        time.sleep(1)

    print(f"\nDone! {len(video_ids)} tracks added.")
    print(f"Playlist URL: https://music.youtube.com/playlist?list={playlist_id}")


if __name__ == "__main__":
    main()
