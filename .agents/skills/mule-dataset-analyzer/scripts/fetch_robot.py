#!/usr/bin/env python3
"""fetch_robot.py — list or rsync datasets from a Mule robot.

Two modes:
  --list     SSH to the robot and print available datasets under
             /opt/ati/data/<DAY>/ with size+date. Use this FIRST.
  --dataset  Rsync a dataset to the local machine. Supports selective pull.

Selective-pull patterns (--selective):
  logs_only          *.log, info.txt, consolidated.toml, config.toml,
                     allconfig.txt, summary.csv, frames.csv, waypoints.json,
                     map_info.txt  (≈ few MB)
  logs_summary_csv   logs_only + every root-level CSV (no debug/)
  frame <a>-<b>      logs_only + lidar chunks that cover frame_ids in [a,b]
                     plus drivable.pbz, perception + camera CSVs.
  full               everything (equivalent to classic get_data.py)

Robot convention (hard-coded, matches push_utils + get_data.py):
  user = ati
  path = /opt/ati/data/<DAY>/<folder_name>

Usage:
    fetch_robot.py --ip 192.168.6.182 --list [--since 7]
    fetch_robot.py --ip 192.168.6.182 --dataset <name> \
                   [--dest /tmp/mule_datasets] [--selective logs_only] [--dry-run]
"""
from __future__ import annotations

import argparse
import re
import subprocess
import sys
from pathlib import Path

from _common import die, write_out  # pyright: ignore[reportMissingImports]
from regex_patterns import DATASET_FOLDER  # pyright: ignore[reportMissingImports]

ROBOT_USER = "ati"
ROBOT_BASE = "/opt/ati/data"


# ---------------------------------------------------------------------------
# --list
# ---------------------------------------------------------------------------
def _ssh_run(ip: str, cmd: str, timeout: int = 20) -> str:
    full = ["ssh", "-o", "ConnectTimeout=5", "-o", "BatchMode=yes", f"{ROBOT_USER}@{ip}", cmd]
    try:
        r = subprocess.run(full, capture_output=True, text=True, timeout=timeout, check=False)
    except subprocess.TimeoutExpired:
        die(f"SSH timed out against {ip}")
        return ""
    if r.returncode != 0:
        die(f"SSH failed ({r.returncode}): {r.stderr.strip() or r.stdout.strip()}")
    return r.stdout


