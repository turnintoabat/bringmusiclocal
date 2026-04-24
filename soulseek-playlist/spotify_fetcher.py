"""
Fetches a Spotify playlist and expands each unique album to its full tracklist.
Uses Client Credentials flow — no user login needed for public playlists.
"""

import re
import requests


def _get_token(client_id: str, client_secret: str) -> str:
    resp = requests.post(
        "https://accounts.spotify.com/api/token",
        data={"grant_type": "client_credentials"},
        auth=(client_id, client_secret),
        timeout=10,
    )
    resp.raise_for_status()
    return resp.json()["access_token"]


def _extract_playlist_id(url_or_id: str) -> str:
    # Accept full URL or bare ID
    match = re.search(r"playlist/([A-Za-z0-9]+)", url_or_id)
    return match.group(1) if match else url_or_id


def get_playlist_tracks(playlist_url: str, client_id: str, client_secret: str) -> list:
    token = _get_token(client_id, client_secret)
    headers = {"Authorization": f"Bearer {token}"}
    playlist_id = _extract_playlist_id(playlist_url)

    print(f"Fetching Spotify playlist: {playlist_id}")

    tracks = []
    url = f"https://api.spotify.com/v1/playlists/{playlist_id}/tracks"
    params = {"limit": 100, "fields": "items(track(name,artists,album(id,name))),next"}

    while url:
        resp = requests.get(url, headers=headers, params=params, timeout=10)
        resp.raise_for_status()
        data = resp.json()
        tracks.extend([item["track"] for item in data["items"] if item.get("track")])
        url = data.get("next")
        params = {}  # next URL already has params

    print(f"  Found {len(tracks)} tracks in playlist")
    return tracks, token


def expand_to_albums(tracks: list, token: str) -> list:
    headers = {"Authorization": f"Bearer {token}"}

    seen_album_ids = set()
    no_album_tracks = []
    albums_to_fetch = []

    for track in tracks:
        album = track.get("album")
        if not album or not album.get("id"):
            no_album_tracks.append(track)
            continue
        album_id = album["id"]
        if album_id not in seen_album_ids:
            seen_album_ids.add(album_id)
            albums_to_fetch.append((album_id, album.get("name", "Unknown Album")))

    print(f"\n  Unique albums to expand: {len(albums_to_fetch)}")
    print(f"  Tracks without album info: {len(no_album_tracks)}")

    result = []

    for album_id, album_name in albums_to_fetch:
        print(f"  Fetching album: {album_name}")
        try:
            resp = requests.get(
                f"https://api.spotify.com/v1/albums/{album_id}/tracks",
                headers=headers,
                params={"limit": 50},
                timeout=10,
            )
            resp.raise_for_status()
            album_tracks = resp.json().get("items", [])

            # Get artist from first track
            artist = ""
            if album_tracks:
                artist = ", ".join(a["name"] for a in album_tracks[0].get("artists", []))

            for t in album_tracks:
                result.append({
                    "artist": artist,
                    "album": album_name,
                    "title": t.get("name", "Unknown"),
                    "duration_seconds": (t.get("duration_ms") or 0) // 1000,
                })
        except Exception as e:
            print(f"    Warning: could not fetch album '{album_name}': {e}")

    for t in no_album_tracks:
        artists = ", ".join(a["name"] for a in t.get("artists", []))
        result.append({
            "artist": artists,
            "album": None,
            "title": t.get("name", "Unknown"),
            "duration_seconds": (t.get("duration_ms") or 0) // 1000,
        })

    return result
