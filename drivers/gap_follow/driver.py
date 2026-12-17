"""Follow the Gap: a reactive driver that steers toward the biggest opening.

This is the classic F1TENTH Lab 4 idea (https://f1tenth-coursekit.readthedocs.io/):

1. Look only at the beams in front of the car and cap long ranges.
2. Make obstacles "fatter" by half a car width, so the car never aims
   at a gap it cannot fit through or at the edge of a corner
   (this trick is called disparity extension).
3. Put a safety bubble around the closest point.
4. Find the biggest gap (the longest run of open beams).
5. Aim between the middle and the deepest point of that gap.
6. Go fast when the steering is small and the road ahead is long.

Ideas to make it faster: tune the numbers below, brake earlier for corners,
pick a smarter target, or remember the track on the first lap.
"""
import numpy as np

from winter_cup.api import SCAN_ANGLES, MAX_STEERING

NAME = "Gap Follow (sample)"


class Driver:
    def __init__(self):
        self.front = np.abs(SCAN_ANGLES) < np.radians(110)   # beams we look at
        self.angles = SCAN_ANGLES[self.front]
        self.step = SCAN_ANGLES[1] - SCAN_ANGLES[0]
        self.max_range = 8.0       # meters, longer ranges are capped
        self.half_car = 0.30       # meters: half the car width plus a margin
        self.bubble = 0.35         # meters kept clear around the closest point
        self.gap_threshold = 1.0   # meters: a beam this long counts as open
        self.max_speed = 6.0
        self.min_speed = 1.5

    def reset(self):
        pass

    def act(self, scan, odom):
        r = np.clip(scan[self.front], 0.0, self.max_range)

        # 2. disparity extension: where the range jumps, spread the nearer
        #    distance sideways by half a car width
        out = r.copy()
        jumps = np.nonzero(np.abs(np.diff(r)) > 0.3)[0]
        for i in jumps:
            near = min(r[i], r[i + 1])
            width = int(np.ceil(np.arctan2(self.half_car, max(near, 0.05)) / self.step))
            if r[i] < r[i + 1]:          # obstacle edge on the right side of the jump
                lo, hi = i + 1, min(i + 1 + width, len(r))
            else:                        # obstacle edge on the left side of the jump
                lo, hi = max(i - width + 1, 0), i + 1
            out[lo:hi] = np.minimum(out[lo:hi], near)
        r = out

        # 3. safety bubble around the closest point
        closest = int(np.argmin(r))
        half_angle = np.arctan2(self.bubble, max(r[closest], 0.05))
        r = r.copy()
        r[np.abs(self.angles - self.angles[closest]) < half_angle] = 0.0

        # 4. biggest gap = longest run of open beams
        open_ = np.append(r > self.gap_threshold, False)
        best_len, best_start, start = 0, 0, None
        for i, o in enumerate(open_):
            if o and start is None:
                start = i
            elif not o and start is not None:
                if i - start > best_len:
                    best_len, best_start = i - start, start
                start = None
        if best_len == 0:                                  # boxed in: crawl and turn
            return 0.5, 0.0

        # 5. target: halfway between the gap's middle and its deepest point
        gap = r[best_start:best_start + best_len]
        deepest = best_start + int(np.argmax(gap))
        middle = best_start + best_len // 2
        target = (deepest + middle) // 2
        steering = float(np.clip(self.angles[target], -MAX_STEERING, MAX_STEERING))

        # 6. speed from steering and the free road straight ahead
        ahead = float(np.min(scan[np.abs(SCAN_ANGLES) < np.radians(6)]))
        speed = self.max_speed * (1.0 - 0.7 * abs(steering) / MAX_STEERING)
        speed = min(speed, 0.8 + 0.9 * ahead)
        return float(np.clip(speed, self.min_speed, self.max_speed)), steering
