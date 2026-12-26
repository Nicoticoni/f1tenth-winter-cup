"""Draw maps and race replays (PNG previews and MP4 videos for the stream).

Rendering happens after a race, from the recorded positions, so a video never
slows a race down or changes its result.
"""
import math

import numpy as np
from PIL import Image, ImageDraw, ImageFont

COLORS = [(230, 57, 70), (29, 120, 220), (42, 157, 80), (240, 160, 0), (150, 80, 200),
          (0, 170, 180), (230, 110, 170), (120, 120, 120), (160, 100, 40), (90, 60, 230)]
BG = (24, 26, 32)
PANEL_W = 360


def _font(size):
    try:
        return ImageFont.load_default(size=size)
    except TypeError:  # very old Pillow
        return ImageFont.load_default()


class MapView:
    """Turns a track into a picture and world coordinates into picture pixels."""

    def __init__(self, track, max_w, max_h, pad_m=3.0):
        self.track = track
        free = track.free
        # Crop to the area the cars can use (tight around the walls of the track).
        rows, cols = np.nonzero(~free)
        walls_near = np.zeros_like(free)
        if len(rows):
            # keep walls that touch free space, so huge empty borders are dropped
            f = free
            edge = (~f) & (np.roll(f, 1, 0) | np.roll(f, -1, 0) | np.roll(f, 1, 1) | np.roll(f, -1, 1))
            rows, cols = np.nonzero(edge)
            walls_near = edge
        pad = int(pad_m / track.resolution)
        r0, r1 = max(rows.min() - pad, 0), min(rows.max() + pad, free.shape[0] - 1)
        c0, c1 = max(cols.min() - pad, 0), min(cols.max() + pad, free.shape[1] - 1)
        self.r0, self.c0 = r0, c0
        crop_h, crop_w = r1 - r0 + 1, c1 - c0 + 1
        self.scale = min(max_w / crop_w, max_h / crop_h)
        w, h = max(int(crop_w * self.scale), 1), max(int(crop_h * self.scale), 1)
        img = np.full((crop_h, crop_w, 3), (52, 56, 66), np.uint8)     # walls / outside
        img[free[r0:r1 + 1, c0:c1 + 1]] = (236, 238, 242)             # track surface
        img[walls_near[r0:r1 + 1, c0:c1 + 1]] = (20, 20, 24)          # wall lines
        self.image = Image.fromarray(img).resize((w, h), Image.LANCZOS)
        self.px_per_m = self.scale / track.resolution

    def to_px(self, x, y):
        col, row = self.track.world_to_pixel(x, y)
        return (float(col) - self.c0 + 0.5) * self.scale, (float(row) - self.r0 + 0.5) * self.scale

    def car_polygon(self, x, y, th, length=0.58, width=0.31, min_px=9):
        k = max(1.0, min_px / (length * self.px_per_m))     # tiny maps: draw cars bigger
        L, W = length * k / 2, width * k / 2
        pts = []
        for dx, dy in ((L, W), (L, -W), (-L, -W), (-L, W)):
            wx = x + dx * math.cos(th) - dy * math.sin(th)
            wy = y + dx * math.sin(th) + dy * math.cos(th)
            pts.append(self.to_px(wx, wy))
        nose = self.to_px(x + L * math.cos(th), y + L * math.sin(th))
        return pts, nose

    def draw_start_line(self, draw):
        sx, sy, th = self.track.start
        nx, ny = -math.sin(th), math.cos(th)
        a = self.to_px(sx + nx * self.track.line_left, sy + ny * self.track.line_left)
        b = self.to_px(sx - nx * self.track.line_right, sy - ny * self.track.line_right)
        n = 8
        for i in range(n):  # chequered line
            p = (a[0] + (b[0] - a[0]) * i / n, a[1] + (b[1] - a[1]) * i / n)
            q = (a[0] + (b[0] - a[0]) * (i + 1) / n, a[1] + (b[1] - a[1]) * (i + 1) / n)
            draw.line([p, q], fill=(0, 0, 0) if i % 2 else (255, 255, 255), width=4)


def preview(track, path, size=(1000, 800)):
    """PNG of a map with the start pose (arrow) and the start/finish line."""
    view = MapView(track, *size)
    img = view.image.copy()
    d = ImageDraw.Draw(img)
    view.draw_start_line(d)
    sx, sy, th = track.start
    a = view.to_px(sx, sy)
    b = view.to_px(sx + 3 * math.cos(th), sy + 3 * math.sin(th))
    d.line([a, b], fill=(230, 57, 70), width=4)
    d.ellipse([a[0] - 6, a[1] - 6, a[0] + 6, a[1] + 6], fill=(230, 57, 70))
    label = f"{track.name}  start ({sx:.2f}, {sy:.2f}, {th:.3f})" + ("  [guessed]" if track.start_was_guessed else "")
    d.text((10, 10), label, fill=(230, 57, 70), font=_font(18))
    img.save(path)
    return path


def fmt_time(t):
    if t is None:
        return "--"
    m, s = divmod(t, 60)
    return f"{int(m)}:{s:06.3f}" if m else f"{s:.3f}"


