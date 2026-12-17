# Secret race map goes here

Everything in this folder except this README is ignored by git, so the race
map never ends up on GitHub. See ORGANIZER.md, "Make the secret race map".

    python tools/make_track.py --seed <a number only you know> --out maps/secret/winter_cup
    python tools/preview_map.py secret/winter_cup
    python race.py timetrial gap_follow wall_follow --map secret/winter_cup --laps 2
