#!/usr/bin/env python3
"""summary_stats.py — aggregate stats from summary.csv + stoppages.csv.

Output:
    mode_transitions: list of {frame_id, time, from, to}
    time_in_mode:     {mode: seconds}
    total_distance_m: rough integrated path length
    max_speed_mps, avg_speed_mps
    stations_reached_count
    stoppages:        list of {frame_id, time, status, pose}

Usage:
    summary_stats.py --dataset <path> [--json]
"""
from __future__ import annotations

import argparse
import csv
import math
import sys
from pathlib import Path

from _common import (  # pyright: ignore[reportMissingImports]
    resolve_dataset,
    unix_to_iso,
    write_out,
)


def _iter_summary(dataset: Path):
    summary = dataset / "summary.csv"
    if not summary.exists():
        return
    with summary.open("r", errors="replace") as f:
        for r in csv.DictReader(f):
            try:
                yield {
                    "frame_id": int(float(r["frame_id"])),
                    "time": float(r["time"]),
                    "x": float(r.get("x", 0) or 0),
                    "y": float(r.get("y", 0) or 0),
                    "theta": float(r.get("theta", 0) or 0),
                    "mode": (r.get("mode") or "").strip(),
                    "v": float(r.get("v", 0) or 0),
                    "station_reached": str(r.get("station_reached", "")).lower() in ("true", "1"),
                }
            except (KeyError, ValueError):
                continue


def _stoppages(dataset: Path) -> list[dict]:
    p = dataset / "debug" / "stoppages.csv"
    if not p.exists():
        return []
    out = []
    with p.open("r", errors="replace") as f:
        reader = csv.reader(f)
        header = next(reader, None)
        if not header:
            return []
        # stoppages.csv has duplicate "time" header — dedup by index
        for row in reader:
            if not row or len(row) < 8:
                continue
            try:
                out.append(
                    {
                        "frame_id": int(float(row[0])),
                        "time": float(row[1]),
                        "iso_ts": unix_to_iso(float(row[1])),
                        "mule_xy": [round(float(row[3]), 3), round(float(row[4]), 3)],
                        "status": row[7],
                    }
                )
            except (ValueError, IndexError):
                continue
    return out


def run(dataset: Path) -> dict:
    rows = list(_iter_summary(dataset))
    if not rows:
        return {"error": "summary.csv empty or missing"}

    transitions = []
    time_in_mode: dict[str, float] = {}
    prev = rows[0]
    stations = 0
    prev_station_flag = False
    total_distance = 0.0
    speeds: list[float] = []

    for r in rows[1:]:
        dt = r["time"] - prev["time"]
        if r["mode"] != prev["mode"]:
            transitions.append(
                {
                    "frame_id": r["frame_id"],
                    "time": r["time"],
                    "iso_ts": unix_to_iso(r["time"]),
                    "from": prev["mode"],
                    "to": r["mode"],
                }
            )
        time_in_mode[prev["mode"]] = time_in_mode.get(prev["mode"], 0.0) + max(0.0, dt)
        total_distance += math.hypot(r["x"] - prev["x"], r["y"] - prev["y"])
        speeds.append(abs(r["v"]))
        if r["station_reached"] and not prev_station_flag:
            stations += 1
        prev_station_flag = r["station_reached"]
        prev = r

    time_in_mode = {k: round(v, 2) for k, v in time_in_mode.items()}
    return {
        "dataset_path": str(dataset),
        "summary_frames": len(rows),
        "start_iso": unix_to_iso(rows[0]["time"]),
        "end_iso": unix_to_iso(rows[-1]["time"]),
        "duration_s": round(rows[-1]["time"] - rows[0]["time"], 2),
        "mode_transitions": transitions,
        "time_in_mode_s": time_in_mode,
        "total_distance_m": round(total_distance, 2),
        "max_speed_mps": round(max(speeds) if speeds else 0.0, 3),
        "avg_speed_mps": round(sum(speeds) / len(speeds) if speeds else 0.0, 3),
        "stations_reached_count": stations,
        "stoppages": _stoppages(dataset),
    }


def main() -> None:
    ap = argparse.ArgumentParser(description=(__doc__ or "").splitlines()[0] if __doc__ else "")
    ap.add_argument("--dataset", required=True)
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--out", default=None)
    args = ap.parse_args()

    write_out(run(resolve_dataset(args.dataset)), args.out, args.json)


if __name__ == "__main__":
    sys.exit(main() or 0)
