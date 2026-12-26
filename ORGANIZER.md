# Organizer guide

Everything you need to run the Winter Cup, from putting the kit on GitHub to
showing the results on the stream.

## Decide first

Fill these in in RULES.md before you announce:

- Submission deadline and race date (deadline Thu Jan 21, 2027, 11:59 PM CT;
  race Fri Jan 22, 2027, time to be announced: fill in the time when you know it)
- Laps: 5 is a good default; a lap on a 120 m track takes 30 to 60 s
- Entries are individual (one person, one driver). The heats run with 6 or
  more qualifiers (8 or more: two heats of 4; 6 or 7: heats of 3 or 4), top 2
  of each to a 4-car final. With fewer than 6 it goes straight to a final of
  the top 4. To fill out the field, add a sample driver: name it in the
  `cup` command (`python race.py cup alice bob ... gap_follow`) or use
  `--with-samples`.
- How people submit: pull requests only (the automatic check runs on each one)

## Put the kit on GitHub

1. Create an empty repo, then from this folder:
   `git init && git add . && git commit -m "Winter Cup kit" && git push`.
2. On GitHub, try **Code → Codespaces → Create codespace** once yourself. The
   first build takes a few minutes; then run
   `python race.py timetrial gap_follow --map berlin --laps 3`.
3. Open the **Actions** tab and check that the "check drivers" workflow ran
   and passed.

Codespaces is free for a monthly quota on personal accounts, which is plenty
for this. With GitHub Education it's more.

## Make the secret race map

The race track must be one nobody has seen. Easiest is a generated one:

```bash
python tools/make_track.py --seed <a number only you know> --length 140 --out maps/secret/winter_cup
python tools/preview_map.py secret/winter_cup
python race.py timetrial gap_follow wall_follow --map secret/winter_cup --laps 2
```

- `maps/secret/` is ignored by git, so it won't get pushed. Keep a copy of
  the files (or the seed and options) somewhere safe.
- Check the preview: the start arrow should sit on a straight, and the start
  line should cross the whole track and nothing else.
- Make sure both sample drivers finish. That proves the track is drivable.
- Check there's room for a 4-car start grid. `make_track.py` picks the
  straightest spot where the grid (about 5 m deep) fits, and warns if none
  does; `python race.py maps` says "no room for a 4-car grid" for any map
  without one. Pick another seed, or for a hand-made map move `start_pose`.
- Harder track: `--width 2.0 --min-radius 2.0`. Longer: `--length 200`.
- You can also use a hand-drawn or real map: a grayscale PNG (white = track,
  black = walls) plus a yaml like the ones in `maps/`. Add
  `start_pose: [x, y, heading]`; `tools/preview_map.py` suggests one if it's
  missing. If laps take long, add `lap_time_limit: 240` to the yaml.

## Approving extra packages

Drivers may use the standard library, `numpy`, `scipy` and `numba`. Teams can
ask for more; decide case by case. Good reasons to say no: it is large or
needs a GPU (PyTorch, TensorFlow), it uses the network, or it conflicts with
the pinned versions in `requirements.txt` (numpy 1.22, Python 3.9).

To approve one:

1. Add it with a pinned version to `requirements.txt`, rebuild
   (`docker build -t winter-cup .`) and run `python race.py check --all`.
2. Add it to the library list in RULES.md section 3, and push.
3. Tell everyone. Codespaces and local installs pick it up after
   `sh scripts/install.sh`.

Set the request cutoff (RULES.md section 3) well before the deadline, so
nobody depends on a package that arrives too late to test with.

## Collecting submissions

- The check on someone's first pull request waits for you: open the pull
  request and press **Approve workflows to run**. Look at the changed files first.
- With pull requests: merge each one that only touches its own
  `drivers/<team>/` folder and passes the check. Read the diff: look for
  file or network access, imports of `winter_cup` internals or `f110_gym`,
  `threading`, `subprocess`, `os.system`, `open(` outside the team folder,
  or anything that reads like hardcoded waypoints.
- After the deadline, protect the main branch or just stop merging.
- Students' code runs on your computer, so run races in the container with
  the network off (below).

## Race day

Do the actual racing **before** the stream and play the videos live. Nothing
can go wrong on air that way, and you can edit what you show.

1. Pull the final repo and copy the secret map into `maps/secret/`.
2. Build the image once: `docker build -t winter-cup .`
3. Make sure every driver loads (network off):

   ```bash
   docker run --rm --network none -v "$PWD":/workspace winter-cup python race.py check --all
   ```

   A driver that fails here still races; it will just DNF. Tell the team
   before race day if you can.

