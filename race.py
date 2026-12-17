#!/usr/bin/env python3
"""Winter Cup race runner.

  python race.py maps                                   list the maps
  python race.py drivers                                list the drivers
  python race.py check my_team                          will my driver pass? (1 lap on 3 maps)
  python race.py timetrial my_team --map berlin --laps 3 --video
  python race.py timetrial --map secret/cup --laps 5    every entry, one at a time
  python race.py race a b c d --map practice_2 --video  up to 4 cars together, 2 legs
  python race.py h2h alice bob --map practice_2         the same with 2 cars
  python race.py cup --map secret/cup --video           the whole event: qualifying, heats, final

Results (CSV + Markdown) and videos go to results/<time>_<mode>_<map>/.
"""
import argparse
import datetime as dt
import os
import sys
import time

REPO = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, REPO)

from winter_cup.loader import list_drivers, load_driver  # noqa: E402
from winter_cup.results import rank, rows, write_lap_log, write_tables  # noqa: E402
from winter_cup.render import fmt_time  # noqa: E402
from winter_cup.runner import CarResult, RaceConfig, run_race  # noqa: E402
from winter_cup.track import MAPS_DIR, grid_poses, load_track  # noqa: E402

CHECK_MAPS = ["berlin", "practice_2", "example"]
POINTS = (10, 6, 3, 1)       # per leg, for 1st to 4th place; retired cars score 0
MAX_CARS = 4


def ordinal(n):
    return f"{n}{'th' if 10 <= n % 100 <= 20 else {1: 'st', 2: 'nd', 3: 'rd'}.get(n % 10, 'th')}"


def out_dir_for(args, mode, track):
    if args.out:
        return args.out
    stamp = dt.datetime.now().strftime("%Y%m%d-%H%M%S")
    return os.path.join(REPO, "results", f"{stamp}_{mode}_{track.name.replace('/', '_')}")


def config_from(args):
    return RaceConfig(laps=args.laps, step_budget=args.budget_ms / 1000.0, crash_penalty=args.crash_penalty,
                      max_crashes=args.max_crashes, lap_time_limit=args.lap_time_limit, seed=args.seed,
                      finish_window=args.finish_window, verbose=not args.quiet)


def entries(args):
    """The drivers named on the command line, or every entry (the kit's samples only if asked)."""
    if args.drivers:
        return args.drivers
    names = list_drivers(include_samples=args.with_samples)
    if not names:
        print("No team drivers yet, so the kit's sample drivers race instead.")
        names = list_drivers(include_samples=True)
    return names


# ---- the building blocks: a time trial and a multi-car match ----------------

def run_timetrial(track, names, cfg, out, video):
    """Every driver alone on the track. Returns the results, ranked."""
    if track.start_was_guessed:
        print(f"Note: {track.name} has no start_pose; using a guess at {track.start}.")
    results, traces = [], []
    for k, name in enumerate(names):
        print(f"\n=== Time trial: {name} on {track.name}, {cfg.laps} laps ===")
        try:
            drv = load_driver(name)
        except Exception as e:
            print(f"{name}: could not load: {type(e).__name__}: {e}")
            results.append(CarResult(name=name, display=name, status="DQ", reason=f"does not load: {e}"[:120]))
            continue
        t0 = time.time()
        res, tr = run_race(track, [drv], [track.start], cfg, record=video)
        r = res[0]
        results.append(r)
        tr[0]["color"] = k
        traces.extend(tr)
        print(f"{name}: {r.status} {r.reason}  laps {r.laps}  total {fmt_time(r.total_time)}"
              f"  best lap {fmt_time(r.best_lap)}  crashes {r.crashes}  late steps {r.late_steps}"
              f"  (slowest step {r.max_step_ms:.1f} ms, ran in {time.time() - t0:.0f} s)")
    title = f"Time trial, {track.name}, {cfg.laps} laps"
    csv_path, md_path, md = write_tables(rows(results), out, "results", title)
    write_lap_log(results, out)
    print("\n" + md)
    print(f"\nSaved {csv_path} and {md_path}")
    if video and traces:
        from winter_cup.render import render_video
        path = os.path.join(out, "timetrial.mp4")
        print("Rendering video (all runs replayed together as ghosts)...")
        render_video(track, traces, path, title="Time trial")
        print(f"Saved {path}")
    return rank(results)


