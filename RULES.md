# Winter Cup rules

The short version: write `drivers/<your_name>/driver.py`, make it fast on
tracks it has never seen, don't cheat, submit before the deadline.

## Key dates

| What | When |
|---|---|
| Kit released | Sat Dec 26, 2026 |
| Submission deadline | Thu Jan 21, 2027, 11:59 PM CT |
| Race day, in person and streamed on Teams | Fri Jan 22, 2027, room and time to be announced |

Times are US Central.

## 1. Who can enter

Anyone on the team. Everyone enters on their own: one person, one driver.

## 2. What you submit

- One folder, `drivers/<your_name>/`, with a `driver.py` inside it. The
  folder name is lowercase letters, digits and `_`, starting with a letter.
- `driver.py` has a class called `Driver` with a method
  `act(self, scan, odom)` that returns `(speed, steering)`. An optional
  `reset(self)` is called before each race. Copy `drivers/template/` to start.
- Set `NAME = "..."` in `driver.py` for the name shown on the stream
  (24 characters max, keep it friendly).
- Other `.py` files and small data files in your folder are fine. Import your
  own files with a dot: `from .helpers import x`.

**How to submit:** open a pull request to the Winter Cup repo that only
adds or changes files in your own folder. The automatic check on the pull
request must pass. [GETTING_STARTED.md](GETTING_STARTED.md#6-submit-your-driver)
shows how, step by step.
Pull requests are public, so other people can see your code once you open
one. You may wait until close to the deadline, but leave time to fix a
failed check.
You can update your submission as often as you like before the deadline.
What's in the repo at the deadline is what races.

Run `python race.py check <your_name>` before you submit. If it says
"All good", your driver loads, finishes laps and is fast enough to compute.

## 3. What your driver may use

- **Inputs:** only the `scan` and `odom` your `act()` is given. That's the same
  information the real car has: a lidar and odometry.
- **Libraries:** the Python standard library, `numpy`, `scipy` and `numba`.
  These are already installed with the simulator, so nothing needs a
  `pip install`. If you use `numba`, call your compiled functions once in
  `__init__` so they compile before the race (compiling inside `act()` makes
  late steps), and don't use `cache=True` (it writes files).
- **Other packages** can be approved case by case. Ask the organizer before
  **Fri Jan 8, 2027**. An approved package is added to the kit for everyone, so all
  drivers run with the same set. Until it is approved and in the kit, don't
  use it.
- **Memory:** you may keep anything you like between calls, including a map of
  the track you build while driving. Building a map on lap 1 and using it on
  later laps is allowed and encouraged. Each race (every time trial run and
  every leg) starts fresh: your driver is loaded again, so nothing carries
  over from one race to the next.

## 4. What is not allowed

- **Knowing the race track in advance.** The race map is secret. Don't put
  waypoints, maps or anything else about a specific track in your driver,
  and don't try to find the race map. A driver tuned on the practice maps
  is fine; a driver that only works on one map won't win anyway.
- **Reading the simulator.** No reaching into the simulator, the race
  runner, other drivers or the other car's state, and no changing them.
  If you didn't get it through `scan` or `odom`, you can't use it.
- **Files, network, processes.** Don't write files, use the network, start
  threads or processes, or read anything outside your own folder.
- **Being deliberately slow or disruptive.** Don't try to crash the runner,
  use up memory, or ram other cars on purpose.

Breaking these gets you disqualified (DQ) from the race. The organizer reads
every submission. If you're not sure whether something is allowed, ask first.

## 5. The car

Everyone drives the same simulated F1TENTH car: 58 cm long, 31 cm wide, a
270 degree lidar with 1080 beams, steering up to 0.4189 rad (about 24
degrees) either way, and a top speed of 20 m/s. The simulator is the official
F1TENTH gym v0.2.1 with its default car settings, and the lidar noise seed is
the same for everyone.

## 6. Time limit per step

Your `act()` gets **20 ms** per call on the organizer's computer. If a call
takes longer, its command is thrown away and the car keeps doing what it did
before, as if your computer lagged. Results show these as "late steps". A
driver with many late steps may be disqualified. Simple numpy code takes
well under 1 ms, so this only matters if you do heavy planning.

## 7. Race format

Race day has three rounds, all on the secret track: a time trial, two heats
of 4 cars, and a final of 4 cars.

### How a race works (all rounds)

- Races are **5 laps** from a standing start. Laps count when the car
  crosses the start/finish line going forwards.
- **Crash:** touching a wall adds **5 seconds**. The car is put back where it
  was about 1 second earlier, stopped, and carries on. If another car is near
  that spot, it is put back a little further so it doesn't land on anyone.
- **Wrong way:** driving more than **3 meters** backwards around the lap
  counts as a crash: 5 seconds, and the car is put back a little before the
  spot where it turned around, facing the right way, stopped. Backing up a
  short way to get off a wall is fine.
- **The chequered flag:** the first car to complete all laps finishes the
  race. Every other car finishes the next time it crosses the line, even if
  it is a lap or more behind ("+1 lap"). Cars that haven't crossed the line
  **60 seconds** after the winner are classified with the laps they have done.
- **Finishing order:** most laps completed first, then lowest total time
  (race time + penalties). A penalty can cost you places.
- **DNF (did not finish)** happens only for real trouble: more than **5
  crashes**, stuck in one place for 10 seconds, a Python error in your
  driver, or a single lap taking longer than **120 seconds**. DNF cars are
  ranked after everyone who finished, by laps completed. Being slow is not
  a DNF.
- The lap limit is only a safety net: a normal lap takes 30 to 60 seconds.
  It catches a car that keeps moving but never completes a lap, for example
  one that creeps along, so a race can't run forever.

### Round 1: time trial (qualifying)

Each car runs alone. Lowest total time wins and sets the order for the
heats. Everyone gets a time trial result, even if they don't make the heats.

### Round 2: heats

The top 8 qualifiers race in two heats of 4, seeded so both heats are even:
heat A has qualifiers 1, 4, 5 and 8; heat B has 2, 3, 6 and 7. With 6 or 7
entries the heats are smaller (6: heat A has 1, 4, 5 and heat B has 2, 3,
6). With fewer than 6 entries there are no heats, and the top 4 go straight
to the final. The organizer may add a computer driver (one of the kit's
samples) to fill a heat; it races and scores like everyone else.

- Each heat is **2 legs**. In leg 1 the grid is in qualifying order (fastest
  on pole); in leg 2 the grid is reversed, so everyone has to overtake.
- **Points per leg:** 1st 10, 2nd 6, 3rd 3, 4th 1. A DNF scores 0.
- The heat ranking is by total points. Ties go to more laps completed, then
  the lower combined time over both legs.
- The top **2** of each heat go to the final.

### Round 3: final

The 4 finalists race 2 legs with the same points as the heats. The leg 1
grid is the two heat winners first, then the two runners-up, each pair in
qualifying order. Leg 2 reverses the grid. Most points wins the Winter Cup.

### Contact between cars

- The car that runs into another car from behind gets the crash penalty and
  is put back. If two cars touch side by side, both do.
- A car that is going the wrong way, or backing up, is always the one at
  fault when it touches a car going the right way.
- Only the moment of contact is judged, so two cars rubbing for a while get
  one penalty, not one every step.
- Finished and retired cars leave the track straight away, so they block
  nobody.

## 8. Fairness and decisions

The organizer runs every race on the same computer with the same settings,
and publishes the results tables and replays. The organizer may rerun a race
if something goes wrong with the runner itself. Anything these rules don't
cover is decided by the organizer, and those decisions are final.

Have fun with it. The point is to learn how autonomous racing works and to
show up in spring ready for the real cars.
