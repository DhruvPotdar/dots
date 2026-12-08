#!/usr/bin/env python3
"""read_drivable.py — render a drivable-region grid for one frame as PNG.

Wraps ati.tools.reader.drivable_reader.DrivableDataReader. Output is the 320×320
occupancy heatmap (0 = obstacle, 1 = drivable).

Usage:
    read_drivable.py --dataset <path> --frame-id <N> --out /tmp/drv.png

NOTE: Requires Mule venv (ati.* + protobuf + zstandard + numpy + pandas).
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


def run(dataset: Path, frame_id: int, out: Path) -> dict:
    ensure_ati_import()
    try:
        from ati.tools.reader.drivable_reader import DrivableDataReader  # type: ignore
    except Exception as e:  # noqa: BLE001
        die(f"ati.tools.reader.drivable_reader import failed: {e!r}. Use Mule venv.")
        return {}

    reader = DrivableDataReader(str(dataset))
    dr = reader.get_drivable(frame_id)
    if dr is None:
        die(f"No drivable entry for frame_id={frame_id}")
        return {}

    import numpy as np

    # Grid layout: DrivableRegion.grid is a flat byte array, reshape 320x320 by default
    try:
        grid = np.frombuffer(dr.grid, dtype=np.uint8).astype(np.float32) / 255.0
        # Default shape (DriveGrid2D default): 320x320
        side = int(np.sqrt(grid.size))
        grid = grid.reshape(side, side)
    except (ValueError, AttributeError) as e:
        die(f"Failed to decode drivable grid: {e!r}")
        return {}

    origin = (float(getattr(dr, "origin_x", 0.0)), float(getattr(dr, "origin_y", 0.0)))

    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    out.parent.mkdir(parents=True, exist_ok=True)
    fig, ax = plt.subplots(figsize=(8, 8))
    im = ax.imshow(grid, cmap="RdYlGn", origin="lower", vmin=0, vmax=1)
    ax.set_title(f"Drivable grid  frame_id={frame_id}  origin=({origin[0]:.2f}, {origin[1]:.2f})")
    ax.set_xlabel("grid x")
    ax.set_ylabel("grid y")
    fig.colorbar(im, ax=ax, label="drivable (1 = free, 0 = obstacle)")
    fig.savefig(out, dpi=100, bbox_inches="tight")
    plt.close(fig)

    return {
        "frame_id": frame_id,
        "grid_shape": list(grid.shape),
        "origin": list(origin),
        "occupied_fraction": float((grid < 0.5).mean()),
        "drivable_fraction": float((grid >= 0.5).mean()),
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