def _standing_key(entry):
    """Live order: cars that completed the race by total time (with penalties), then
    everyone else by how far around they are on track, then the retired cars."""
    tr, sample = entry[0], entry[4]
    laps, status, way = sample[4], sample[5], sample[7]
    if status == "FINISHED" and laps >= tr["laps"]:
        return (0, 0.0, tr["total"] or 0.0)
    if status == "FINISHED":                 # took the flag a lap or more down
        return (1, -float(laps), tr["total"] or 0.0)
    if status == "RUNNING":
        return (1, -way, 0.0)
    return (2, -float(laps), -way)


def render_video(track, traces, path, title="", fps=25, size=(1280, 720), tail_s=1.5, speedup=1.0):
    """Write an MP4 replay of one race (or several time-trial runs shown as ghosts).

    ``traces``: list of dicts with name, color index, and samples
    [(t, x, y, theta, laps, status, crashes, way, penalty)] recorded every 1/25 s of race time;
    ``way`` is how far the car is around the track, in laps since the start line.
    """
    import imageio.v2 as imageio  # imported here so races work without video libraries

    W, H = size
    view = MapView(track, W - PANEL_W - 20, H - 20)
    base = Image.new("RGB", (W, H), BG)
    ox, oy = (W - PANEL_W - view.image.width) // 2, (H - view.image.height) // 2
    base.paste(view.image, (ox, oy))
    bd = ImageDraw.Draw(base)
    # draw the start line on the base (offset by the paste position)
    line_layer = view.image.copy()
    view.draw_start_line(ImageDraw.Draw(line_layer))
    base.paste(line_layer, (ox, oy))

    f_title, f_row, f_small = _font(26), _font(20), _font(15)
    traces = [tr for tr in traces if tr["samples"]]
    if not traces:
        raise ValueError("Nothing to render: no car left the grid.")
    t_end = max(tr["samples"][-1][0] for tr in traces)
    sample_dt = traces[0]["samples"][1][0] - traces[0]["samples"][0][0] if len(traces[0]["samples"]) > 1 else 0.04
    frames = int(t_end / (speedup / fps)) + fps * 3  # hold the last frame 3 s
    writer = imageio.get_writer(path, fps=fps, codec="libx264", quality=7, macro_block_size=8,
                                ffmpeg_log_level="error")
    try:
        for f in range(frames):
            t = min(f * speedup / fps, t_end)
            img = base.copy()
            d = ImageDraw.Draw(img)
            standings = []
            for tr in traces:
                s = tr["samples"]
                k = min(int(round(t / sample_dt)), len(s) - 1)
                _, x, y, th, laps, status, crashes, _, penalty = s[k]
                color = COLORS[tr["color"] % len(COLORS)]
                standings.append((tr, laps, status, crashes, s[k], color))
                if status != "RUNNING":       # finished or retired cars have left the track
                    continue
                k0 = max(0, k - int(tail_s / sample_dt))
                pts = [view.to_px(p[1], p[2]) for p in s[k0:k + 1] if p[5] == "RUNNING"]
                pts = [(px + ox, py + oy) for px, py in pts]
                if len(pts) > 1:
                    d.line(pts, fill=color, width=3)
                poly, nose = view.car_polygon(x, y, th)
                poly = [(px + ox, py + oy) for px, py in poly]
                d.polygon(poly, fill=color, outline=(0, 0, 0))
                lx, ly = view.to_px(x, y)
                d.text((lx + ox + 9, ly + oy - 18), tr["name"], fill=color, font=f_small,
                       stroke_width=2, stroke_fill=(255, 255, 255))

            # side panel
            px0 = W - PANEL_W
            d.rectangle([px0, 0, W, H], fill=(14, 15, 19))
            d.text((px0 + 16, 16), title, fill=(255, 255, 255), font=f_title)
            d.text((px0 + 16, 52), f"Race clock  {int(t // 60)}:{t % 60:04.1f}", fill=(200, 200, 200), font=f_row)
            order = sorted(standings, key=_standing_key)
            y0 = 96
            for i, (tr, laps, status, crashes, sample, color) in enumerate(order):
                d.rectangle([px0 + 16, y0 + 4, px0 + 30, y0 + 18], fill=color)
                name = f"{i + 1}. {tr['name']}"
                d.text((px0 + 40, y0), name, fill=(255, 255, 255), font=f_row)
                penalty = sample[8]
                if penalty:
                    d.text((px0 + 50 + d.textlength(name, font=f_row), y0), f"+{penalty:.0f} s",
                           fill=(255, 176, 32), font=f_row)
                tag = status if status != "RUNNING" else f"lap {min(laps + 1, tr['laps'])}/{tr['laps']}"
                if status == "FINISHED" and tr.get("total") is not None:
                    down = tr["laps"] - tr.get("final_laps", tr["laps"])
                    tag = f"{fmt_time(tr['total'])}" + (f"  +{down} lap" + ("s" if down > 1 else "") if down > 0 else "")
                extra = f"  crashes {crashes}" if crashes else ""
                d.text((px0 + 40, y0 + 24), tag + extra, fill=(170, 170, 170), font=f_small)
                y0 += 54
                if y0 > H - 60:
                    break
            d.text((px0 + 16, H - 30), track.name, fill=(120, 120, 120), font=f_small)
            writer.append_data(np.asarray(img))
    finally:
        writer.close()
    return path
