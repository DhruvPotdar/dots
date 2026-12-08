#!/usr/bin/env python3
"""events_timeline.py — unified chronological event list for a run.

Merges:
  - mode transitions (summary.csv)
  - stoppages (stoppages.csv)
  - sensor/safety exception *signatures* (first occurrence per signature only,
    to keep the timeline readable)
  - fatal errors (errors.csv)
  - ERROR+ / FATAL log lines (mule.log + orchestrator.log via parse_logs)

Output is the primary LLM-facing overview — keep it short and high-signal.

Usage:
    events_timeline.py --dataset <path> [--json]
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

from _common import (  # pyright: ignore[reportMissingImports]
    resolve_dataset,
    unix_to_iso,
    write_out,
)


def _mode_events(dataset: Path) -> list[dict]:
    import summary_stats  # pyright: ignore[reportMissingImports]

    s = summary_stats.run(dataset)
    events = []
    for t in s.get("mode_transitions", []):
        events.append(
            {
                "time": t["time"],
                "iso_ts": t["iso_ts"],
                "frame_id": t["frame_id"],
                "kind": "mode_change",
                "detail": f"{t['from']} → {t['to']}",
            }
        )
    # Stoppages
    for stp in s.get("stoppages", []):
        events.append(
            {
                "time": stp["time"],
                "iso_ts": stp["iso_ts"],
                "frame_id": stp["frame_id"],
                "kind": "stoppage",
                "detail": stp["status"][:200],
                "pose": stp.get("mule_xy"),
            }
        )
    return events


def _exception_events(dataset: Path) -> list[dict]:
    import exceptions_report  # pyright: ignore[reportMissingImports]

    rep = exceptions_report.run(dataset)
    events: list[dict] = []
    for kind, entries in (("safety_exc", rep["safety_exceptions"]), ("sensor_exc", rep["sensor_exceptions"])):
        for g in entries:
            if g.get("first_time") is None:
                continue
            events.append(
                {
                    "time": g["first_time"],
                    "iso_ts": g.get("first_iso"),
                    "frame_id": g.get("first_frame_id"),
                    "kind": kind,
                    "detail": f"[{g['count']}x] {g['signature']}",
                    "pose": g.get("first_pose"),
                }
            )
    for fe in rep["fatal_errors"]:
        try:
            t = float(fe.get("timestamp") or fe.get("time") or 0)
        except ValueError:
            t = 0.0
        events.append(
            {
                "time": t,
                "iso_ts": unix_to_iso(t) if t else None,
                "frame_id": None,
                "kind": "fatal_error",
                "detail": f"{fe.get('error_key') or fe.get('key') or '?'}: "
                f"{fe.get('error_display') or ''}".strip(": "),
            }
        )
    return events


def _log_error_events(dataset: Path) -> list[dict]:
    import parse_logs  # pyright: ignore[reportMissingImports]
    from regex_patterns import LEVEL_ORDER  # pyright: ignore[reportMissingImports]

    files = parse_logs._file_set(dataset, "mule.log,orchestrator.log")
    records = parse_logs.collect(files, LEVEL_ORDER["ERROR"], None, None, limit=500)
    events = []
    for r in records:
        t = r.get("unix_ts") or 0
        events.append(
            {
                "time": t,
                "iso_ts": r.get("ts_iso"),
                "frame_id": None,
                "kind": f"log_{r['level'].lower()}",
                "detail": f"[{r['log_source']}] {r.get('file', r.get('func', '-'))}: {r['msg'][:200]}",
            }
        )
    return events


def run(dataset: Path) -> dict:
    events = _mode_events(dataset) + _exception_events(dataset) + _log_error_events(dataset)
    events = [e for e in events if e.get("time")]
    events.sort(key=lambda e: e["time"])

    # De-duplicate identical consecutive (kind, detail) within 1s
    deduped: list[dict] = []
    for e in events:
        if deduped and deduped[-1]["kind"] == e["kind"] and deduped[-1]["detail"] == e["detail"] \
                and abs(e["time"] - deduped[-1]["time"]) < 1.0:
            continue
        deduped.append(e)

    # Compute relative T+ for each event from the first
    if deduped:
        t0 = deduped[0]["time"]
        for e in deduped:
            e["t_plus_s"] = round(e["time"] - t0, 2)

    return {
        "dataset_path": str(dataset),
        "event_count": len(deduped),
        "events": deduped,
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