4. The whole event in one command: time trial, two heats, final, with
   replays of everything:

   ```bash
   docker run --rm --network none -v "$PWD":/workspace winter-cup \
     python race.py cup --map secret/winter_cup --laps 5 --video --out results/cup
   ```

   It races every entry in `drivers/` except the template and the kit's two
   samples (add `--with-samples` to include them as benchmarks, but then they
   can take a heat spot). You get:

   - `results/cup/cup.md`: the whole event on one page, ending with the podium
   - `qualifying/`: `results.md`, `laps.csv` and `timetrial.mp4`, which
     replays every car at once as ghosts. That's the best video of the day.
   - `heat_a/`, `heat_b/`, `final/`: `leg1.mp4`, `leg2.mp4`, a table per leg
     (with points) and `summary.md`

5. Or run the rounds one at a time, to look at each result before the next:

   ```bash
   python race.py timetrial --map secret/winter_cup --laps 5 --video --out results/time_trial
   python race.py race <Q1> <Q4> <Q5> <Q8> --map secret/winter_cup --laps 5 --video --out results/heat_a
   python race.py race <Q2> <Q3> <Q6> <Q7> --map secret/winter_cup --laps 5 --video --out results/heat_b
   python race.py race <A1> <B1> <A2> <B2> --map secret/winter_cup --laps 5 --video --out results/final
   ```

   The first car named starts on pole in leg 1, so list them in qualifying
   order (for the final: the heat winners in qualifying order, then the
   runners-up). Leg 2 reverses the grid by itself.

Without Docker, the same `python race.py ...` commands work in a Codespace
or a local install.

The whole thing takes a few minutes of computer time for ~10 drivers: a
5-lap race computes in a few seconds, and rendering takes about 20 seconds
per minute of video.

## The stream (Teams)

- Share your screen and play the MP4s in a video player (VLC, or your
  browser). Videos are 1280x720, 25 fps, real speed, with a live leaderboard.
  The leaderboard shows the order on track. Penalties appear in orange next to
  the name (+5 s) and are added when the car finishes, so a car can still lose
  a place after it crosses the line. A car that jumps back a little was put
  back after a crash or for driving the wrong way.
- Suggested run of show: intro and rules (5 min), time trial ghost replay
  with commentary, standings (`results.md` rendered on GitHub looks good),
  heat A, heat B, the final, winners and a quick look at the winning code.
- Ask the winner to explain their driver for 5 minutes. It's the best part
  for the beginners.

## Settings you can change

All on the command line, the same for every driver:

| Option | Default | What it does |
|---|---|---|
| `--laps` | 5 | laps per race |
| `--crash-penalty` | 5 | seconds added per crash |
| `--max-crashes` | 5 | one more than this is a DNF |
| `--lap-time-limit` | map's value, 120 | seconds any single lap may take before DNF |
| `--finish-window` | 60 | seconds after the winner before everyone else is classified |
| `--budget-ms` | 20 | compute time allowed per `act()` call |
| `--seed` | 12345 | lidar noise seed |
| `--legs` | 2 | legs per heat or final; the grid reverses each leg |
| `--heat-size` | 4 | cars per heat and in the final (`cup`, at most 4) |
| `--advance` | 2 | cars from each heat that reach the final (`cup`) |

If you change one, say so in RULES.md before the deadline.

## How the runner judges

- A lap counts when the car crosses the start/finish line forwards. Going
  back over it backwards takes a lap away, so cutting or reversing doesn't pay.
- A crash is the simulator's own collision check (any part of the car reaching
  a wall). The car is reset to its position 1 s earlier, stopped, or further
  back if another car is within 1 m of that spot.
- Car contact is checked for every pair of cars. When two cars start to
  touch, the one behind is at fault; side by side, both are. A contact is
  judged once, when it starts.
- The race ends like a real one: after the winner finishes, each other car
  finishes at its next line crossing ("+1 lap" if it's behind), and anyone
  still out 60 s after the winner is classified on laps done. Order is laps
  first, then total time with penalties.
- Finished and retired cars are taken off the track so they don't block anyone.
- Every race loads each driver fresh, so nothing a driver keeps in memory
  carries over from qualifying to the heats or from leg 1 to leg 2.
- The runner knows how far around the lap every spot on the track is. A car
  that ends up more than 3 m behind the furthest point it reached gets a
  wrong-way crash, and is put back at least 2 m before the spot where it
  turned, further each time it turns around again at the same place. In a
  contact, a car moving the wrong way is at fault.
- Results with the same inputs are deterministic: rerunning a race gives the
  same times (unless a driver uses randomness).
