"""Wall Follow: the simplest driver that gets around a track.

It keeps a fixed distance from one wall with a PD controller, the F1TENTH
Lab 3 method (https://f1tenth-coursekit.readthedocs.io/):

    b = range straight out to the side (90 degrees)
    a = range THETA degrees further forward
    alpha    = how much the car points toward or away from the wall
    distance = b * cos(alpha), then predicted LOOKAHEAD meters ahead
    error    = TARGET - distance  ->  steer to make the error zero

Start here if you are new. Change TARGET, KP and KD and see what happens,
switch SIDE, then make it faster on the straights.
"""
import math

import numpy as np

from winter_cup.api import angle_to_index, MAX_STEERING

NAME = "Wall Follow (sample)"

SIDE = "left"             # which wall to follow: "right" or "left"
TARGET = 0.9              # meters to keep from that wall
KP = 0.8                  # steer this much (rad) per meter of error
KD = 0.10                 # damping: resists fast changes of the error
LOOKAHEAD = 1.0           # meters: correct for where the car will be
THETA = math.radians(45)  # angle between the two beams we use
SPEED_STRAIGHT = 3.0      # m/s when the steering is small
SPEED_CORNER = 1.8        # m/s when it is large


class Driver:
    def __init__(self):
        sign = -1 if SIDE == "right" else 1          # right side = negative angles
        self.sign = sign
        self.i_b = angle_to_index(sign * math.radians(90))
        self.i_a = angle_to_index(sign * (math.radians(90) - THETA))
        self.prev_error = None

    def reset(self):
        self.prev_error = None

    def act(self, scan, odom):
        a = float(np.mean(scan[self.i_a - 2:self.i_a + 3]))
        b = float(np.mean(scan[self.i_b - 2:self.i_b + 3]))
        # alpha > 0 means the car points away from the wall
        alpha = math.atan2(a * math.cos(THETA) - b, a * math.sin(THETA))
        distance = b * math.cos(alpha) + LOOKAHEAD * math.sin(alpha)

        error = TARGET - distance                  # > 0: too close to the wall
        if self.prev_error is None:
            self.prev_error = error
        derivative = (error - self.prev_error) / 0.01
        self.prev_error = error

        # too close to a right wall -> steer left (positive), and the other way round
        steering = -self.sign * (KP * error + KD * derivative)
        steering = max(-MAX_STEERING, min(MAX_STEERING, steering))
        speed = SPEED_STRAIGHT if abs(steering) < 0.15 else SPEED_CORNER
        return speed, steering
