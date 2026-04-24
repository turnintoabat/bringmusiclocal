#!/usr/bin/env python3
"""
soulseek-playlist: Download a YouTube Music or Spotify playlist (+ full albums) via Soulseek/Nicotine+

Usage:
    python main.py <url>
    python main.py <url> --dry-run
    python main.py <url> --queue-path /custom/path/queue.json

    Spotify requires --spotify-client-id and --spotify-client-secret,
    or set env vars SPOTIFY_CLIENT_ID and SPOTIFY_CLIENT_SECRET.
"""

import argparse
import os
import sys
from pathlib import Path

from queue_writer import write_queue, DEFAULT_QUEUE_PATH


def is_spotify_url(url: str) -> bool:
    return "spotify.com" in url or url.startswith("spotify:")


def main():
    parser = argparse.ArgumentParser(
        description="Queue a playlist for Soulseek download via Nicotine+"
    )
    parser.add_argument("url", help="YouTube Music or Spotify playlist URL")
    parser.add_argument("--queue-path", type=Path, default=DEFAULT_QUEUE_PATH)
    parser.add_argument("--dry-run", action="store_true", help="Preview tracks without writing queue")
    parser.add_argument("--spotify-client-id",     default=os.environ.get("SPOTIFY_CLIENT_ID", ""))
    parser.add_argument("--spotify-client-secret", default=os.environ.get("SPOTIFY_CLIENT_SECRET", ""))
    args = parser.parse_args()

    print("=== soulseek-playlist ===\n")

    if is_spotify_url(args.url):
        if not args.spotify_client_id or not args.spotify_client_secret:
            print("Error: Spotify URL detected but no credentials provided.", file=sys.stderr)
            print("Pass --spotify-client-id and --spotify-client-secret,", file=sys.stderr)
            print("or set SPOTIFY_CLIENT_ID and SPOTIFY_CLIENT_SECRET env vars.", file=sys.stderr)
            sys.exit(1)

        from spotify_fetcher import get_playlist_tracks, expand_to_albums
        try:
            tracks, token = get_playlist_tracks(args.url, args.spotify_client_id, args.spotify_client_secret)
        except Exception as e:
            print(f"Error fetching Spotify playlist: {e}", file=sys.stderr)
            sys.exit(1)
        expanded = expand_to_albums(tracks, token)

    else:
        from ytmusic_fetcher import get_playlist_tracks, expand_to_albums
        try:
            tracks = get_playlist_tracks(args.url)
        except Exception as e:
            print(f"Error fetching YouTube Music playlist: {e}", file=sys.stderr)
            sys.exit(1)
        expanded = expand_to_albums(tracks)

    if not expanded:
        print("No tracks found.")
        sys.exit(0)

    if args.dry_run:
        print(f"\n--- Dry run: {len(expanded)} tracks ---")
        for t in expanded:
            album_tag = f" [{t['album']}]" if t.get("album") else ""
            print(f"  {t['artist']} - {t['title']}{album_tag}")
        return

    write_queue(expanded, args.queue_path)
    print("\nDone. Make sure Nicotine+ is running with the soulseek-playlist plugin enabled.")


if __name__ == "__main__":
    main()
