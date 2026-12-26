# Getting started

You don't need ROS, a real car or any robotics background for this. If you
can write a Python function, you can race. Plan on an evening to get a car
around the track and the rest of the break to make it fast.

## 1. Open the simulator

First make your own copy of the repo: sign in to GitHub and press **Fork** at
the top right of the [Winter Cup page](https://github.com/Nicoticoni/f1tenth-winter-cup).
You work in your fork and submit from it later.

Easiest way to run it: on **your fork's** page press **Code → Codespaces →
Create codespace on main**. Wait for it to build the first time. You get VS Code in your browser
with a terminal at the bottom. (Other ways to set up are in the README.)

In the terminal, run:

```bash
python race.py timetrial gap_follow --map berlin --laps 3 --video
```

You should see three lap times. The replay is saved as
`results/<time>_timetrial_berlin/timetrial.mp4`. In Codespaces, right-click the
file in the file list and choose **Download** to watch it.

## 2. How a driver works

The simulator calls your driver 100 times per simulated second. Each time it
hands you two things and expects two numbers back:

```python
def act(self, scan, odom):
    ...
    return speed, steering
```

- **`scan`**: what the lidar sees. 1080 distances in meters, sweeping 270
  degrees from the car's right to its left. `scan[540]` is straight ahead,
  `scan[180]` is straight right, `scan[900]` is straight left.
  `SCAN_ANGLES[i]` gives the angle of `scan[i]` in radians.
- **`odom`**: the car's own motion: `odom.speed` (m/s), `odom.yaw_rate`,
  `odom.x`, `odom.y`, `odom.theta` (position and heading on the map) and
  `odom.t` (race clock).
- **`speed`**: what you want the car to go, in m/s.
- **`steering`**: front wheel angle in radians, positive turns left, at most
  0.4189 (about 24 degrees) either way.

The car is the size of a real F1TENTH car (58 cm long). If it touches a wall
it is put back where it was one second earlier, with a 5 second penalty.

## 3. Make your own driver

```bash
cp -r drivers/template drivers/team_rocket      # your own name, lowercase and _
python race.py timetrial team_rocket --map berlin --laps 1
```

The template just creeps forward and crashes. Open
`drivers/team_rocket/driver.py`, set `NAME` to your car's name and start
writing `act()`. Two good ways in:

1. **Start from wall following.** Copy `drivers/wall_follow/driver.py` into
   your folder. It keeps a fixed distance from the left wall with a PD
   controller. Change `TARGET`, `KP` and `KD` and watch what happens.
2. **Start from Follow the Gap.** Copy `drivers/gap_follow/driver.py`. It
   steers toward the biggest opening in the lidar scan and already finishes
   every practice map. Make it faster.

You can split your code over several files in your folder and import them
with a dot: `from .planner import plan`.

## 4. Practice on tracks you haven't seen

The race map is secret, so a car that only works on berlin will not win.
Make new tracks whenever you like:

```bash
python tools/make_track.py --seed 7
python race.py timetrial team_rocket --map generated/track_7 --laps 3 --video
```

Every seed gives a different loop. `--width 2.0` makes it narrower,
`--min-radius 2.0` makes the corners tighter, `--length 200` makes it longer.

Race against the samples or friends' drivers, up to 4 cars at once (the
finals are 4-car races, so practice overtaking):

```bash
python race.py race team_rocket gap_follow wall_follow --map practice_2 --laps 3 --video
```

## 5. Before you submit

```bash
python race.py check team_rocket
```

It drives one lap on three maps and tells you if anything fails: errors,
crashes out, or being too slow to compute (each `act()` call gets 20 ms).

## 6. Submit your driver

Save your work to your fork. In the terminal, with your own folder name:

```bash
git add drivers/team_rocket
git commit -m "Add team_rocket"
git push
```

Then open the pull request:

1. Go to your fork's page on GitHub and press **Contribute → Open pull
   request**. (No button? Press **Pull requests → New pull request**.)
2. Check that the list of changed files shows only your own folder, and press
   **Create pull request**.
3. The check starts once the organizer approves it (GitHub asks for this the
   first time you contribute). A green check means your driver is valid. On a
   red X, press **Details** to see what failed.

To update your driver before the deadline, commit and push again: an open
pull request updates by itself. If it was already merged, open a new one.

If the kit gets an update, press **Sync fork** on your fork's page and run
`git pull`.

**Pull requests are public:** others can see your code once you open one.

## Ideas to go faster

- Go faster on straights and brake before corners: look how far the track
  is clear straight ahead and set speed from that.
- Make steering gentler at high speed, so the car doesn't wobble.
- Cut corners: aim for the inside of a turn instead of the middle of the gap.
- Remember the track. You get `odom.x` and `odom.y`, so on lap 1 you can
  record where the track goes and plan a racing line for laps 2 to 5. That's
  allowed and it's how the fast teams win.
- Racing others: watch for cars in your scan and pass on the side with more
  room. Running into a car from behind costs you 5 seconds, and in leg 2 of
  the heats and final the grid is reversed, so the fast cars start at the back.
- Don't turn around when you're boxed in: slow down and wait for a gap.
  Driving the wrong way costs 5 seconds, like a crash.

## Learning more

The official F1TENTH / RoboRacer course teaches exactly these algorithms,
with lectures and lab write-ups:

- Course home: <https://f1tenth-coursekit.readthedocs.io/>
- Lab 4, Follow the Gap: <https://f1tenth-coursekit.readthedocs.io/en/stable/assignments/labs/lab4.html>
- Lab code from the course: <https://github.com/f1tenth/f1tenth_labs_openrepo>

The course labs use ROS 2 on the real car. You don't need ROS for the
Winter Cup: the ideas carry over, and `act()` is the same job a ROS node does.
What you write here is a good head start for the real cars in the spring.

## Stuck?

- `ModuleNotFoundError: f110_gym`: you're outside the Codespace or Docker
  container, or the install didn't run. Run `sh scripts/install.sh`.
- The car spins or drives backwards: check the sign of your steering.
  Positive is left.
- `late steps` in the results: your `act()` took longer than 20 ms. Those
  commands were thrown away and the car kept its previous command.
- `git push` is refused: you are probably in a copy of the original repo, not
  your fork. Open the Codespace from your fork.
- Ask in the team chat. Paste the command you ran and the error.
