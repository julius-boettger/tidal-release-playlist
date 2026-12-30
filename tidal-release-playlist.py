#!/usr/bin/env python3

import argparse
import sys
import tidalapi
import os
from pathlib import Path
from datetime import date
from platformdirs import user_state_dir


PLAYLIST_NAME_ENV_VAR = "TIDAL_RELEASE_PLAYLIST_NAME"
SESSION_FILE_NAME = "tidal-session.json"
LAST_RUN_DATE_FILE_NAME = "last-run.txt"

# on linux, this is ~/.local/state
state_dir = Path(user_state_dir("tidal-release-playlist"))
state_dir.mkdir(parents=True, exist_ok=True) # create if necessary 
last_run_date_path = state_dir / LAST_RUN_DATE_FILE_NAME
session_path = state_dir / SESSION_FILE_NAME


def paginate(fetch_method):
    """don't attempt to fetch everything at once, fetch chunks (pages).
    without this, the fetch method may not return all the tracks if there are too many."""
    PAGE_SIZE = 50 # how many entries to fetch at once
    offset = 0
    while page := fetch_method(limit=PAGE_SIZE, offset=offset):
        yield from page
        offset += PAGE_SIZE


def tracks_released_after(artist: tidalapi.artist.Artist, cutoff_date: date) -> list[tidalapi.media.Track]:
    seen_keys = set()
    result = []
    # loop through albums first => albums get seen / added first
    for fetch_method in (artist.get_albums, artist.get_ep_singles):
        for album in paginate(fetch_method):
            release_date = album.available_release_date
            if release_date is None or release_date.date() <= cutoff_date:
                continue
            for track in album.tracks():
                # avoid returning tracks with the same key (duplicates)
                # use isrc if available, otherwise fall back to id
                key = track.isrc or track.id
                if key not in seen_keys:
                    seen_keys.add(key)
                    result.append(track)
    return result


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


def set_last_run_today():
    last_run_date_path.write_text(date.today().isoformat(), encoding="utf-8")


def get_last_run():
    if last_run_date_path.exists():
        last_run = date.fromisoformat(last_run_date_path.read_text(encoding="utf-8").strip())
        if last_run == date.today():
            print("Already ran today")
            sys.exit(0)
        print(f"Last ran on {last_run}")
        return last_run
    else:
        print("File with last run date did not exist, writing today")
        set_last_run_today()
        sys.exit(0)


def main(session: tidalapi.session.Session):
    """what to do once authenticated"""
    playlist = get_playlist(session)
    cutoff_date = get_last_run()

    # get _all_ (paginated) followed artists
    artists = session.user.favorites.artists_paginated()
    print(f"Checking {len(artists)} followed artists...")
    for artist in artists:
        tracks = tracks_released_after(artist, cutoff_date)
        print(f"{artist.name}:{" Nothing new" if len(tracks) == 0 else ""}")
        for track in tracks:
            print(f"- {track.album.available_release_date.date()}: {track.name} ({track.album.name})")
        # just one api call per artist, does not add duplicates
        if len(tracks) != 0:
            playlist.add([str(track.id) for track in tracks], limit=len(tracks), allow_duplicates=False)
    print("Checked all followed artists, writing today as last run")
    set_last_run_today()


if __name__ == "__main__":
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
        main(session)
    finally:
        session.save_session_to_file(session_path)
