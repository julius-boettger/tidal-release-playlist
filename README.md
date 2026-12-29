# [TIDAL](tidal.com) Release Playlist

### Automatically add newly released songs of your followed artists on [TIDAL](tidal.com) to a playlist

- Login once using `--login`
    - after that, the session is saved, and you are logged in automatically on each run
- Set the environment variable `TIDAL_RELEASE_PLAYLIST_NAME`
- Schedule the script to be run regularly (e.g. once a day), e.g. using cron jobs or systemd services

# Run from source

### Using pip
```sh
git clone https://github.com/julius-boettger/tidal-release-playlist
cd tidal-release-playlist
# optionally create and enter a virtual environment here
pip install -r requirements.txt
python tidal-release-playlist.py
```

### Using [Nix Flakes](https://wiki.nixos.org/wiki/Flakes)
```sh
# option 1: fully automatic
nix run github:julius-boettger/tidal-release-playlist
# option 2: fetch source, build, run
git clone https://github.com/julius-boettger/tidal-release-playlist
cd tidal-release-playlist
nix build
./result/bin/tidal-release-playlist
```
