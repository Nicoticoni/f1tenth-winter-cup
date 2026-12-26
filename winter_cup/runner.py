"""Runs one race on the F1TENTH gym: lap timing, crashes, penalties, the flag.

The gym (f110_gym v0.2.1) does the physics and the lidar. This file adds the
race rules on top: a start/finish line, N laps, a respawn and time penalty
after every crash, contact between cars, a per-step compute budget, the
chequered flag, and a recorded trace for video.

How a race ends (like a real race):

- The first car to complete all laps takes the chequered flag.
- After that, every other car finishes the next time it crosses the line,
  even if it is a lap or more down ("+1 lap").
- Cars that have not crossed the line ``finish_window`` seconds after the
  flag are classified with the laps they have completed.
- A car that drives the wrong way around the lap is penalized like a crash
  and put back facing the right way.
- Only real trouble ends a race early (DNF): a driver error, too many
  crashes, being stuck, or a single lap taking longer than the lap limit.
"""
import math
import time
import traceback
import warnings
from collections import deque
from dataclasses import dataclass, field
from itertools import combinations
from typing import List, Optional

import numpy as np

from .api import CAR_LENGTH, CAR_WIDTH, DT, MAX_SPEED, MAX_STEERING, MIN_SPEED, Odometry
from .loader import LoadedDriver

warnings.filterwarnings("ignore", message="Chosen integrator is RK4")
from f110_gym.envs.collision_models import collision, get_vertices  # noqa: E402
from f110_gym.envs.f110_env import F110Env  # noqa: E402

RECORD_EVERY = 4   # steps; 4 x 0.01 s = 25 frames per second of race time


@dataclass
class RaceConfig:
    laps: int = 5
    step_budget: float = 0.020      # wall-clock seconds a driver may take per act() call
    crash_penalty: float = 5.0      # seconds added per crash
    max_crashes: int = 5            # one more than this and the car is out (DNF)
    lap_time_limit: Optional[float] = None   # seconds for any single lap; None = the map's value (default 120)
    stuck_time: float = 10.0        # DNF if the car stays within 1 m for this long
    respawn_back: float = 1.0       # after a crash, put the car back where it was this long ago
    respawn_clearance: float = 1.0  # ...or further back, so it lands at least this far (m) from other cars
    wrong_way: float = 3.0          # meters backwards around the lap before it counts as a wrong-way crash
    finish_window: float = 60.0     # after the flag, cars still out are classified after this long
    seed: int = 12345
    verbose: bool = True


@dataclass
class CarResult:
    name: str
    display: str
    status: str = "RUNNING"         # RUNNING, FINISHED, DNF, DQ
    reason: str = ""
    laps: int = 0
    lap_times: List[float] = field(default_factory=list)
    finish_time: Optional[float] = None   # race clock when the car took the flag (or was classified)
    crashes: int = 0
    contacts: int = 0               # crashes that were contact with another car (included in crashes)
    wrong_ways: int = 0             # crashes that were for driving the wrong way (included in crashes)
    penalty: float = 0.0
    late_steps: int = 0
    steps: int = 0
    max_step_ms: float = 0.0
    distance: float = 0.0
    grid: int = 0

    @property
    def total_time(self):
        return None if self.finish_time is None else self.finish_time + self.penalty

    @property
    def best_lap(self):
        return min(self.lap_times) if self.lap_times else None


class _Car:
    def __init__(self, idx, loaded: LoadedDriver, pose, track, grid):
        self.idx = idx
        self.loaded = loaded
        self.res = CarResult(name=loaded.name, display=loaded.display, grid=grid)
        self.net = -1 if track.side_of_line(pose[0], pose[1]) < 0 else 0   # cars behind the line
        self.marks = [0.0]          # race clock at start and at each completed lap
        self.cmd = (0.0, 0.0)       # (speed, steering) actually applied
        self.prev = (pose[0], pose[1])
        self.history = deque(maxlen=int(5.0 / DT))
        self.anchor = (pose[0], pose[1])
        self.anchor_t = 0.0
        self.samples = []
        # way around the lap, in meters driven forwards (backwards counts down)
        self.track = track
        self.at = track.progress(pose[0], pose[1])
        self.way = track.progress_change(0.0, self.at)     # from the line; < 0 on the grid behind it
        self.best_way = self.way
        self.recent_way = deque([self.way], maxlen=int(0.25 / DT))
        self.good = deque([(0.0, pose[0], pose[1], pose[2], self.way)], maxlen=int(20.0 / DT))   # right-way poses
        self.turned_at = 0.0        # way around the lap at the latest wrong-way penalty
        self.turned_again = 0       # how many of them in a row without getting past that spot

    def moved(self, x, y):
        """Update the way around the lap; returns the change (< 0 is backwards)."""
        at = self.track.progress(x, y)
        change = self.track.progress_change(self.at, at)
        self.at = at
        self.way += change
        return change

    def follow(self, t, x, y, th):
        self.moved(x, y)
        self.recent_way.append(self.way)
        if self.way >= self.best_way:
            self.best_way = self.way
            if self.track.faces_forward(x, y, th):
                self.good.append((t, x, y, th, self.way))

    def sample(self, t, x, y, th):
        """One frame for the replay (see render_video)."""
        r = self.res
        return (round(t, 3), x, y, th, max(r.laps, 0), r.status, r.crashes,
                self.way / self.track.lap_length, r.penalty)

    @property
    def backwards(self):
        """Meters this car is behind the furthest point it reached."""
        return self.best_way - self.way

    @property
    def going_backwards(self):
        """True while the car is moving the wrong way around (not just nudging back)."""
        return self.backwards > 0.5 and self.recent_way[-1] < self.recent_way[0] - 0.1


