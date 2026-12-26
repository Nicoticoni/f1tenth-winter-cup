"""Loading a race map, its start pose and its start/finish line."""
import math
import os
from dataclasses import dataclass

import numpy as np
import yaml
from PIL import Image
from scipy.ndimage import distance_transform_edt
from scipy.sparse import coo_matrix
from scipy.sparse.csgraph import dijkstra

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
MAPS_DIR = os.path.join(REPO, "maps")


@dataclass
class Track:
    name: str
    yaml_path: str
    image_ext: str            # e.g. ".png", what the gym wants as map_ext
    resolution: float         # meters per pixel
    origin: tuple             # (x, y, yaw) of the bottom-left pixel
    free: np.ndarray          # bool image, True where a car can drive (row 0 = top)
    start: tuple              # (x, y, theta) where the line is and the pole car sits
    line_left: float          # start/finish line reaches this far left of start (m)
    line_right: float         # ... and this far right
    start_was_guessed: bool = False
    lap_time_limit: float = 120.0  # seconds per lap before a car is called DNF (yaml: lap_time_limit)
    lap_length: float = 0.0   # shortest way around (m), known once progress() has been used
    _progress: np.ndarray = None
    _cell: int = 1            # pixels per cell of the progress grid

    # ---- coordinates -------------------------------------------------
    @property
    def height(self):
        return self.free.shape[0]

    @property
    def width(self):
        return self.free.shape[1]

    def world_to_pixel(self, x, y):
        col = (np.asarray(x) - self.origin[0]) / self.resolution
        row = self.height - 1 - (np.asarray(y) - self.origin[1]) / self.resolution
        return col, row

    def pixel_to_world(self, col, row):
        x = self.origin[0] + np.asarray(col) * self.resolution
        y = self.origin[1] + (self.height - 1 - np.asarray(row)) * self.resolution
        return x, y

    def is_free(self, x, y, margin=0.0):
        col, row = self.world_to_pixel(x, y)
        c, r = int(round(float(col))), int(round(float(row)))
        if not (0 <= r < self.height and 0 <= c < self.width):
            return False
        if margin <= 0:
            return bool(self.free[r, c])
        m = int(math.ceil(margin / self.resolution))
        patch = self.free[max(r - m, 0):r + m + 1, max(c - m, 0):c + m + 1]
        return bool(patch.all())

    def ray_to_wall(self, x, y, angle, max_dist=15.0):
        """Distance from (x, y) along ``angle`` to the first non-free pixel."""
        step = self.resolution / 2
        d = 0.0
        while d < max_dist:
            if not self.is_free(x + d * math.cos(angle), y + d * math.sin(angle)):
                return d
            d += step
        return max_dist

    # ---- the start/finish line --------------------------------------
    def side_of_line(self, x, y):
        """Signed distance along the start heading: < 0 behind the line, >= 0 past it."""
        sx, sy, th = self.start
        return (x - sx) * math.cos(th) + (y - sy) * math.sin(th)

    def crossing(self, ax, ay, bx, by):
        """+1 if the move A->B crosses the finish line forwards, -1 backwards, else 0."""
        fa, fb = self.side_of_line(ax, ay), self.side_of_line(bx, by)
        if fa < 0 <= fb:
            sign = 1
        elif fb < 0 <= fa:
            sign = -1
        else:
            return 0, 0.0
        frac = fa / (fa - fb)
        qx, qy = ax + frac * (bx - ax), ay + frac * (by - ay)
        sx, sy, th = self.start
        lateral = -(qx - sx) * math.sin(th) + (qy - sy) * math.cos(th)
        if -self.line_right <= lateral <= self.line_left:
            return sign, frac
        return 0, 0.0

    # ---- which way round ----------------------------------------------
    def progress(self, x, y):
        """Meters from the start line to (x, y), going the right way around the lap:
        about 0 just past the line, about ``lap_length`` just behind it."""
        if self._progress is None:
            self._build_progress()
        col, row = self.world_to_pixel(x, y)
        r = min(max(int(round(float(row) / self._cell)), 0), self._progress.shape[0] - 1)
        c = min(max(int(round(float(col) / self._cell)), 0), self._progress.shape[1] - 1)
        return float(self._progress[r, c])

    def progress_change(self, a, b):
        """Progress from value ``a`` to value ``b`` the short way around: > 0 is forwards."""
        half = self.lap_length / 2
        return (b - a + half) % self.lap_length - half

    def faces_forward(self, x, y, th):
        """True if a car here, pointing along ``th``, points well along the track the
        right way around: the spot 1 m ahead of it is nearly 1 m further on."""
        ahead = self.progress(x + math.cos(th), y + math.sin(th))
        return self.progress_change(self.progress(x, y), ahead) > 0.8

    def _build_progress(self):
        """Shortest driving distance from the line to every spot, on a grid of about
        0.2 m, never crossing the line itself: that leaves one way around."""
        k = self._cell = max(int(round(0.2 / self.resolution)), 1)
        # keep clear of walls by more than half a diagonal step, so that no step
        # can jump over a thin wall (a car's center never gets this close anyway)
        clearance = distance_transform_edt(self.free)[::k, ::k]
        free = clearance > 0.75 * k
        ids = np.full(free.shape, -1)
        rows, cols = np.nonzero(free)
        ids[rows, cols] = np.arange(len(rows))
        x, y = self.pixel_to_world(cols * k, rows * k)
        sx, sy, th = self.start
        along = (x - sx) * math.cos(th) + (y - sy) * math.sin(th)
        lateral = -(x - sx) * math.sin(th) + (y - sy) * math.cos(th)
        at_line = (lateral >= -self.line_right) & (lateral <= self.line_left) & (np.abs(along) < 1.0)
        size, n = k * self.resolution, len(rows)
        src, dst, cost = [], [], []
        for dr, dc in ((0, 1), (1, 0), (1, 1), (1, -1)):
            r2, c2 = rows + dr, cols + dc
            ok = (r2 < free.shape[0]) & (c2 >= 0) & (c2 < free.shape[1])
            a = np.nonzero(ok)[0]
            b = ids[r2[a], c2[a]]
            a, b = a[b >= 0], b[b >= 0]
            over_line = at_line[a] & at_line[b] & ((along[a] < 0) != (along[b] < 0))
            a, b = a[~over_line], b[~over_line]
            src.append(a), dst.append(b), cost.append(np.full(len(a), size * math.hypot(dr, dc)))
        # one extra node stands for the line; it leads to the cells just past it
        first = np.nonzero(at_line & (along >= 0) & (along < 2 * size))[0]
        src.append(np.full(len(first), n)), dst.append(first), cost.append(along[first] + 1e-6)
        graph = coo_matrix((np.concatenate(cost), (np.concatenate(src), np.concatenate(dst))), shape=(n + 1, n + 1))
        dist = dijkstra(graph.tocsr(), directed=False, indices=n)[:n]
        reached = np.isfinite(dist)
        grid = np.full(free.shape, np.nan)
        grid[rows[reached], cols[reached]] = dist[reached]
        # walls get the value of the nearest track cell, so lookups at the edge work
        near = distance_transform_edt(np.isnan(grid), return_distances=False, return_indices=True)
        self._progress = grid[near[0], near[1]]
        just_behind = at_line & (along < 0) & (along > -2 * size) & reached
        self.lap_length = float(np.median((dist - along)[just_behind])) if just_behind.any() else float(dist[reached].max())


