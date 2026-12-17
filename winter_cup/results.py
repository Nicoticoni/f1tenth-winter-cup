"""Ranking and writing results tables (CSV for spreadsheets, Markdown for the stream)."""
import csv
import os

from .render import fmt_time

COLUMNS = ["Pos", "Driver", "Car name", "Status", "Laps", "Race time", "Penalties", "Total", "Best lap",
           "Crashes", "Late steps", "Note"]


def rank(results):
    """Classified cars by laps completed, then total time (race time + penalties);
    then the cars that retired, by laps and distance."""
    finished = sorted([r for r in results if r.status == "FINISHED"], key=lambda r: (-r.laps, r.total_time))
    others = sorted([r for r in results if r.status != "FINISHED"], key=lambda r: (-r.laps, -r.distance))
    return finished + others


def rows(results):
    out = []
    for pos, r in enumerate(rank(results), 1):
        out.append({
            "Pos": pos if r.status == "FINISHED" else "-",
            "Driver": r.name, "Car name": r.display, "Status": r.status, "Laps": r.laps,
            "Race time": fmt_time(r.finish_time), "Penalties": f"{r.penalty:.0f}" if r.penalty else "0",
            "Total": fmt_time(r.total_time), "Best lap": fmt_time(r.best_lap),
            "Crashes": r.crashes, "Late steps": r.late_steps, "Note": r.reason,
        })
    return out


def write_tables(table_rows, out_dir, stem, title, columns=COLUMNS):
    os.makedirs(out_dir, exist_ok=True)
    csv_path = os.path.join(out_dir, stem + ".csv")
    with open(csv_path, "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=columns)
        w.writeheader()
        w.writerows(table_rows)
    md = [f"## {title}", "", "| " + " | ".join(columns) + " |", "|" + "---|" * len(columns)]
    for row in table_rows:
        md.append("| " + " | ".join(str(row[c]) for c in columns) + " |")
    md_path = os.path.join(out_dir, stem + ".md")
    with open(md_path, "w") as f:
        f.write("\n".join(md) + "\n")
    return csv_path, md_path, "\n".join(md)


def write_lap_log(results, out_dir, stem="laps"):
    path = os.path.join(out_dir, stem + ".csv")
    with open(path, "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["Driver", "Lap", "Lap time (s)"])
        for r in results:
            for i, lt in enumerate(r.lap_times, 1):
                w.writerow([r.name, i, f"{lt:.3f}"])
    return path