def run_match(track, names, cfg, out, legs, video, title):
    """2 to 4 cars on track together over ``legs`` legs. ``names`` is the grid of
    leg 1 (pole first); the grid is reversed every other leg. Points per leg:
    POINTS by position, 0 for a retired car. Ties go to more laps completed, then
    the lower combined time (race time + penalties, summed over the legs), then
    the better leg positions added up.
    Returns the names in final order."""
    if len(set(names)) != len(names):
        sys.exit("A driver can only be in a race once.")
    if not 2 <= len(names) <= MAX_CARS:
        sys.exit(f"A race needs 2 to {MAX_CARS} cars.")
    try:
        poses = grid_poses(track, len(names))
    except ValueError as e:
        sys.exit(f"{track.name} has no room for a {len(names)}-car grid: {e}")
    color = {n: k for k, n in enumerate(names)}
    display = {n: n for n in names}
    points = {n: 0 for n in names}
    places = {n: [] for n in names}
    laps = {n: 0 for n in names}
    crashes = {n: 0 for n in names}
    combined = {n: 0.0 for n in names}
    pos_sum = {n: 0 for n in names}
    for leg in range(1, legs + 1):
        order = list(names) if leg % 2 == 1 else list(reversed(names))
        print(f"\n=== {title}, leg {leg} of {legs} on {track.name}, {cfg.laps} laps. "
              f"Grid: {', '.join(order)} ===")
        drivers = [load_driver(n) for n in order]
        for d in drivers:
            display[d.name] = d.display
        res, traces = run_race(track, drivers, poses, cfg, record=video)
        ranked = rank(res)
        table = rows(res)
        for row, r in zip(table, ranked):
            pos = ranked.index(r) + 1
            gained = POINTS[pos - 1] if r.status == "FINISHED" and pos <= len(POINTS) else 0
            row["Points"] = gained
            points[r.name] += gained
            places[r.name].append(ordinal(pos) if r.status == "FINISHED" else "DNF")
            laps[r.name] += r.laps
            crashes[r.name] += r.crashes
            combined[r.name] += r.total_time if r.status == "FINISHED" else float("inf")
            pos_sum[r.name] += pos
        columns = ["Pos", "Driver", "Car name", "Status", "Laps", "Race time", "Penalties", "Total",
                   "Points", "Best lap", "Crashes", "Late steps", "Note"]
        _, _, md = write_tables(table, out, f"leg{leg}", f"{title}, leg {leg}: {track.name}, {cfg.laps} laps",
                                columns=columns)
        write_lap_log(res, out, stem=f"leg{leg}_laps")
        print("\n" + md)
        if video:
            from winter_cup.render import render_video
            for tr in traces:
                tr["color"] = color[tr["name"]]
            path = os.path.join(out, f"leg{leg}.mp4")
            render_video(track, traces, path, title=f"{title}, leg {leg}")
            print(f"Saved {path}")
    standing = sorted(names, key=lambda n: (-points[n], -laps[n], combined[n], pos_sum[n]))
    summary = [{"Pos": i + 1, "Driver": n, "Car name": display[n], "Points": points[n],
                "Legs": ", ".join(places[n]), "Laps": laps[n],
                "Combined time": fmt_time(combined[n]) if combined[n] != float("inf") else "--",
                "Crashes": crashes[n]} for i, n in enumerate(standing)]
    _, md_path, md = write_tables(summary, out, "summary", f"{title}: {track.name}",
                                  columns=["Pos", "Driver", "Car name", "Points", "Legs", "Laps", "Combined time",
                                           "Crashes"])
    print("\n" + md + f"\n\nWinner: {standing[0]}\nSaved results in {out}")
    return standing, md


# ---- commands ----------------------------------------------------------------

def cmd_maps(args):
    for root, _, files in sorted(os.walk(MAPS_DIR)):
        for f in sorted(files):
            if f.endswith(".yaml"):
                name = os.path.relpath(os.path.join(root, f), MAPS_DIR)[:-5]
                try:
                    t = load_track(name)
                    note = "start pose guessed, add start_pose to the yaml" if t.start_was_guessed else ""
                    try:
                        grid_poses(t, MAX_CARS)
                    except ValueError:
                        note = (note + "; " if note else "") + f"no room for a {MAX_CARS}-car grid"
                    print(f"  {name:28s} lap limit {t.lap_time_limit:.0f} s  {note}")
                except Exception as e:  # show broken maps instead of crashing
                    print(f"  {name:28s} BROKEN: {e}")