class _Race:
    """State shared by all cars in one race."""

    def __init__(self, cfg, log):
        self.cfg = cfg
        self.log = log
        self.flag_t = None          # race clock when the leader took the chequered flag


def _status_line(c, t):
    return f"[{t:7.2f}s] {c.res.name}: "


def _laps_down(n):
    return f"+{n} lap" + ("s" if n > 1 else "")


def run_race(track, drivers: List[LoadedDriver], grid_poses, cfg: RaceConfig, record=True):
    """Race ``drivers`` (already loaded) from ``grid_poses``. Returns (results, traces)."""
    n = len(drivers)
    env = F110Env(map=track.yaml_path[:-len(".yaml")], map_ext=track.image_ext, num_agents=n, seed=cfg.seed)
    obs, _, _, _ = env.reset(np.array(grid_poses, dtype=float))
    cars = [_Car(i, d, grid_poses[i], track, grid=i + 1) for i, d in enumerate(drivers)]
    log = print if cfg.verbose else (lambda *a, **k: None)
    race = _Race(cfg, log)
    for c in cars:
        try:
            c.loaded.instance.reset() if hasattr(c.loaded.instance, "reset") else None
        except Exception:
            traceback.print_exc(limit=3)
            _out(c, "DNF", "driver error in reset()", env)

    t = 0.0
    step = 0
    lap_limit = cfg.lap_time_limit or track.lap_time_limit
    touching = set()                # pairs of car indices whose bodies overlap

    while True:
        running = [c for c in cars if c.res.status == "RUNNING"]
        if not running:
            break
        if race.flag_t is not None and t > race.flag_t + cfg.finish_window:
            for c in running:
                _classify_at_end(c, cfg, env)
            break

        # ---- ask every active driver for a command ----------------------
        actions = np.zeros((n, 2))
        for c in cars:
            i = c.idx
            if c.res.status != "RUNNING":
                continue
            odom = Odometry(x=float(obs["poses_x"][i]), y=float(obs["poses_y"][i]),
                            theta=float(obs["poses_theta"][i]), speed=float(obs["linear_vels_x"][i]),
                            yaw_rate=float(obs["ang_vels_z"][i]), t=t)
            scan = np.array(obs["scans"][i], dtype=float)
            t0 = time.perf_counter()
            try:
                out = c.loaded.instance.act(scan, odom)
                speed, steering = float(out[0]), float(out[1])
                if not (math.isfinite(speed) and math.isfinite(steering)):
                    raise ValueError(f"act() returned a non-number: {out!r}")
            except Exception as e:  # driver bug: the car stops and retires
                print(_status_line(c, t) + "driver error, car retired:\n" + traceback.format_exc(limit=3))
                _out(c, "DNF", f"driver error: {type(e).__name__}: {e}"[:120], env)
                continue
            elapsed = time.perf_counter() - t0
            c.res.steps += 1
            c.res.max_step_ms = max(c.res.max_step_ms, elapsed * 1000)
            if elapsed > cfg.step_budget:
                c.res.late_steps += 1      # too slow: this command is dropped, the last one holds
            else:
                c.cmd = (min(max(speed, MIN_SPEED), MAX_SPEED), min(max(steering, -MAX_STEERING), MAX_STEERING))
            actions[i] = (c.cmd[1], c.cmd[0])   # the gym wants [steering, speed]

        obs, _, _, _ = env.step(actions)
        t += DT
        step += 1

        # ---- rules: laps and the flag --------------------------------------
        for c in cars:
            i = c.idx
            x, y, th = float(obs["poses_x"][i]), float(obs["poses_y"][i]), float(obs["poses_theta"][i])
            if c.res.status == "RUNNING":
                c.res.distance += math.hypot(x - c.prev[0], y - c.prev[1])
                _count_laps(c, track, c.prev, (x, y), t, race)
                c.prev = (x, y)
                c.history.append((t, x, y, th))
                c.follow(t, x, y, th)
                if c.res.status == "FINISHED":
                    _park(c, env)      # finished cars leave the track so they block nobody
                elif t - c.marks[-1] > lap_limit:
                    log(_status_line(c, t) + f"lap {c.res.laps + 1} took longer than {lap_limit:.0f} s, out")
                    _out(c, "DNF", f"lap {c.res.laps + 1} over the {lap_limit:.0f} s lap limit", env)

        # ---- rules: contact between cars -----------------------------------
        active = [c for c in cars if c.res.status == "RUNNING"]
        at_fault = set()
        if len(active) > 1:
            verts = {c.idx: get_vertices(np.array([obs["poses_x"][c.idx], obs["poses_y"][c.idx],
                                                   obs["poses_theta"][c.idx]], dtype=float),
                                         CAR_LENGTH, CAR_WIDTH) for c in active}
            now = {(a.idx, b.idx) for a, b in combinations(active, 2) if collision(verts[a.idx], verts[b.idx])}
            for i, j in now - touching:            # only a new contact is judged
                if cars[i].going_backwards != cars[j].going_backwards:
                    at_fault.add(i if cars[i].going_backwards else j)   # the wrong-way car is at fault
                    continue
                if _is_at_fault(obs, i, j):
                    at_fault.add(i)
                if _is_at_fault(obs, j, i):
                    at_fault.add(j)
            touching = now
        else:
            touching = set()

        # ---- rules: crashes, stuck -----------------------------------------
        for c in cars:
            if c.res.status != "RUNNING":
                continue
            i = c.idx
            crashed_wall = bool(env.sim.agents[i].in_collision)
            wrong_way = c.backwards > cfg.wrong_way
            if crashed_wall or i in at_fault or wrong_way:
                if crashed_wall:
                    what = "crashed"
                elif i in at_fault:
                    c.res.contacts += 1
                    what = "ran into another car"
                else:
                    c.res.wrong_ways += 1
                    what = "drove the wrong way"
                _crash(c, cars, env, track, t, race, what)
                continue
            x, y = float(obs["poses_x"][i]), float(obs["poses_y"][i])
            if math.hypot(x - c.anchor[0], y - c.anchor[1]) > 1.0:
                c.anchor, c.anchor_t = (x, y), t
            elif t - c.anchor_t > cfg.stuck_time:
                log(_status_line(c, t) + f"stuck for {cfg.stuck_time:.0f} s, out")
                _out(c, "DNF", f"stuck for {cfg.stuck_time:.0f} s", env)

        if record and step % RECORD_EVERY == 0:
            for c in cars:
                i = c.idx
                c.samples.append(c.sample(t, float(obs["poses_x"][i]), float(obs["poses_y"][i]),
                                          float(obs["poses_theta"][i])))

    if record:      # one last frame, so the replay ends on the final result
        for c in cars:
            last = c.samples[-1] if c.samples else (0.0, *grid_poses[c.idx])
            c.samples.append(c.sample(last[0] + RECORD_EVERY * DT, *last[1:4]))

    traces = [{"name": c.res.name, "display": c.res.display, "samples": c.samples,
               "marks": c.marks, "laps": cfg.laps, "total": c.res.total_time, "final_laps": c.res.laps}
              for c in cars]
    return [c.res for c in cars], traces


