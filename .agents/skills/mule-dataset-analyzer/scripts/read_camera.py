#!/usr/bin/env python3
"""read_camera.py — extract a camera or depth frame at a given lidar frame_id.

Mule datasets store:
  debug/cam_{id}0-0-NN.mp4           — H.265 RGB video (15 fps)
  debug/cam_{id}.csv                  — records the wall-clock ts of frame iter=0
  debug/depth_trunc_{id}-NN.mp4       — 8-bit GRAY8 depth video
  debug/depth_trunc_vid_{id}.csv      — scale factor + ts of iter=0

We map lidar `frame_id` → wall-clock ts (via frames.csv/summary.csv) → video
frame index (via the per-camera start ts and the MP4's nominal fps).

Usage:
    read_camera.py --dataset <path> --frame-id <N> --cam front --type rgb --out /tmp/c.png
    read_camera.py --dataset <path> --frame-id <N> --cam front --type depth --out /tmp/d.png

NOTE: Needs opencv. Will re-exec under Mule venv if available.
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
    unix_to_iso,
    write_out,
)


def _cam_start_ts(dataset: Path, cam: str, type_: str) -> tuple[float, float, int]:
    """Return (start_ts, fps_hint, scale_or_0) for the given camera+type."""
    if type_ == "rgb":
        ts_file = dataset / "debug" / f"cam_{cam}.csv"
        fps_hint = 15.0
        scale = 0
    else:
        ts_file = dataset / "debug" / f"depth_trunc_vid_{cam}.csv"
        fps_hint = 30.0
        scale = 0
    if not ts_file.exists():
        die(f"Missing camera timestamps: {ts_file}")
        return 0.0, fps_hint, scale
    with ts_file.open("r", errors="replace") as f:
        reader = csv.DictReader(f)
        # Normalize headers (some files have leading space)
        reader.fieldnames = [h.strip() for h in reader.fieldnames or []]
        row = next(reader, None)
    if row is None:
        die(f"{ts_file} is empty")
        return 0.0, fps_hint, scale
    try:
        start_ts = float(row["time"])
    except (KeyError, ValueError) as e:
        die(f"Bad timestamp in {ts_file}: {e!r}")
        return 0.0, fps_hint, scale
    if type_ == "depth":
        try:
            scale = int(row.get("scale", 0) or 0)
        except ValueError:
            pass
    return start_ts, fps_hint, scale


def _frame_id_to_unix(dataset: Path, frame_id: int) -> float | None:
    import frame_map  # pyright: ignore[reportMissingImports]

    idx = frame_map._load_index(dataset)
    r = frame_map.lookup_by_frame(idx, frame_id)
    return r["time"] if r else None


def _find_mp4(dataset: Path, cam: str, type_: str) -> Path:
    if type_ == "rgb":
        matches = sorted((dataset / "debug").glob(f"cam_{cam}0-0-*.mp4"))
    else:
        matches = sorted((dataset / "debug").glob(f"depth_trunc_{cam}-*.mp4"))
    if not matches:
        die(f"No MP4 found for cam={cam} type={type_} in debug/")
    return matches[0]


def run(dataset: Path, frame_id: int, cam: str, type_: str, out: Path) -> dict:
    import cv2  # type: ignore

    target_ts = _frame_id_to_unix(dataset, frame_id)
    if target_ts is None:
        die(f"Cannot map frame_id {frame_id} to timestamp")
        return {}

    start_ts, fps, scale = _cam_start_ts(dataset, cam, type_)
    video = _find_mp4(dataset, cam, type_)

    cap = cv2.VideoCapture(str(video))
    if not cap.isOpened():
        die(f"Cannot open {video}")
        return {}
    total = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))
    real_fps = cap.get(cv2.CAP_PROP_FPS) or fps
    target_idx = int(round((target_ts - start_ts) * real_fps))
    target_idx = max(0, min(total - 1, target_idx))

    cap.set(cv2.CAP_PROP_POS_FRAMES, target_idx)
    ok, frame = cap.read()
    cap.release()
    if not ok or frame is None:
        die(f"Failed to read frame {target_idx} from {video}")
        return {}

    # Depth-truncated video is GRAY8, value ~= depth_mm * 255 / (scale*1000)
    # Show as a heatmap for human consumption.
    if type_ == "depth":
        import matplotlib
        matplotlib.use("Agg")
        import matplotlib.pyplot as plt

        gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY) if frame.ndim == 3 else frame
        fig, ax = plt.subplots(figsize=(8, 6))
        im = ax.imshow(gray, cmap="viridis")
        ax.set_title(f"Depth {cam} frame_id={frame_id} (scale={scale}, vid_idx={target_idx})")
        fig.colorbar(im, ax=ax, label="depth (8-bit)")
        out.parent.mkdir(parents=True, exist_ok=True)
        fig.savefig(out, dpi=100, bbox_inches="tight")
        plt.close(fig)
    else:
        out.parent.mkdir(parents=True, exist_ok=True)
        cv2.imwrite(str(out), frame)

    return {
        "frame_id": frame_id,
        "target_ts": target_ts,
        "iso_ts": unix_to_iso(target_ts) if target_ts else None,
        "cam_start_ts": start_ts,
        "video": str(video),
        "video_frame_idx": target_idx,
        "video_total_frames": total,
        "video_fps": round(real_fps, 2),
        "type": type_,
        "depth_scale": scale if type_ == "depth" else None,
        "out_path": str(out),
    }


def main() -> None:
    reexec_in_mule_venv()

    ap = argparse.ArgumentParser(description=(__doc__ or "").splitlines()[0] if __doc__ else "")
    ap.add_argument("--dataset", required=True)
    ap.add_argument("--frame-id", type=int, required=True)
    ap.add_argument("--cam", required=True)
    ap.add_argument("--type", choices=["rgb", "depth"], default="rgb")
    ap.add_argument("--out", required=True)
    ap.add_argument("--json", action="store_true")
    args = ap.parse_args()

    result = run(resolve_dataset(args.dataset), args.frame_id, args.cam, args.type,
                 Path(args.out).expanduser().resolve())
    write_out(result, None, args.json)


if __name__ == "__main__":
    sys.exit(main() or 0)
