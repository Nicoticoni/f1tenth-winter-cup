# Winter Cup: RoboRacer sim race

Write an autonomous driver in Python over winter break, then race it online
against the rest of the team on a track nobody has seen before.

The cars, lidar and physics come from the official
[F1TENTH gym](https://github.com/f1tenth/f1tenth_gym) (v0.2.1, pinned). This
repo adds the race on top: a simple driver interface, lap timing, crash
penalties, time trials, races of up to 4 cars, a heats-and-final format,
results tables and video replays.

![Four cars racing on the berlin map](docs/race.gif)

**Submissions close Thu Jan 21, 2027, 11:59 PM CT. Race day is Fri Jan 22, 2027.**

- New here? Read **[GETTING_STARTED.md](GETTING_STARTED.md)**.
- The rules and the submission format are in **[RULES.md](RULES.md)**.
- Running race day: **[ORGANIZER.md](ORGANIZER.md)**.

## Set up (pick one)

Press **Fork** first, so you have your own copy to work in and submit from.

**1. GitHub Codespaces (nothing to install).** On your fork's page press
**Code → Codespaces → Create codespace on main**. The first start builds the
simulator image (a few minutes); after that it opens straight into VS Code in
your browser with everything ready.

**2. Docker on your own computer.**

```bash
docker build -t winter-cup .
docker run --rm -it -v "$PWD":/workspace winter-cup bash
```

**3. Plain Python (Linux or macOS, Python 3.9 or 3.10).**

```bash
python3.9 -m venv .venv
source .venv/bin/activate
sh scripts/install.sh
```

No Python 3.9 on your machine? [uv](https://github.com/astral-sh/uv) can get it:
`uv venv --python 3.9 --seed .venv`. On Windows, use Codespaces or Docker.

## Try it

```bash
python race.py timetrial gap_follow --map berlin --laps 3 --video
```

That drives the sample Follow-the-Gap car for 3 laps, prints each lap time and
saves a results table and an MP4 replay in `results/`.

## Commands

| Command | What it does |
|---|---|
| `python race.py maps` | List the maps |
| `python race.py drivers` | List the drivers in `drivers/` |
| `python race.py timetrial my_team --map practice_1 --laps 5 --video` | Your car alone on the track |
| `python race.py timetrial --map secret/winter_cup` | Every entry, one at a time (qualifying) |
| `python race.py race a b c d --map practice_2 --laps 5 --video` | Up to 4 cars on track together, 2 legs, points |
| `python race.py h2h alice bob --map practice_2 --laps 5 --video` | The same with two cars |
| `python race.py cup --map secret/winter_cup --video` | Race day: time trial, two heats, final |
| `python race.py check my_team` | 1 lap on 3 maps: run this before you submit |
| `python tools/make_track.py --seed 42` | A brand-new random track to practice on |
| `python tools/preview_map.py practice_3` | Picture of a map with its start line |

Useful options: `--laps`, `--video`, `--quiet`, `--out FOLDER`.

## What's in here

```
race.py                 the race runner (command line)
drivers/
  template/             copy this to start your own driver
  gap_follow/           sample: Follow the Gap (finishes every practice map)
  wall_follow/          sample: wall following, the easiest place to start
winter_cup/
  api.py                what your driver gets and returns, plus constants
  runner.py             lap timing, crashes, penalties, the time budget
  track.py              maps, start pose, the start/finish line
  render.py             MP4 replays and map previews
  results.py            results tables (CSV and Markdown)
maps/                   practice maps (berlin, example, vegas, practice_1..3)
maps/secret/            the race map goes here; git ignores it
tools/                  random track generator, map preview
```

## Credits

Simulator and the berlin, example and vegas maps: the F1TENTH gym by the
F1TENTH Foundation and contributors (MIT license). Course material for
learning the algorithms: the [F1TENTH / RoboRacer course](https://f1tenth-coursekit.readthedocs.io/).
