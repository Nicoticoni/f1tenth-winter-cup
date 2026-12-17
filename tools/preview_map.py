"""Draw a map with its start pose and start/finish line, so you can check them.

    python tools/preview_map.py berlin
    python tools/preview_map.py secret/cup --out cup.png

If the map's yaml has no ``start_pose``, a guess is shown and printed; copy
the printed line into the yaml (and flip theta by 3.1416 to race the other way).
"""
import argparse
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from winter_cup.render import preview  # noqa: E402
from winter_cup.track import load_track  # noqa: E402


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("map")
    ap.add_argument("--out", help="PNG to write (default: results/preview_<map>.png)")
    a = ap.parse_args()
    track = load_track(a.map)
    out = a.out or os.path.join("results", "preview_" + track.name.replace("/", "_") + ".png")
    os.makedirs(os.path.dirname(out) or ".", exist_ok=True)
    preview(track, out)
    x, y, th = track.start
    if track.start_was_guessed:
        print("No start_pose in the yaml, so this one is a guess. To keep it, add this line to")
        print(f"{track.yaml_path}:")
    print(f"start_pose: [{x:.3f}, {y:.3f}, {th:.4f}]")
    print(f"start/finish line: {track.line_left:.1f} m left, {track.line_right:.1f} m right of the start")
    print(f"preview written to {out}")


if __name__ == "__main__":
    main()