def _count_laps(c, track, a, b, t, race):
    cfg = race.cfg
    sign, frac = track.crossing(a[0], a[1], b[0], b[1])
    if sign == 0:
        return
    c.net += sign
    if c.net > c.res.laps and c.net >= 1:
        t_cross = t - DT + frac * DT
        c.res.laps = c.net
        c.res.lap_times.append(t_cross - c.marks[-1])
        c.marks.append(t_cross)
        race.log(f"[{t_cross:7.2f}s] {c.res.name}: lap {c.res.laps} in {c.res.lap_times[-1]:.3f} s")
        if c.res.laps >= cfg.laps or race.flag_t is not None:
            c.res.status = "FINISHED"
            c.res.finish_time = t_cross
            if c.res.laps < cfg.laps:
                c.res.reason = _laps_down(cfg.laps - c.res.laps)
            if race.flag_t is None:
                race.flag_t = t_cross
                race.log(f"[{t_cross:7.2f}s] {c.res.name}: takes the chequered flag")
            race.log(f"[{t_cross:7.2f}s] {c.res.name}: FINISHED {c.res.reason}".rstrip()
                     + f", {t_cross:.3f} s + {c.res.penalty:.0f} s penalties")


def _classify_at_end(c, cfg, env):
    """The finish window after the flag is over: classify the car on the laps it has completed."""
    if c.res.laps >= 1:
        c.res.status = "FINISHED"
        c.res.finish_time = c.marks[-1]
        c.res.reason = _laps_down(cfg.laps - c.res.laps) + ", out at the end of the finish window"
        _park(c, env)
    else:
        _out(c, "DNF", "no lap completed by the end of the race", env)


