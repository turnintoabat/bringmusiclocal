"""
Fetches a YouTube Music playlist and expands each unique album to its full tracklist.
Only one album fetch per unique album — no duplicates.
"""

from ytmusicapi import YTMusic


def get_playlist_tracks(playlist_url: str) -> list[dict]:
    """Extract tracks from a YT Music playlist URL or ID."""
    yt = YTMusic()

    # Accept full URL or bare playlist ID
    if "list=" in playlist_url:
        playlist_id = playlist_url.split("list=")[-1].split("&")[0]
    else:
        playlist_id = playlist_url

    print(f"Fetching playlist: {playlist_id}")
    playlist = yt.get_playlist(playlist_id, limit=None)
    tracks = playlist.get("tracks", [])
    print(f"  Found {len(tracks)} tracks in playlist")
    return tracks


def expand_to_albums(tracks: list[dict]) -> list[dict]:
    """
    For each unique album in the tracklist, fetch the full album and return
    all tracks. Albums already fully represented are not double-fetched.
    Tracks with no album info are included as-is.
    """
    yt = YTMusic()

    # Group playlist tracks by album browseId
    seen_album_ids: set[str] = set()
    no_album_tracks: list[dict] = []
    album_ids_to_fetch: list[tuple[str, str]] = []  # (browseId, album_name)

    for track in tracks:
        album = track.get("album")
        if not album:
            no_album_tracks.append(track)
            continue

        browse_id = album.get("id")
        if not browse_id:
            no_album_tracks.append(track)
            continue

        if browse_id not in seen_album_ids:
            seen_album_ids.add(browse_id)
            album_ids_to_fetch.append((browse_id, album.get("name", "Unknown Album")))

    print(f"\n  Unique albums to expand: {len(album_ids_to_fetch)}")
    print(f"  Tracks without album info: {len(no_album_tracks)}")

    result: list[dict] = []

    # Expand each unique album
    for browse_id, album_name in album_ids_to_fetch:
        print(f"  Fetching album: {album_name}")
        try:
            album_data = yt.get_album(browse_id)
            album_tracks = album_data.get("tracks", [])
            artist_name = _extract_artist(album_data)

            for t in album_tracks:
                result.append({
                    "artist": artist_name,
                    "album": album_name,
                    "title": t.get("title", "Unknown"),
                    "duration_seconds": t.get("duration_seconds"),
                })
        except Exception as e:
            print(f"    Warning: could not fetch album '{album_name}': {e}")

    # Add no-album tracks as individual entries
    for t in no_album_tracks:
        result.append({
            "artist": _extract_artist_from_track(t),
            "album": None,
            "title": t.get("title", "Unknown"),
            "duration_seconds": t.get("duration_seconds"),
        })

    return result


def _extract_artist(album_data: dict) -> str:
    artists = album_data.get("artists", [])
    if artists:
        return ", ".join(a.get("name", "") for a in artists if a.get("name"))
    return "Unknown Artist"


def _extract_artist_from_track(track: dict) -> str:
    artists = track.get("artists", [])
    if artists:
        return ", ".join(a.get("name", "") for a in artists if a.get("name"))
    return "Unknown Artist"
