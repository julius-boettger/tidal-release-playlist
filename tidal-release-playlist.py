# run --login once, then scheduled without args

import argparse
import sys
from pathlib import Path
import tidalapi

SESSION_FILE = Path(__file__).resolve().with_name("tidal-session.json")


# what to do once authenticated
def main(session):
    # get _all_ (paginated) followed artists
    artists = session.user.favorites.artists_paginated()
    print(f"Checking {len(artists)} followed artists")
    for artist in artists:
        print(artist.name)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    # boolean toggle arg
    parser.add_argument("--login", action="store_true")
    args = parser.parse_args()

    if args.login:
        session = tidalapi.Session()
        # print login link and wait for approval
        session.login_oauth_simple()
        if not session.check_login():
            print("Login failed")
            sys.exit(1)
        session.save_session_to_file(SESSION_FILE)
        print(f"Successfully logged in, session saved")
        sys.exit(0)

    # headless login, expecting session file
    session = tidalapi.Session()
    session.load_session_from_file(SESSION_FILE)
    if not session.check_login():
        print("Not logged in, run with --login")
        sys.exit(1)
    session.save_session_to_file(SESSION_FILE)

    try:
        main(session)
    finally:
        session.save_session_to_file(SESSION_FILE)