def resolve_map(name):
    """Turn ``berlin``, ``secret/cup`` or ``path/to/map.yaml`` into a yaml path."""
    candidates = [name, name + ".yaml", os.path.join(MAPS_DIR, name), os.path.join(MAPS_DIR, name + ".yaml")]
    for c in candidates:
        if os.path.isfile(c) and c.endswith(".yaml"):
            return os.path.abspath(c)
    raise FileNotFoundError(f"No map called '{name}'. Run `python race.py maps` to list them.")


def load_track(name):
    yaml_path = resolve_map(name)
    with open(yaml_path) as f:
        meta = yaml.safe_load(f)
    image_name = meta.get("image") or os.path.basename(yaml_path).replace(".yaml", ".png")
    ext = os.path.splitext(image_name)[1]
    expected = os.path.splitext(yaml_path)[0] + ext
    if not os.path.isfile(expected):
        raise FileNotFoundError(
            f"The gym looks for the map image at {expected}. Name the image like the yaml file.")
    img = np.array(Image.open(expected).convert("L"), dtype=np.float64)
    free = img > 128  # same threshold the gym uses
    origin = tuple(float(v) for v in meta["origin"])
    if abs(origin[2]) > 1e-9:
        raise ValueError("Maps with a rotated origin are not supported; set the origin yaw to 0.")
    track = Track(
        name=os.path.splitext(os.path.relpath(yaml_path, MAPS_DIR))[0] if yaml_path.startswith(MAPS_DIR) else os.path.basename(yaml_path)[:-5],
        yaml_path=yaml_path, image_ext=ext, resolution=float(meta["resolution"]),
        origin=origin, free=free, start=(0.0, 0.0, 0.0), line_left=3.0, line_right=3.0)

    if "lap_time_limit" in meta:
        track.lap_time_limit = float(meta["lap_time_limit"])
    if "start_pose" in meta:
        track.start = tuple(float(v) for v in meta["start_pose"])
    else:
        track.start = suggest_start(track)
        track.start_was_guessed = True
    sx, sy, th = track.start
    if not track.is_free(sx, sy, margin=0.2):
        raise ValueError(f"start_pose {track.start} of map {track.name} is in or touching a wall.")
    # The line spans the track at the start: measure to the walls on each side.
    track.line_left = track.ray_to_wall(sx, sy, th + math.pi / 2) + 0.3
    track.line_right = track.ray_to_wall(sx, sy, th - math.pi / 2) + 0.3
    return track


