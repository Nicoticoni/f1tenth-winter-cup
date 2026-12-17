"""What a driver sees and what it may send back.

Every driver is a class called ``Driver`` in ``drivers/<team>/driver.py``:

    class Driver:
        def reset(self):                 # optional, called before every race
            ...
        def act(self, scan, odom):       # called 100 times per simulated second
            return speed, steering       # m/s, radians (positive = turn left)

``scan`` is a numpy array of 1080 lidar ranges in meters, from the car's
right (-135 degrees) to its left (+135 degrees). ``scan[540]`` points
straight ahead. ``SCAN_ANGLES[i]`` is the angle of ``scan[i]`` in radians.
"""
from dataclasses import dataclass

import numpy as np

NUM_BEAMS = 1080
FOV = 4.7                      # lidar field of view, radians (about 270 degrees)
MAX_RANGE = 30.0               # lidar max range, meters
SCAN_ANGLES = -FOV / 2 + np.arange(NUM_BEAMS) * (FOV / (NUM_BEAMS - 1))

MAX_STEERING = 0.4189          # radians, about 24 degrees, either way
MAX_SPEED = 20.0               # m/s the simulated motor can reach
MIN_SPEED = -5.0               # m/s, reversing
DT = 0.01                      # simulated seconds between two calls to act()

CAR_LENGTH = 0.58              # meters
CAR_WIDTH = 0.31
WHEELBASE = 0.33


@dataclass(frozen=True)
class Odometry:
    """The car's own motion, like wheel odometry plus an IMU on the real car."""

    x: float          # meters, map frame
    y: float          # meters, map frame
    theta: float      # heading, radians, map frame
    speed: float      # forward speed, m/s
    yaw_rate: float   # turning rate, rad/s (positive = turning left)
    t: float          # race clock, seconds since the start


def angle_to_index(angle):
    """Index of the lidar beam closest to ``angle`` (radians, 0 = straight ahead)."""
    i = int(round((angle + FOV / 2) / (FOV / (NUM_BEAMS - 1))))
    return min(max(i, 0), NUM_BEAMS - 1)