def list_runs(ip: str, since_days: int | None) -> list[dict]:
    """List dataset folders + their size + mtime.

    Prefers `fd` on the robot if available; falls back to `find`. Uses `du -s`
    for sizes (one per folder).
    """
    # Discover candidate folders: two-level depth (day / run)
    find_cmd = (
        f"command -v fd >/dev/null 2>&1 "
        f"&& fd --type d --max-depth 2 --min-depth 2 . {ROBOT_BASE} "
        f"|| find {ROBOT_BASE} -mindepth 2 -maxdepth 2 -type d"
    )
    raw = _ssh_run(ip, find_cmd, timeout=30)
    folders = [ln.strip().rstrip("/") for ln in raw.splitlines() if ln.strip()]
    if not folders:
        return []

    # Filter to anything that looks like a dataset (folder name matches pattern)
    candidates = [f for f in folders if DATASET_FOLDER.match(Path(f).name)]
    if not candidates:
        # Some robots put runs flat under data/ without a DAY subdir; try depth 1
        raw2 = _ssh_run(ip, f"find {ROBOT_BASE} -mindepth 1 -maxdepth 1 -type d", timeout=30)
        candidates = [ln.strip().rstrip("/") for ln in raw2.splitlines()
                      if DATASET_FOLDER.match(Path(ln.strip()).name)]

    if not candidates:
        return []

    # Get size + mtime in one shot (per-folder is O(folders) which is fine)
    # Use `stat` for mtime and `du -s` for size. Keep the batch size reasonable.
    out: list[dict] = []
    chunk = 50
    for i in range(0, len(candidates), chunk):
        batch = candidates[i:i + chunk]
        args = " ".join(f"'{p}'" for p in batch)
        raw = _ssh_run(ip, f"du -sm {args} 2>/dev/null", timeout=60)
        size_by_path = {}
        for ln in raw.splitlines():
            parts = ln.strip().split("\t", 1)
            if len(parts) == 2:
                size_by_path[parts[1]] = int(parts[0])
        raw = _ssh_run(ip, f"stat -c '%Y\t%n' {args}", timeout=60)
        mtime_by_path = {}
        for ln in raw.splitlines():
            parts = ln.strip().split("\t", 1)
            if len(parts) == 2:
                mtime_by_path[parts[1]] = int(parts[0])
        for p in batch:
            m = DATASET_FOLDER.match(Path(p).name)
            d = m.groupdict() if m else {}
            out.append({
                "path": p,
                "folder": Path(p).name,
                "size_mb": size_by_path.get(p),
                "mtime": mtime_by_path.get(p),
                "hostname": d.get("hostname"),
                "customer": d.get("customer"),
                "location": d.get("location"),
                "mode": d.get("mode"),
                "tag": d.get("tag"),
            })

    import datetime as dt
    now = dt.datetime.now().timestamp()
    cutoff = (now - since_days * 86400) if since_days else None
    if cutoff:
        out = [r for r in out if r.get("mtime") and r["mtime"] >= cutoff]
    for r in out:
        r["iso_date"] = dt.datetime.fromtimestamp(r["mtime"]).strftime("%Y-%m-%d %H:%M") if r.get("mtime") else None
    out.sort(key=lambda r: -(r.get("mtime") or 0))
    return out


# ---------------------------------------------------------------------------
# --dataset transfer
# ---------------------------------------------------------------------------
SELECTIVE_LOGS = [
    "*.log",
    "info.txt",
    "consolidated.toml",
    "config.toml",
    "allconfig.txt",
    "summary.csv",
    "frames.csv",
    "waypoints.json",
    "map_info.txt",
    "grid_map_attributes.json",
]

SELECTIVE_LOGS_PLUS_ROOT_CSV = SELECTIVE_LOGS + ["*.csv"]

# frame <a>-<b> — include only the lidar chunk files covering these frames
# We compute which chunks once we have frames.csv locally; but for the initial
# rsync we fetch: logs + summary/frames + drivable.pbz + cam_*.csv + *_index.csv.
SELECTIVE_FRAME_RANGE_EXTRAS = [
    "debug/drivable.pbz",
    "debug/drivable_index.csv",
    "debug/lidar-index.csv",
    "debug/cam_*.csv",
    "debug/*_index.csv",
    "debug/camera_params.json",
]


def _rsync_cmd(ip: str, remote: str, dest: Path, includes: list[str] | None, dry_run: bool) -> list[str]:
    cmd = ["rsync", "-avzP"]
    if dry_run:
        cmd.append("--dry-run")
    if includes:
        # Mirror the tree, exclude everything not explicitly included.
        cmd.append("--prune-empty-dirs")
        cmd.append("--include=*/")
        for pat in includes:
            cmd.append(f"--include={pat}")
        cmd.append("--exclude=*")
    cmd.append(f"{ROBOT_USER}@{ip}:{remote}")
    cmd.append(str(dest))
    return cmd


def _resolve_remote_path(ip: str, folder: str) -> str:
    raw = _ssh_run(ip, f"find {ROBOT_BASE} -type d -name '{folder}' 2>/dev/null | head -n1", timeout=30)
    p = raw.strip()
    if not p:
        die(f"Dataset folder '{folder}' not found under {ROBOT_BASE} on {ip}")
    return p


