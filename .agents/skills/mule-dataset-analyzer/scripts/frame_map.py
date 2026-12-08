#!/usr/bin/env python3
"""frame_map.py — bidirectional timestamp ↔ frame_id lookup.

Uses summary.csv (has frame_id + time + pose + mode) as the authoritative
index. Falls back to frames.csv if summary is missing.

Usage:
    frame_map.py --dataset <path> --frame-id <N>
    frame_map.py --dataset <path> --at <unix_ts>
    frame_map.py --dataset <path> --at-human "2026-04-06 16:37:30"
    frame_map.py --dataset <path> --range 100-200   # list rows in a range
"""
from __future__ import annotations

import argparse
import bisect
import csv
import sys
from pathlib import Path

from _common import (  # pyright: ignore[reportMissingImports]
    die,
    log_ts_to_unix,
    resolve_dataset,
    unix_to_iso,
    write_out,
)


def _load_index(dataset: Path) -> list[dict]:
    """Load summary.csv as list of dicts sorted by frame_id, with numeric coercion."""
    summary = dataset / "summary.csv"
    frames = dataset / "frames.csv"
    rows: list[dict] = []
    if summary.exists():
        with summary.open("r", errors="replace") as f:
            for r in csv.DictReader(f):
                try:
                    rows.append(
                        {
                            "frame_id": int(float(r["frame_id"])),
                            "time": float(r["time"]),
                            "x": float(r.get("x", 0) or 0),
                            "y": float(r.get("y", 0) or 0),
                            "theta": float(r.get("theta", 0) or 0),
                            "mode": r.get("mode", ""),
                            "v": float(r.get("v", 0) or 0),
                            "w": float(r.get("w", 0) or 0),
                        }
                    )
                except (KeyError, ValueError):
                    continue
    elif frames.exists():
        with frames.open("r", errors="replace") as f:
            for r in csv.DictReader(f):
                try:
                    rows.append({"frame_id": int(float(r["frame_id"])), "time": float(r["time"])})
                except (KeyError, ValueError):
                    continue
    else:
        die(f"No summary.csv or frames.csv in {dataset}")
    rows.sort(key=lambda r: r["frame_id"])
    return rows


def _lidar_offset_for(frame_id: int, dataset: Path) -> dict | None:
    """Look up which lidar chunk file/offset this frame lives in."""
    idx = dataset / "debug" / "lidar-index.csv"
    if not idx.exists():
        return None
    with idx.open("r", errors="replace") as f:
        for r in csv.DictReader(f):
            try:
                if int(float(r["frame_id"])) == frame_id:
                    return {
                        "file_num": int(float(r.get("file_num", 0) or 0)),
                        "file_offset": int(float(r.get("file_offset", 0) or 0)),
                    }
            except (KeyError, ValueError):
                continue
    return None


def _enrich(row: dict, dataset: Path) -> dict:
    out = dict(row)
    out["iso_ts"] = unix_to_iso(row["time"]) if "time" in row else None
    lidar = _lidar_offset_for(row["frame_id"], dataset)
    if lidar:
        out["lidar"] = lidar
    return out


def lookup_by_frame(rows: list[dict], frame_id: int) -> dict | None:
    # Direct hit
    for r in rows:
        if r["frame_id"] == frame_id:
            return r
    # Binary search for closest
    ids = [r["frame_id"] for r in rows]
    i = bisect.bisect_left(ids, frame_id)
    if 0 <= i < len(rows):
        return rows[i]
    if i == len(rows) and rows:
        return rows[-1]
    return None


def lookup_by_time(rows: list[dict], unix_ts: float) -> dict | None:
    times = [r["time"] for r in rows]
    i = bisect.bisect_left(times, unix_ts)
    # Pick the closer of i-1 and i
    candidates = []
    if i < len(rows):
        candidates.append(rows[i])
    if i > 0:
        candidates.append(rows[i - 1])
    if not candidates:
        return None
    return min(candidates, key=lambda r: abs(r["time"] - unix_ts))


def main() -> None:
    ap = argparse.ArgumentParser(description=(__doc__ or "").splitlines()[0] if __doc__ else "")
    ap.add_argument("--dataset", required=True)
    g = ap.add_mutually_exclusive_group(required=True)
    g.add_argument("--frame-id", type=int)
    g.add_argument("--at", type=float, help="unix timestamp (seconds)")
    g.add_argument("--at-human", help="'YYYY-MM-DD HH:MM:SS' local time")
    g.add_argument("--range", help="frame range e.g. 100-200")
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--out", default=None)
    args = ap.parse_args()

    ds = resolve_dataset(args.dataset)
    rows = _load_index(ds)
    if not rows:
        die(f"Empty index in {ds}")

    if args.range:
        try:
            a, b = args.range.split("-")
            a_i, b_i = int(a), int(b)
        except ValueError:
            die(f"Bad --range: {args.range}")
            return
        hits = [r for r in rows if a_i <= r["frame_id"] <= b_i]
        write_out([_enrich(r, ds) for r in hits], args.out, args.json)
        return

    if args.frame_id is not None:
        r = lookup_by_frame(rows, args.frame_id)
    elif args.at is not None:
        r = lookup_by_time(rows, args.at)
    else:
        r = lookup_by_time(rows, log_ts_to_unix(args.at_human))

    if r is None:
        die("No match")
        return
    write_out(_enrich(r, ds), args.out, args.json)


if __name__ == "__main__":
    sys.exit(main() or 0)
