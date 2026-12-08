#!/usr/bin/env python3
"""inventory.py — one-shot dataset overview.

Reads info.txt + summary.csv head/tail + frames.csv + directory listing to
produce a JSON/text summary of vehicle, mode, commit_id, duration, file list,
and which sensors were recorded.

Usage:
    inventory.py --dataset <path> [--json]
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

from _common import (  # pyright: ignore[reportMissingImports]
    parse_info_txt,
    resolve_dataset,
    unix_to_iso,
    write_out,
)
from regex_patterns import DATASET_FOLDER  # pyright: ignore[reportMissingImports]


def _dir_size_mb(p: Path) -> float:
    total = 0
    for f in p.rglob("*"):
        if f.is_file():
            try:
                total += f.stat().st_size
            except OSError:
                pass
    return round(total / (1024 * 1024), 2)


def _read_summary_bounds(path: Path) -> dict:
    """Read first/last rows + aggregate stats from summary.csv using stdlib csv."""
    import csv

    out: dict = {}
    if not path.exists():
        return out
    try:
        with path.open("r", errors="replace") as f:
            reader = csv.DictReader(f)
            header = reader.fieldnames or []
            out["summary_columns"] = header
            first_row = None
            last_row = None
            modes: set[str] = set()
            max_speed = 0.0
            stations = 0
            prev_station = False
            total = 0
            for row in reader:
                if first_row is None:
                    first_row = row
                last_row = row
                total += 1
                if "mode" in row and row["mode"]:
                    modes.add(row["mode"])
                if "v" in row and row["v"]:
                    try:
                        v = abs(float(row["v"]))
                        if v > max_speed:
                            max_speed = v
                    except ValueError:
                        pass
                if "station_reached" in row:
                    cur = str(row["station_reached"]).lower() in ("true", "1")
                    if cur and not prev_station:
                        stations += 1
                    prev_station = cur

            if first_row and last_row:
                try:
                    t0 = float(first_row.get("time", 0) or 0)
                    t1 = float(last_row.get("time", 0) or 0)
                except ValueError:
                    t0 = t1 = 0.0
                out["summary_frames"] = total
                out["start_time_unix"] = t0
                out["end_time_unix"] = t1
                out["start_iso"] = unix_to_iso(t0) if t0 else None
                out["end_iso"] = unix_to_iso(t1) if t1 else None
                out["duration_s"] = round(t1 - t0, 2) if t0 and t1 else None
                out["start_pose"] = [
                    round(float(first_row.get("x", 0) or 0), 3),
                    round(float(first_row.get("y", 0) or 0), 3),
                    round(float(first_row.get("theta", 0) or 0), 3),
                ]
                out["end_pose"] = [
                    round(float(last_row.get("x", 0) or 0), 3),
                    round(float(last_row.get("y", 0) or 0), 3),
                    round(float(last_row.get("theta", 0) or 0), 3),
                ]
                out["modes_observed"] = sorted(modes)
                out["max_speed_mps"] = round(max_speed, 3)
                out["stations_reached_count"] = stations
    except Exception as e:  # noqa: BLE001
        out["summary_error"] = repr(e)
    return out


def _count_frames_csv(path: Path) -> int:
    if not path.exists():
        return 0
    # Fast line count minus header
    with path.open("rb") as f:
        n = sum(1 for _ in f)
    return max(0, n - 1)


def _detect_sensors(dataset: Path) -> dict:
    debug = dataset / "debug"
    out = {"has_lidar": False, "lidar_type": None, "has_drivable": False, "cam_ids": [], "has_depth_video": []}
    if not debug.exists():
        return out
    # Lidar
    lidar_files = list(debug.glob("lidar-*.smallz"))
    if lidar_files:
        out["has_lidar"] = True
        out["lidar_type"] = "ouster_small"
    else:
        livox = list(debug.glob("livox-*.pb"))
        if livox:
            out["has_lidar"] = True
            out["lidar_type"] = "livox"
    # Drivable
    out["has_drivable"] = (debug / "drivable.pbz").exists() or (debug / "drivable.pb").exists()
    # Cameras
    cam_ids = set()
    for mp4 in debug.glob("cam_*-*-*.mp4"):
        # pattern: cam_{id}0-0-NN.mp4  — id can contain _ but no dashes
        stem = mp4.stem  # cam_front0-0-00
        name = stem.replace("cam_", "", 1)
        cam_id = name.split("0-0-")[0]
        # strip trailing zero
        cam_id = cam_id.rstrip("0").rstrip("_") or cam_id
        # simpler: use the csv index
    for csv in debug.glob("cam_*.csv"):
        stem = csv.stem  # cam_front
        if stem.endswith("_temp"):
            continue
        cam_id = stem.replace("cam_", "", 1)
        cam_ids.add(cam_id)
    out["cam_ids"] = sorted(cam_ids)
    for mp4 in debug.glob("depth_trunc_*-*.mp4"):
        cam_id = mp4.stem.split("depth_trunc_", 1)[1].rsplit("-", 1)[0]
        if cam_id not in out["has_depth_video"]:
            out["has_depth_video"].append(cam_id)
    return out


def _parse_folder_name(name: str) -> dict:
    m = DATASET_FOLDER.match(name)
    if not m:
        return {"folder_parse": "no_match"}
    return {k: v for k, v in m.groupdict().items() if v is not None}


def run(dataset: Path) -> dict:
    info = parse_info_txt(dataset / "info.txt")
    folder_parts = _parse_folder_name(dataset.name)
    summary = _read_summary_bounds(dataset / "summary.csv")
    sensors = _detect_sensors(dataset)
    frames_csv_rows = _count_frames_csv(dataset / "frames.csv")

    # File list: root + one-level debug
    root_files = sorted(f.name for f in dataset.iterdir() if f.is_file())
    debug_files = sorted(f.name for f in (dataset / "debug").iterdir() if f.is_file()) if (dataset / "debug").is_dir() else []

    return {
        "dataset_path": str(dataset),
        "folder": folder_parts,
        "info": {
            # Keep the most useful keys at the top level; dump the rest
            "vehicle_type_run": info.get("vehicle_type (run time)"),
            "vehicle_type_push": info.get("vehicle_type (push time)"),
            "board_type": info.get("board_type"),
            "hostname": info.get("hostname"),
            "ip": info.get("ip"),
            "software_tag": info.get("software_tag"),
            "commit_id": info.get("commit_id"),
            "commit_date": info.get("commit_date"),
            "installed_date": info.get("installed_date"),
            "run_id": info.get("run_id"),
            "mode": info.get("mode"),
            "start_time": info.get("start_time"),
            "end_time": info.get("end_time"),
            "total_time_mins": info.get("total_time_mins"),
            "distance_m": info.get("distance_m"),
            "transition_reason": info.get("transition_reason"),
            "_all": info,
        },
        "summary": summary,
        "sensors": sensors,
        "frames_csv_rows": frames_csv_rows,
        "total_size_mb": _dir_size_mb(dataset),
        "file_list": {
            "root": root_files,
            "debug": debug_files,
        },
    }


def main() -> None:
    ap = argparse.ArgumentParser(description=(__doc__ or "").splitlines()[0] if __doc__ else "")
    ap.add_argument("--dataset", required=True)
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--out", default=None)
    args = ap.parse_args()

    ds = resolve_dataset(args.dataset)
    data = run(ds)
    write_out(data, args.out, args.json)


if __name__ == "__main__":
    sys.exit(main() or 0)
