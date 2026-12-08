#!/usr/bin/env python3
"""exceptions_report.py — digest of safety/sensor exceptions + fatal errors.

Groups exception messages by a normalized signature (numeric values stripped)
so repeated "STALE" or "runaway: ekf velocity : X score :Y" events collapse
into a single row with a count and sample values.

Usage:
    exceptions_report.py --dataset <path> [--json]
"""
from __future__ import annotations

import argparse
import csv
import json
import re
import sys
from pathlib import Path

from _common import (  # pyright: ignore[reportMissingImports]
    resolve_dataset,
    unix_to_iso,
    write_out,
)

# Replace numeric-looking tokens to collapse similar messages.
_NUM_TOKEN = re.compile(r"[-+]?\d+\.\d+|[-+]?\d+")


def _signature(msg: str) -> str:
    s = _NUM_TOKEN.sub("<N>", msg)
    return re.sub(r"\s+", " ", s).strip()[:200]


def _read_csv(path: Path) -> list[dict]:
    if not path.exists():
        return []
    with path.open("r", errors="replace") as f:
        return list(csv.DictReader(f))


def _nearest_pose(dataset: Path) -> dict[int, tuple[float, float]]:
    """Build frame_id -> (x,y) map from summary.csv for pose attribution."""
    summary = dataset / "summary.csv"
    out: dict[int, tuple[float, float]] = {}
    if not summary.exists():
        return out
    with summary.open("r", errors="replace") as f:
        for r in csv.DictReader(f):
            try:
                out[int(float(r["frame_id"]))] = (
                    round(float(r.get("x", 0) or 0), 3),
                    round(float(r.get("y", 0) or 0), 3),
                )
            except (KeyError, ValueError):
                continue
    return out


def _aggregate(rows: list[dict], key_fields: list[str], pose_map: dict[int, tuple[float, float]]) -> list[dict]:
    groups: dict[str, dict] = {}
    for r in rows:
        msg = r.get("msg", "") or ""
        sig = _signature(msg)
        key = sig + "|" + "|".join(str(r.get(k, "")) for k in key_fields if k != "msg")
        g = groups.setdefault(
            key,
            {
                "signature": sig,
                "count": 0,
                "first_frame_id": None,
                "first_time": None,
                "last_frame_id": None,
                "last_time": None,
                "samples": [],
                **{k: r.get(k) for k in key_fields if k != "msg"},
            },
        )
        g["count"] += 1
        try:
            t = float(r.get("time", 0))
            frame_id = int(float(r.get("frame_id", 0)))
        except ValueError:
            continue
        if g["first_time"] is None or t < g["first_time"]:
            g["first_time"] = t
            g["first_frame_id"] = frame_id
            g["first_iso"] = unix_to_iso(t) if t else None
            if frame_id in pose_map:
                g["first_pose"] = list(pose_map[frame_id])
        if g["last_time"] is None or t > g["last_time"]:
            g["last_time"] = t
            g["last_frame_id"] = frame_id
            g["last_iso"] = unix_to_iso(t) if t else None
        if len(g["samples"]) < 3:
            g["samples"].append(msg[:200])
    # Sort by count desc
    return sorted(groups.values(), key=lambda g: -g["count"])


def _load_error_taxonomy() -> dict:
    from _common import mule_root  # pyright: ignore[reportMissingImports]

    p = mule_root() / "ati" / "std_configs" / "fatal_errors" / "mule_fatal_errors.json"
    if not p.exists():
        return {}
    try:
        return json.loads(p.read_text())
    except (OSError, json.JSONDecodeError):
        return {}


def _errors_csv(dataset: Path) -> list[dict]:
    """errors.csv may be at dataset root OR debug/; schema is
    `timestamp,module,error_key` per handle_errors.py."""
    for p in (dataset / "errors.csv", dataset / "debug" / "errors.csv"):
        if p.exists() and p.stat().st_size > 0:
            rows = _read_csv(p)
            tax = _load_error_taxonomy()
            for r in rows:
                key = r.get("error_key") or r.get("key") or ""
                meta = tax.get(key, {})
                r["error_display"] = meta.get("err_disp_msg", "")
                r["recovery"] = meta.get("recovery_msg", "")
                r["relevant_logs"] = meta.get("relevant_logs", [])
            return rows
    return []


def run(dataset: Path) -> dict:
    pose_map = _nearest_pose(dataset)
    debug = dataset / "debug"
    safety = _aggregate(_read_csv(debug / "safety_exceptions.csv"), ["module"], pose_map)
    sensor = _aggregate(_read_csv(debug / "sensor_exceptions.csv"), ["sensor_id", "message_id"], pose_map)
    return {
        "dataset_path": str(dataset),
        "safety_exceptions": safety,
        "sensor_exceptions": sensor,
        "fatal_errors": _errors_csv(dataset),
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