def cmd_drivers(args):
    for name in list_drivers():
        try:
            d = load_driver(name)
            print(f"  {name:20s} {d.display}")
        except Exception as e:
            print(f"  {name:20s} FAILS TO LOAD: {type(e).__name__}: {e}")


def cmd_timetrial(args):
    track = load_track(args.map)
    return run_timetrial(track, entries(args), config_from(args), out_dir_for(args, "timetrial", track), args.video)


def cmd_race(args):
    track = load_track(args.map)
    run_match(track, args.drivers, config_from(args), out_dir_for(args, "race", track), args.legs, args.video,
              title="Race")


def cmd_h2h(args):
    track = load_track(args.map)
    run_match(track, [args.driver_a, args.driver_b], config_from(args), out_dir_for(args, "h2h", track),
              args.legs, args.video, title="Head-to-head")


def cmd_cup(args):
    """The whole event on one map: time trial, two heats, a final."""
    track = load_track(args.map)
    cfg = config_from(args)
    out = out_dir_for(args, "cup", track)
    hs, adv = args.heat_size, args.advance
    report = [f"# Winter Cup: {track.name}, {cfg.laps} laps", ""]

    quali = run_timetrial(track, entries(args), cfg, os.path.join(out, "qualifying"), args.video)
    q = [r.name for r in quali if r.status != "DQ"]
    report += ["## Qualifying (time trial)", ""]
    report += [f"{k}. {r.name}: {r.status} {fmt_time(r.total_time)} {r.reason}".rstrip() for k, r in
               enumerate(quali, 1)] + [""]

    if len(q) < 2:
        print("\nFewer than 2 drivers qualified: the time trial is the whole event.")
        finalists = None
    elif len(q) >= 2 * (adv + 1):
        # two heats of up to hs cars (6 qualifiers: 3 + 3, 7: 4 + 3, 8 or more: 4 + 4)
        heats = [[], []]
        for k, name in enumerate(q[:2 * hs]):             # snake seeding: A gets Q1 Q4 Q5 Q8 ...
            first = (k // 2) % 2 == 0
            heats[0 if (k % 2 == 0) == first else 1].append(name)
        advancing = []
        for label, heat in zip("AB", heats):
            standing, md = run_match(track, heat, cfg, os.path.join(out, f"heat_{label.lower()}"), args.legs,
                                     args.video, title=f"Heat {label}")
            advancing.append(standing[:adv])
            report += [md.replace("## ", "## "), ""]
        # final grid: heat winners first, then runners-up, each group in qualifying order
        finalists = []
        for place in range(adv):
            finalists += sorted((s[place] for s in advancing), key=q.index)
    else:
        print(f"\n{len(q)} qualifiers: not enough for two heats, straight to the final.")
        finalists = q[:hs]

    if finalists:
        standing, md = run_match(track, finalists, cfg, os.path.join(out, "final"), args.legs, args.video,
                                 title="Final")
        report += [md, "", "## Podium", ""]
        report += [f"{ordinal(k)}: {n}" for k, n in enumerate(standing[:3], 1)]
    else:
        report += ["## Podium", ""] + [f"{ordinal(k)}: {r.name}" for k, r in enumerate(quali[:3], 1)
                                        if r.status == "FINISHED"]
    os.makedirs(out, exist_ok=True)
    with open(os.path.join(out, "cup.md"), "w") as f:
        f.write("\n".join(report) + "\n")
    print("\n" + "\n".join(report[-5:]) + f"\n\nThe whole event is in {out} (cup.md)")


def cmd_check(args):
    ok = True
    names = list_drivers() if args.all else args.drivers
    if not names:
        sys.exit("Name a driver folder, or use --all.")
    for name in names:
        print(f"\n=== Checking {name} ===")
        try:
            load_driver(name)
        except Exception as e:
            print(f"FAIL: does not load: {type(e).__name__}: {e}")
            ok = False
            continue
        for m in CHECK_MAPS:
            track = load_track(m)
            cfg = RaceConfig(laps=1, verbose=False, step_budget=args.budget_ms / 1000.0)
            r = run_race(track, [load_driver(name)], [track.start], cfg, record=False)[0][0]
            passed = r.status == "FINISHED"
            ok &= passed
            if passed and r.late_steps:
                print(f"WARN {m}: {r.late_steps} of {r.steps} steps took over {args.budget_ms:.0f} ms and were dropped")
            print(f"{'PASS' if passed else 'FAIL'} {m}: {r.status} {r.reason} lap {fmt_time(r.total_time)}"
                  f", crashes {r.crashes}, late steps {r.late_steps}, slowest step {r.max_step_ms:.1f} ms")
    print("\nAll good, ready to submit." if ok else "\nNot ready yet: fix the FAIL lines above.")
    sys.exit(0 if ok else 1)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)

    def race_opts(p):
        p.add_argument("--map", default="berlin", help="map name (see `race.py maps`) or path to a .yaml")
        p.add_argument("--laps", type=int, default=5)
        p.add_argument("--video", action="store_true", help="also save MP4 replays")
        p.add_argument("--out", help="folder for results (default results/<time>_<mode>_<map>)")
        p.add_argument("--budget-ms", type=float, default=20.0, help="max compute time per step (ms)")
        p.add_argument("--crash-penalty", type=float, default=5.0, help="seconds added per crash")
        p.add_argument("--max-crashes", type=int, default=5, help="one more crash than this is a DNF")
        p.add_argument("--lap-time-limit", type=float, default=None, help="seconds allowed for any one lap")
        p.add_argument("--finish-window", type=float, default=60.0,
                       help="seconds after the winner finishes before the race ends for everyone")
        p.add_argument("--seed", type=int, default=12345, help="lidar noise seed (same for everyone)")
        p.add_argument("--quiet", action="store_true", help="don't print every lap and crash")

    def match_opts(p):
        p.add_argument("--legs", type=int, default=2, help="legs per match; the grid reverses each leg (default 2)")

    sub.add_parser("maps", help="list maps").set_defaults(fn=cmd_maps)
    sub.add_parser("drivers", help="list drivers").set_defaults(fn=cmd_drivers)

    p = sub.add_parser("timetrial", help="each driver alone on the track, N laps")
    p.add_argument("drivers", nargs="*", help="driver folders (default: every entry)")
    p.add_argument("--with-samples", action="store_true", help="include the kit's sample drivers")
    race_opts(p)
    p.set_defaults(fn=cmd_timetrial)

    p = sub.add_parser("race", help=f"2 to {MAX_CARS} drivers on track together; first named starts on pole")
    p.add_argument("drivers", nargs="+")
    race_opts(p)
    match_opts(p)
    p.set_defaults(fn=cmd_race)

    p = sub.add_parser("h2h", help="two drivers on track together (same as race with 2)")
    p.add_argument("driver_a")
    p.add_argument("driver_b")
    race_opts(p)
    match_opts(p)
    p.set_defaults(fn=cmd_h2h)

    p = sub.add_parser("cup", help="the whole event: time trial, two heats, final")
    p.add_argument("drivers", nargs="*", help="driver folders (default: every entry)")
    p.add_argument("--with-samples", action="store_true", help="include the kit's sample drivers")
    p.add_argument("--heat-size", type=int, default=4, help=f"cars per heat and in the final (max {MAX_CARS})")
    p.add_argument("--advance", type=int, default=2, help="cars from each heat that go to the final")
    race_opts(p)
    match_opts(p)
    p.set_defaults(fn=cmd_cup)

    p = sub.add_parser("check", help="quick test before you submit: 1 lap on 3 practice maps")
    p.add_argument("drivers", nargs="*")
    p.add_argument("--all", action="store_true", help="check every driver folder")
    p.add_argument("--budget-ms", type=float, default=20.0)
    p.set_defaults(fn=cmd_check)
    args = ap.parse_args()
    if getattr(args, "heat_size", 2) > MAX_CARS or getattr(args, "advance", 1) * 2 > getattr(args, "heat_size", 4):
        sys.exit(f"--heat-size can be at most {MAX_CARS}, and --advance at most half of it.")
    args.fn(args)


if __name__ == "__main__":
    main()