def suggest_start(track, seed=0):
    """Guess a start pose: a wide, straight spot in the middle of the track.

    Good enough for practice; for the race, put an explicit ``start_pose``
    in the map's yaml (tools/preview_map.py shows you where it is).
    """
    # Only pure white counts as track here, so unknown grey areas are ignored.
    clearance = distance_transform_edt(track.free) * track.resolution
    rows, cols = np.nonzero(clearance > 0.6)
    if len(rows) == 0:
        raise ValueError(f"Map {track.name} has no space wide enough to start a car.")
    rng = np.random.default_rng(seed)
    pick = rng.choice(len(rows), size=min(1500, len(rows)), replace=False)
    best, best_score = None, -1.0
    radius = int(3.0 / track.resolution)
    for k in pick:
        r, c = rows[k], cols[k]
        local = clearance[max(r - radius, 0):r + radius + 1, max(c - radius, 0):c + radius + 1]
        # be on the ridge: the widest point across the corridor
        if clearance[r, c] < 0.85 * local.max():
            continue
        rr, cc = np.nonzero(track.free[max(r - radius, 0):r + radius + 1, max(c - radius, 0):c + radius + 1])
        if len(rr) < 50:
            continue
        pts = np.stack([cc, -rr], 1).astype(float)
        pts -= pts.mean(0)
        evals, evecs = np.linalg.eigh(pts.T @ pts / len(pts))
        straightness = evals[1] / max(evals[0], 1e-6)
        score = min(straightness, 6.0) * min(clearance[r, c], 1.5)
        if score > best_score:
            d = evecs[:, 1]
            best_score, best = score, (r, c, math.atan2(d[1], d[0]))
    r, c, th = best
    x, y = track.pixel_to_world(c, r)
    return (float(x), float(y), float(th))


def grid_poses(track, n, gap=1.6):
    """Starting grid: pole on the start pose, the others behind it, alternating sides."""
    sx, sy, th = track.start
    poses = []
    for k in range(n):
        side = 1 if k % 2 == 0 else -1
        lateral = 0.0 if n == 1 else side * min(0.35, 0.3 * (track.line_left if side > 0 else track.line_right))
        back = k * gap
        x = sx - back * math.cos(th) - lateral * math.sin(th)
        y = sy - back * math.sin(th) + lateral * math.cos(th)
        if not track.is_free(x, y, margin=0.25):
            raise ValueError(f"Grid slot {k + 1} at ({x:.2f}, {y:.2f}) is not on the track. "
                             "Move start_pose to a longer straight.")
        poses.append((x, y, th))
    return poses
