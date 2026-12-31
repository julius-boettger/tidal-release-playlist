#!/usr/bin/env python3

import argparse
import sys
import tidalapi
import os
import json
from pathlib import Path
from datetime import date
from platformdirs import user_state_dir


PLAYLIST_NAME_ENV_VAR = "TIDAL_RELEASE_PLAYLIST_NAME"
SESSION_FILE_NAME = "tidal-session.json"
LAST_RUN_FILE_NAME = "last-run.json"

# on linux, this is ~/.local/state
state_dir = Path(user_state_dir("tidal-release-playlist"))
state_dir.mkdir(parents=True, exist_ok=True) # create if necessary 
last_run_path = state_dir / LAST_RUN_FILE_NAME
session_path = state_dir / SESSION_FILE_NAME


def paginate(fetch_method):
    """don't attempt to fetch everything at once, fetch chunks (pages).
    without this, the fetch method may not return all the tracks if there are too many."""
    PAGE_SIZE = 50 # how many entries to fetch at once
    offset = 0
    while page := fetch_method(limit=PAGE_SIZE, offset=offset):
        yield from page
        offset += PAGE_SIZE


def tracks_released_after(artist: tidalapi.artist.Artist, cutoff_date: date, today: date, ignore_keys: set[str | int]) -> tuple[list[tidalapi.media.Track], set[str | int]]:
    seen_keys = ignore_keys
    keys_released_today = set()
    result = []
    # loop through albums first => albums get seen / added first
    for fetch_method in (artist.get_albums, artist.get_ep_singles):
        for album in paginate(fetch_method):
            release_date = album.available_release_date
            # strict less-than comparison to not miss songs later released that day.
            # songs already seen on the last run should be ignored through seen_keys / ignored_keys
            if release_date is None or release_date.date() < cutoff_date: # or release_date.date() > today
                continue
            for track in album.tracks():
                # avoid returning tracks with the same key (duplicates)
                # use isrc if available, otherwise fall back to id
                key = track.isrc or track.id
                if key not in seen_keys:
                    seen_keys.add(key)
                    if release_date.date() == today:
                        keys_released_today.add(key)
                    result.append(track)
    return (result, keys_released_today)


def get_playlist(session: tidalapi.session.Session) -> tidalapi.playlist.UserPlaylist:
    playlist_name = os.environ.get(PLAYLIST_NAME_ENV_VAR)
    if not playlist_name:
        print(f"Environment variable {PLAYLIST_NAME_ENV_VAR} is not set or empty")
        sys.exit(1)
    playlist = next(
        (p for p in session.user.playlists() if p.name == playlist_name),
        None,
    )
    if playlist is None:
        print(f'No playlist with the name "{playlist_name} found"')
        sys.exit(1)
    return playlist


def set_last_run(date: date, keys_released_today: set[str | int]):
    with open(last_run_path, "w", encoding="utf-8") as f:
        json.dump({"date": date.isoformat(), "keys_released": list(keys_released_today)}, f)


def get_last_run(today: date) -> tuple[date, set[str | int]]:
    if last_run_path.exists():
        with open(last_run_path, encoding="utf-8") as f:
            data = json.load(f)
            last_run = date.fromisoformat(data["date"])
            keys_released = set(data["keys_released"])
            if last_run == today:
                print("Already ran today")
                sys.exit(0)
            print(f"Last ran on {last_run}, with {len(keys_released)} songs added that were released that day.")
            return (last_run, keys_released)
    else:
        print("Detected first run, checking for new releases from today.")
        return (today, set())


def run(session: tidalapi.session.Session):
    """what to do once authenticated"""
    # only get once to not have different values during runtime
    today = date.today()

    playlist = get_playlist(session)
    cutoff_date, ignore_keys = get_last_run(today)

    # get _all_ (paginated) followed artists
    artists = session.user.favorites.artists_paginated()
    keys_released_today = set()
    tracks_added = 0
    print(f"Checking {len(artists)} followed artists...")
    for artist in artists:
        tracks, keys_released_today_inner = tracks_released_after(artist, cutoff_date, today, ignore_keys)
        keys_released_today.update(keys_released_today_inner)
        tracks_added += len(tracks)
        print(f"{artist.name}:{" Nothing new" if len(tracks) == 0 else ""}")
        for track in tracks:
            print(f"- {track.album.available_release_date.date()}: {track.name} ({track.album.name})")
        # just one api call per artist, does not add duplicates
        if len(tracks) != 0:
            playlist.add([str(track.id) for track in tracks], limit=len(tracks), allow_duplicates=False)
    print(f"Checked all followed artists, added {tracks_added} songs ({len(keys_released_today)} released today)")
    set_last_run(today, keys_released_today)


def main(): 
    parser = argparse.ArgumentParser()
    # boolean toggle arg
    parser.add_argument("--login", action="store_true")
    args = parser.parse_args()

    # on --login:
    if args.login:
        session = tidalapi.Session()
        # print login link and wait for approval
        session.login_oauth_simple()
        if not session.check_login():
            print("Login failed")
            sys.exit(1)
        session.save_session_to_file(session_path)
        print(f"Successfully logged in, session saved")
        sys.exit(0)

    # headless login, expecting session file
    session = tidalapi.Session()
    session.load_session_from_file(session_path)
    if not session.check_login():
        print("Not logged in, run with --login")
        sys.exit(1)
    session.save_session_to_file(session_path)

    try:
        run(session)
    finally:
        session.save_session_to_file(session_path)


if __name__ == "__main__":
    main()
