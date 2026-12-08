#!/usr/bin/env python3
"""plot_control.py — control-window diagnostic plot around a frame_id.

Generates a 4-panel figure covering a time window centered on `--around`:
  1. v / v_ref (wheel_control.csv)
  2. w / w_ref
  3. CTE (cross-track error) from tracker.csv
  4. Tracker processing latency (ms)

Usage:
    plot_control.py --dataset <path> --around <frame_id> --window <seconds>
                    --out /tmp/control.png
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


def _read(path: Path, numeric_cols: list[str]) -> list[dict]:
    if not path.exists():
        return []
    out = []
    with path.open("r", errors="replace") as f:
        for r in csv.DictReader(f):
            try:
                t = float(r.get("time", 0))
            except ValueError:
                continue
            d = {"time": t}
            for k in numeric_cols:
                try:
                    d[k] = float(r.get(k, 0) or 0)
                except ValueError:
                    d[k] = 0.0
            out.append(d)
    return out


def _frame_to_time(dataset: Path, frame_id: int) -> float | None:
    import frame_map  # pyright: ignore[reportMissingImports]
    idx = frame_map._load_index(dataset)
    r = frame_map.lookup_by_frame(idx, frame_id)
    return r["time"] if r else None


def run(dataset: Path, frame_id: int, half_window: float, out: Path) -> dict:
    t0 = _frame_to_time(dataset, frame_id)
    if t0 is None:
        die(f"Cannot map frame_id {frame_id}")
        return {}
    tmin, tmax = t0 - half_window, t0 + half_window

    wc = [r for r in _read(dataset / "debug" / "wheel_control.csv", ["v", "w", "v_ref", "w_ref"])
          if tmin <= r["time"] <= tmax]
    tr = [r for r in _read(dataset / "debug" / "tracker.csv",
                            ["cte", "te", "tracker_loop_processing_time", "local_planner_processing_time"])
          if tmin <= r["time"] <= tmax]

    if not wc and not tr:
        die(f"No data in window [{tmin}, {tmax}]")
        return {}

    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    fig, axes = plt.subplots(4, 1, figsize=(10, 10), sharex=True)
    # 1 — v
    if wc:
        t = [r["time"] - t0 for r in wc]
        axes[0].plot(t, [r["v"] for r in wc], label="v actual")
        axes[0].plot(t, [r["v_ref"] for r in wc], "--", label="v_ref", alpha=0.7)
        axes[0].set_ylabel("v (m/s)")
        axes[0].legend(fontsize=8)
    axes[0].set_title(f"Control window — frame_id={frame_id}, ±{half_window}s")
    # 2 — w
    if wc:
        t = [r["time"] - t0 for r in wc]
        axes[1].plot(t, [r["w"] for r in wc], label="w actual")
        axes[1].plot(t, [r["w_ref"] for r in wc], "--", label="w_ref", alpha=0.7)
        axes[1].set_ylabel("w (rad/s)")
        axes[1].legend(fontsize=8)
    # 3 — CTE
    if tr:
        t = [r["time"] - t0 for r in tr]
        axes[2].plot(t, [r["cte"] for r in tr], label="cte", color="red")
        axes[2].plot(t, [r["te"] for r in tr], label="te", color="orange", alpha=0.7)
        axes[2].axhline(0, color="gray", linewidth=0.5)
        axes[2].set_ylabel("error")
        axes[2].legend(fontsize=8)
    # 4 — latency
    if tr:
        t = [r["time"] - t0 for r in tr]
        axes[3].plot(t, [r["tracker_loop_processing_time"] for r in tr], label="tracker loop (ms)")
        axes[3].plot(t, [r["local_planner_processing_time"] for r in tr],
                     label="local planner (ms)", alpha=0.7)
        axes[3].set_ylabel("latency (ms)")
        axes[3].legend(fontsize=8)

    for ax in axes:
        ax.grid(True, alpha=0.3)
        ax.axvline(0, color="black", linewidth=0.8, linestyle=":")
    axes[-1].set_xlabel(f"t - t_frame (s)  |  frame_id={frame_id}")

    out.parent.mkdir(parents=True, exist_ok=True)
    fig.tight_layout()
    fig.savefig(out, dpi=100, bbox_inches="tight")
    plt.close(fig)

    return {
        "frame_id": frame_id,
        "center_time": t0,
        "half_window_s": half_window,
        "wheel_control_samples": len(wc),
        "tracker_samples": len(tr),
        "out_path": str(out),
    }


def main() -> None:
    reexec_in_mule_venv()
    ap = argparse.ArgumentParser(description=(__doc__ or "").splitlines()[0] if __doc__ else "")
    ap.add_argument("--dataset", required=True)
    ap.add_argument("--around", type=int, required=True, help="frame_id")
    ap.add_argument("--window", type=float, default=5.0, help="half-window seconds")
    ap.add_argument("--out", required=True)
    ap.add_argument("--json", action="store_true")
    args = ap.parse_args()

    result = run(resolve_dataset(args.dataset), args.around, args.window,
                 Path(args.out).expanduser().resolve())
    write_out(result, None, args.json)


if __name__ == "__main__":
    sys.exit(main() or 0)