def _lidar_chunks_for(dest_folder: Path, a: int, b: int) -> list[str]:
    """After a first-pass pull of indexes, figure out which lidar chunks cover [a,b]."""
    idx = dest_folder / "debug" / "lidar-index.csv"
    if not idx.exists():
        return []
    import csv
    chunks = set()
    with idx.open("r", errors="replace") as f:
        for r in csv.DictReader(f):
            try:
                fid = int(float(r["frame_id"]))
                fnum = int(float(r.get("file_num", 0) or 0))
            except (KeyError, ValueError):
                continue
            if a <= fid <= b:
                chunks.add(fnum)
    return [f"debug/lidar-{c}.smallz" for c in sorted(chunks)] + [f"debug/lidar-{c}.pb" for c in sorted(chunks)]


def transfer(ip: str, folder: str, dest: Path, selective: str, dry_run: bool) -> dict:
    remote = _resolve_remote_path(ip, folder)
    dest.mkdir(parents=True, exist_ok=True)

    if selective == "full":
        cmd = _rsync_cmd(ip, remote, dest, None, dry_run)
        return _run(cmd, dest, folder)

    if selective == "logs_only":
        includes = [f"/{p}" for p in SELECTIVE_LOGS]
        cmd = _rsync_cmd(ip, remote, dest, includes, dry_run)
        return _run(cmd, dest, folder)

    if selective == "logs_summary_csv":
        includes = [f"/{p}" for p in SELECTIVE_LOGS_PLUS_ROOT_CSV]
        cmd = _rsync_cmd(ip, remote, dest, includes, dry_run)
        return _run(cmd, dest, folder)

    # frame <a>-<b>
    m = re.match(r"frame\s*(\d+)\s*-\s*(\d+)$", selective)
    if not m:
        die(f"Unknown --selective: {selective}")
        return {}
    a, b = int(m.group(1)), int(m.group(2))

    # Two-pass: first pull indexes + logs; then use the local lidar-index.csv
    # to pull only the chunks that cover [a,b].
    includes1 = [f"/{p}" for p in SELECTIVE_LOGS] + [f"/{p}" for p in SELECTIVE_FRAME_RANGE_EXTRAS]
    cmd1 = _rsync_cmd(ip, remote, dest, includes1, dry_run)
    r1 = _run(cmd1, dest, folder)

    if dry_run:
        r1["second_pass"] = "skipped (dry-run)"
        return r1

    chunks = _lidar_chunks_for(dest / folder, a, b)
    if not chunks:
        r1["second_pass"] = "no lidar chunks cover the requested range"
        return r1
    includes2 = [f"/{p}" for p in chunks]
    cmd2 = _rsync_cmd(ip, remote, dest, includes2, dry_run)
    r2 = _run(cmd2, dest, folder)
    return {"first_pass": r1, "second_pass": r2}


def _run(cmd: list[str], dest: Path, folder: str) -> dict:
    proc = subprocess.run(cmd, check=False)
    return {
        "cmd": " ".join(cmd),
        "returncode": proc.returncode,
        "local_path": str(dest / folder),
    }


# ---------------------------------------------------------------------------
# entry point
# ---------------------------------------------------------------------------
def main() -> None:
    ap = argparse.ArgumentParser(description=(__doc__ or "").splitlines()[0] if __doc__ else "")
    ap.add_argument("--ip", required=True)
    mode = ap.add_mutually_exclusive_group(required=True)
    mode.add_argument("--list", action="store_true")
    mode.add_argument("--dataset")
    ap.add_argument("--since", type=int, default=None, help="--list: cutoff in days")
    ap.add_argument("--dest", default="/tmp/mule_datasets", help="--dataset: local destination dir")
    ap.add_argument("--selective", default="logs_only",
                    help="logs_only | logs_summary_csv | 'frame A-B' | full")
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--json", action="store_true")
    args = ap.parse_args()

    if args.list:
        runs = list_runs(args.ip, args.since)
        write_out({"ip": args.ip, "count": len(runs), "runs": runs}, None, args.json)
        return

    result = transfer(args.ip, args.dataset, Path(args.dest).expanduser().resolve(),
                      args.selective, args.dry_run)
    write_out(result, None, args.json)


if __name__ == "__main__":
    sys.exit(main() or 0)
