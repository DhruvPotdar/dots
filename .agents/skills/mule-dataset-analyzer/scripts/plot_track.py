#!/usr/bin/env python3
"""plot_track.py — x/y trajectory plot from summary.csv.

Colors each point by mode or speed. Overlays:
  - stoppage locations (red stars)
  - fatal-error locations (black X)
  - highlighted frames (orange circles)

Usage:
    plot_track.py --dataset <path> --out /tmp/track.png
    plot_track.py --dataset <path> --color-by speed --out /tmp/track.png
    plot_track.py --dataset <path> --highlight-frames 100,250,842 --out /tmp/track.png
"""
from __future__ import annotations

import argparse
import csv
import sys
from pathlib import Path

from _common import (  # pyright: ignore[reportMissingImports]
    die,
    reexec_in_mule_venv,
    resolve_dataset,
    write_out,
)


def _load_summary(dataset: Path) -> list[dict]:
    p = dataset / "summary.csv"
    if not p.exists():
        die(f"summary.csv missing in {dataset}")
        return []
    out = []
    with p.open("r", errors="replace") as f:
        for r in csv.DictReader(f):
            try:
                out.append({
                    "frame_id": int(float(r["frame_id"])),
                    "time": float(r["time"]),
                    "x": float(r.get("x", 0) or 0),
                    "y": float(r.get("y", 0) or 0),
                    "theta": float(r.get("theta", 0) or 0),
                    "mode": (r.get("mode") or "").strip(),
                    "v": float(r.get("v", 0) or 0),
                })
            except (KeyError, ValueError):
                continue
    return out


def _stoppages(dataset: Path) -> list[tuple[float, float, str]]:
    p = dataset / "debug" / "stoppages.csv"
    if not p.exists():
        return []
    out = []
    with p.open("r", errors="replace") as f:
        reader = csv.reader(f)
        header = next(reader, None)
        if not header:
            return []
        for row in reader:
            if len(row) >= 8:
                try:
                    out.append((float(row[3]), float(row[4]), row[7]))
                except (ValueError, IndexError):
                    continue
    return out


def run(dataset: Path, out: Path, color_by: str, highlight: list[int]) -> dict:
    rows = _load_summary(dataset)
    if not rows:
        return {}

    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    import numpy as np

    xs = np.array([r["x"] for r in rows])
    ys = np.array([r["y"] for r in rows])

    fig, ax = plt.subplots(figsize=(10, 8))

    if color_by == "mode":
        modes = sorted({r["mode"] for r in rows})
        cmap = plt.get_cmap("tab10")
        for i, m in enumerate(modes):
            mask = np.array([r["mode"] == m for r in rows])
            ax.plot(xs[mask], ys[mask], ".", markersize=2, color=cmap(i % 10), label=m)
        ax.legend(loc="best", fontsize=8, title="mode")
    else:  # speed
        vs = np.array([abs(r["v"]) for r in rows])
        sc = ax.scatter(xs, ys, c=vs, s=2, cmap="plasma")
        fig.colorbar(sc, ax=ax, label="|v| (m/s)")

    # Start/end markers
    ax.plot(xs[0], ys[0], "g^", markersize=12, label="start")
    ax.plot(xs[-1], ys[-1], "bv", markersize=12, label="end")

    # Stoppages
    for sx, sy, status in _stoppages(dataset):
        ax.plot(sx, sy, "r*", markersize=14)
        ax.annotate(status[:40], (sx, sy), fontsize=7, alpha=0.6,
                    textcoords="offset points", xytext=(5, 5))

    # Highlighted frames
    if highlight:
        hi = {r["frame_id"]: (r["x"], r["y"]) for r in rows if r["frame_id"] in highlight}
        for fid, (hx, hy) in hi.items():
            ax.plot(hx, hy, "o", markersize=12, markerfacecolor="orange", markeredgecolor="black")
            ax.annotate(f"fid={fid}", (hx, hy), fontsize=8,
                        textcoords="offset points", xytext=(8, -8))

    ax.set_aspect("equal")
    ax.set_xlabel("x (m)")
    ax.set_ylabel("y (m)")
    ax.set_title(f"Trajectory — {dataset.name}")
    ax.grid(True, alpha=0.3)
    out.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(out, dpi=100, bbox_inches="tight")
    plt.close(fig)

    return {
        "points": len(rows),
        "x_range": [round(float(xs.min()), 2), round(float(xs.max()), 2)],
        "y_range": [round(float(ys.min()), 2), round(float(ys.max()), 2)],
        "stoppage_count": len(_stoppages(dataset)),
        "highlighted": list(hi.keys()) if highlight else [],
        "out_path": str(out),
    }


def main() -> None:
    reexec_in_mule_venv()
    ap = argparse.ArgumentParser(description=(__doc__ or "").splitlines()[0] if __doc__ else "")
    ap.add_argument("--dataset", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--color-by", choices=["mode", "speed"], default="mode")
    ap.add_argument("--highlight-frames", default="")
    ap.add_argument("--json", action="store_true")
    args = ap.parse_args()

    highlight = [int(x) for x in args.highlight_frames.split(",") if x.strip().isdigit()]
    result = run(resolve_dataset(args.dataset), Path(args.out).expanduser().resolve(),
                 args.color_by, highlight)
    write_out(result, None, args.json)


if __name__ == "__main__":
    sys.exit(main() or 0)