def _is_at_fault(obs, i, j):
    """Car i touched car j. Car i is at fault if j is ahead of it (it ran into j)."""
    xi, yi, thi = obs["poses_x"][i], obs["poses_y"][i], obs["poses_theta"][i]
    xj, yj, thj = obs["poses_x"][j], obs["poses_y"][j], obs["poses_theta"][j]
    ahead_of_i = (xj - xi) * math.cos(thi) + (yj - yi) * math.sin(thi)    # > 0: j is in front of i
    ahead_of_j = (xi - xj) * math.cos(thj) + (yi - yj) * math.sin(thj)
    if abs(ahead_of_i) < 0.15 and abs(ahead_of_j) < 0.15:
        return True          # side by side: both are penalized
    return ahead_of_i > ahead_of_j


def _crash(c, cars, env, track, t, race, what):
    cfg = race.cfg
    c.res.crashes += 1
    c.res.penalty += cfg.crash_penalty
    if c.res.crashes > cfg.max_crashes:
        race.log(_status_line(c, t) + f"{what}; crash {c.res.crashes}, out of the race")
        _out(c, "DNF", f"more than {cfg.max_crashes} crashes", env)
        return
    # Respawn where the car was respawn_back seconds ago, stopped. If another car
    # is near that spot, go further back so the car is not dropped onto it.
    # A car that was going the wrong way goes back to where it last went the right way.
    # It had started to turn there, so go 2 m before that spot, and further each time
    # it turns around again at the same place, or it would just repeat the same turn.
    turned = c.going_backwards or c.backwards > cfg.wrong_way
    if turned:
        c.turned_again = c.turned_again + 1 if c.best_way < c.turned_at + 5.0 and c.turned_again else 1
        c.turned_at = max(c.best_way, c.turned_at) if c.turned_again > 1 else c.best_way
        candidates = [g[:4] for g in c.good if g[4] <= c.turned_at - 2.0 * c.turned_again] or [c.good[0][:4]]
    else:
        target = t - cfg.respawn_back
        candidates = [h for h in c.history if h[0] <= target] or [c.history[0]]
    others = [env.sim.agents[o.idx].state[0:2] for o in cars if o is not c and o.res.status == "RUNNING"]
    pose = candidates[0]
    for h in reversed(candidates):
        if all(math.hypot(h[1] - ox, h[2] - oy) >= cfg.respawn_clearance for ox, oy in others):
            pose = h
            break
    _, x, y, th = pose
    old = c.prev
    env.sim.agents[c.idx].reset(np.array([x, y, th]))
    _count_laps(c, track, old, (x, y), t, race)   # going back over the line undoes a lap
    c.prev = (x, y)
    # being put back is not driving backwards: lower the mark by the same distance
    # (after a wrong-way respawn the car starts again with a clean slate)
    change = c.moved(x, y)
    c.best_way = c.way if turned else max(c.best_way + min(change, 0.0), c.way)
    c.recent_way.clear()
    c.recent_way.append(c.way)
    while len(c.good) > 1 and c.good[-1][0] > pose[0]:
        c.good.pop()
    c.anchor, c.anchor_t = (x, y), t
    c.history.clear()
    c.history.append((t, x, y, th))
    c.cmd = (0.0, 0.0)
    race.log(_status_line(c, t) + f"{what}; crash {c.res.crashes}, +{cfg.crash_penalty:.0f} s, back on track")


def _out(c, status, reason, env):
    c.res.status, c.res.reason = status, reason
    _park(c, env)


def _park(c, env):
    """Take a retired car off the track so it does not block anyone."""
    env.sim.agents[c.idx].reset(np.array([-1000.0 - 10 * c.idx, -1000.0, 0.0]))
