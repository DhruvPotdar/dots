#!/usr/bin/env python3
"""read_lidar.py — render or export a single lidar frame.

Wraps ati.tools.reader.lidar_pb. Works for Ouster (.smallz) and Livox (.pb).
Output can be PNG (top-down scatter), NPY (raw points), or PCD (ASCII cloud).

Never dumps raw points to stdout. Returns `{num_points, range_min_max, out_path}`.

Usage:
    read_lidar.py --dataset <path> --frame-id <N> --out /tmp/frame.png
    read_lidar.py --dataset <path> --frame-id <N> --out /tmp/frame.npy
    read_lidar.py --dataset <path> --frame-id <N> --out /tmp/frame.pcd

NOTE: Requires Mule venv (ati.* + protobuf + zstandard + numpy). This script
re-execs itself via MULE_ROOT/.venv/bin/python.
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

from _common import (  # pyright: ignore[reportMissingImports]
    die,
    ensure_ati_import,
    reexec_in_mule_venv,
    resolve_dataset,
    write_out,
)


def _load_reader(dataset: Path):
    ensure_ati_import()
    try:
        from ati.tools.reader.lidar_pb import LidarSmallPb, LivoxLidarPb  # type: ignore
    except Exception as e:  # noqa: BLE001
        die(f"ati.tools.reader.lidar_pb import failed: {e!r}. Use Mule venv.")
        return None

    debug = dataset / "debug"
    if (debug / "lidar-0.smallz").exists():
        return LidarSmallPb(str(dataset))
    livox = sorted(debug.glob("livox-*.pb"))
    if livox:
        return LivoxLidarPb(str(dataset))
    die(f"No lidar files found in {debug}")
    return None


def _save_png(frame, out: Path, frame_id: int) -> None:
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    import numpy as np

    if frame is None or len(frame) == 0:
        die("Empty frame; nothing to plot")
        return
    x, y, z = frame[:, 0], frame[:, 1], frame[:, 2]
    # Drop zero-range points
    mask = np.abs(x) + np.abs(y) > 0.05
    x, y, z = x[mask], y[mask], z[mask]

    fig, ax = plt.subplots(figsize=(8, 8))
    sc = ax.scatter(x, y, c=z, s=1, cmap="viridis")
    ax.set_aspect("equal")
    ax.set_xlabel("x (m) — vehicle forward")
    ax.set_ylabel("y (m) — vehicle left")
    ax.set_title(f"Lidar frame_id={frame_id}  ({len(x)} pts)")
    ax.grid(True, alpha=0.3)
    fig.colorbar(sc, ax=ax, label="z (m)")
    fig.savefig(out, dpi=100, bbox_inches="tight")
    plt.close(fig)


def _save_pcd(frame, out: Path) -> None:
    import numpy as np

    xyz = frame[:, :3]
    intensity = frame[:, 3] if frame.shape[1] > 3 else np.zeros(len(xyz))
    header = (
        "VERSION 0.7\nFIELDS x y z intensity\nSIZE 4 4 4 4\nTYPE F F F F\nCOUNT 1 1 1 1\n"
        f"WIDTH {len(xyz)}\nHEIGHT 1\nVIEWPOINT 0 0 0 1 0 0 0\n"
        f"POINTS {len(xyz)}\nDATA ascii\n"
    )
    lines = [header]
    for i in range(len(xyz)):
        lines.append(f"{xyz[i, 0]} {xyz[i, 1]} {xyz[i, 2]} {intensity[i]}\n")
    out.write_text("".join(lines))


def run(dataset: Path, frame_id: int, out: Path) -> dict:
    reader = _load_reader(dataset)
    if reader is None:
        return {}

    res = reader.get_frame(frame_id)
    # LidarSmallPb returns (ts, frame); LivoxLidarPb returns (ts, points)
    if isinstance(res, tuple) and len(res) >= 2:
        ts, frame = res[0], res[1]
    else:
        die("Unexpected reader response")
        return {}
    if frame is None or (hasattr(frame, "__len__") and len(frame) == 0):
        die(f"Empty frame for frame_id={frame_id}")
        return {}

    out.parent.mkdir(parents=True, exist_ok=True)
    suffix = out.suffix.lower()
    import numpy as np

    frame_arr = np.asarray(frame)
    if suffix == ".png":
        _save_png(frame_arr, out, frame_id)
    elif suffix == ".npy":
        np.save(out, frame_arr)
    elif suffix == ".pcd":
        _save_pcd(frame_arr, out)
    else:
        die(f"Unknown --out suffix: {suffix} (use .png, .npy, or .pcd)")

    return {
        "frame_id": frame_id,
        "ts": float(ts) if ts is not None else None,
        "num_points": int(len(frame_arr)),
        "range_m": {
            "min": float(np.linalg.norm(frame_arr[:, :3], axis=1).min()) if len(frame_arr) else 0.0,
            "max": float(np.linalg.norm(frame_arr[:, :3], axis=1).max()) if len(frame_arr) else 0.0,
        },
        "out_path": str(out),
    }


def main() -> None:
    reexec_in_mule_venv()

    ap = argparse.ArgumentParser(description=(__doc__ or "").splitlines()[0] if __doc__ else "")
    ap.add_argument("--dataset", required=True)
    ap.add_argument("--frame-id", type=int, required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--json", action="store_true")
    args = ap.parse_args()

    result = run(resolve_dataset(args.dataset), args.frame_id, Path(args.out).expanduser().resolve())
    write_out(result, None, args.json)


if __name__ == "__main__":
    sys.exit(main() or 0)
