"""Your team's driver. Copy this whole folder to drivers/<your_team_name>/.

Folder names: lowercase letters, digits and _ only, e.g. drivers/team_rocket/.
Test it:   python race.py timetrial team_rocket --map berlin --laps 3 --video
Check it:  python race.py check team_rocket
"""
import numpy as np

from winter_cup.api import SCAN_ANGLES, MAX_STEERING  # noqa: F401  (handy constants)

NAME = "Team Rocket"   # shown on the stream, 24 characters max


class Driver:
    def __init__(self):
        # Set up anything you need once (parameters, buffers, a map you build...).
        pass

    def reset(self):
        # Called right before every race. Clear anything left over from the last one.
        pass

    def act(self, scan, odom):
        """Called 100 times per simulated second.

        scan: numpy array of 1080 lidar ranges (meters). scan[0] points right
              (-135 deg), scan[540] straight ahead, scan[1079] left (+135 deg).
              SCAN_ANGLES[i] is the angle of scan[i] in radians.
        odom: odom.x, odom.y, odom.theta (pose in the map frame), odom.speed (m/s),
              odom.yaw_rate (rad/s), odom.t (race clock, s).

        Return (speed in m/s, steering angle in radians, positive = left).
        Steering is limited to +-0.4189 rad. You have 20 ms per call.
        """
        ahead = float(np.min(scan[530:551]))
        speed = 1.0 if ahead > 1.0 else 0.0
        steering = 0.0
        return speed, steering
