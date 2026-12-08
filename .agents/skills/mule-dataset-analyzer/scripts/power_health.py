#!/usr/bin/env python3
"""power_health.py — voltage sag, current spike, and thermal-throttle detection.

Correlates:
  debug/powerboard.csv  (v28, drive/steer/brake/compute currents, temp_sense)
  debug/perf.csv        (cpu_temp, cpu_freq, load_avg, mem_used, wifi_temp)
  hub_currents.csv      (battery/hub motor current, capacitor voltage) if populated
  system.csv            (CAN-reported ref/value pairs) — reported as-is

Flagged events:
  voltage_sag    : v28 drops by > SAG_V (default 2.0 V) within SAG_WIN (500 ms)
  current_spike  : motor current > SPIKE_A (default 95th pct + 3 A)
  cpu_thermal    : cpu_temp > TEMP_C (default 80 °C)
  freq_throttle  : cpu_freq drops below 0.7 * rolling_max

Usage:
    power_health.py --dataset <path> [--around <frame_id> --window <s>] [--json]
"""
from __future__ import annotations

import argparse
import csv
import statistics
import sys
from pathlib import Path

from _common import (  # pyright: ignore[reportMissingImports]
    resolve_dataset,
    unix_to_iso,
    write_out,
)

SAG_V = 2.0
SAG_WIN = 0.5
TEMP_C = 80.0
FREQ_DROP_FRAC = 0.7


def _read(path: Path) -> list[dict]:
    if not path.exists() or path.stat().st_size == 0:
        return []
    rows = []
    with path.open("r", errors="replace") as f:
        for r in csv.DictReader(f):
            if r.get("time"):
                try:
                    r["time"] = float(r["time"])
                except ValueError:
                    continue
                rows.append(r)
    return rows


def _window_filter(rows: list[dict], center_t: float | None, half_window: float) -> list[dict]:
    if center_t is None:
        return rows
    return [r for r in rows if abs(r["time"] - center_t) <= half_window]


def _frame_to_time(dataset: Path, frame_id: int) -> float | None:
    import frame_map  # pyright: ignore[reportMissingImports]

    idx = frame_map._load_index(dataset)
    r = frame_map.lookup_by_frame(idx, frame_id)
    return r["time"] if r else None


def _voltage_sags(powerboard: list[dict]) -> list[dict]:
    if not powerboard:
        return []
    events = []
    prev = None
    for r in powerboard:
        try:
            v = float(r.get("v28_voltage", 0) or 0)
        except ValueError:
            continue
        if prev is not None:
            dv = prev[1] - v
            dt = r["time"] - prev[0]
            if dv >= SAG_V and 0 < dt <= SAG_WIN:
                events.append(
                    {
                        "time": r["time"],
                        "iso_ts": unix_to_iso(r["time"]),
                        "frame_id": int(float(r.get("frame_id", 0) or 0)),
                        "drop_v": round(dv, 2),
                        "v_before": round(prev[1], 2),
                        "v_after": round(v, 2),
                        "dt_s": round(dt, 3),
                    }
                )
        prev = (r["time"], v)
    return events


def _current_spikes(powerboard: list[dict]) -> list[dict]:
    if not powerboard:
        return []
    keys = ["drive_motor_current", "steer_motor_current", "brake_current", "compute_current"]
    events = []
    for k in keys:
        vals = []
        for r in powerboard:
            try:
                vals.append(float(r.get(k, 0) or 0))
            except ValueError:
                continue
        if len(vals) < 20:
            continue
        vals_sorted = sorted(vals)
        p95 = vals_sorted[int(len(vals_sorted) * 0.95)]
        threshold = max(p95 + 3.0, p95 * 1.5)
        for r in powerboard:
            try:
                v = float(r.get(k, 0) or 0)
            except ValueError:
                continue
            if v > threshold:
                events.append(
                    {
                        "time": r["time"],
                        "iso_ts": unix_to_iso(r["time"]),
                        "frame_id": int(float(r.get("frame_id", 0) or 0)),
                        "signal": k,
                        "value_a": round(v, 2),
                        "threshold_a": round(threshold, 2),
                    }
                )
    events.sort(key=lambda e: e["time"])
    # De-dup consecutive spikes within 0.1s on same signal
    deduped = []
    for e in events:
        if deduped and deduped[-1]["signal"] == e["signal"] and e["time"] - deduped[-1]["time"] < 0.1:
            continue
        deduped.append(e)
    return deduped


def _thermal_events(perf: list[dict]) -> list[dict]:
    events = []
    for r in perf:
        try:
            tmp = float(r.get("cpu_temp", 0) or 0)
        except ValueError:
            continue
        if tmp >= TEMP_C:
            events.append(
                {
                    "time": r["time"],
                    "iso_ts": unix_to_iso(r["time"]),
                    "cpu_temp_c": round(tmp, 2),
                    "wifi_temp_c": float(r.get("wifi_temp") or 0),
                    "cpu_freq_mhz": float(r.get("cpu_freq") or 0),
                }
            )
    return events


def _freq_throttle(perf: list[dict]) -> list[dict]:
    freqs = []
    for r in perf:
        try:
            freqs.append(float(r.get("cpu_freq", 0) or 0))
        except ValueError:
            continue
    freqs = [f for f in freqs if f > 0]
    if len(freqs) < 10:
        return []
    f_max = max(freqs)
    floor = f_max * FREQ_DROP_FRAC
    events = []
    for r in perf:
        try:
            f = float(r.get("cpu_freq", 0) or 0)
        except ValueError:
            continue
        if 0 < f < floor:
            events.append(
                {
                    "time": r["time"],
                    "iso_ts": unix_to_iso(r["time"]),
                    "cpu_freq_mhz": round(f, 0),
                    "typical_mhz": round(f_max, 0),
                    "drop_pct": round((1 - f / f_max) * 100, 1),
                }
            )
    return events


def _summary(rows: list[dict], keys: list[str]) -> dict:
    out = {}
    for k in keys:
        vals = []
        for r in rows:
            try:
                vals.append(float(r.get(k, 0) or 0))
            except ValueError:
                continue
        if vals:
            out[k] = {
                "min": round(min(vals), 3),
                "max": round(max(vals), 3),
                "mean": round(statistics.fmean(vals), 3),
            }
    return out


def run(dataset: Path, center_t: float | None, half_window: float) -> dict:
    pb = _window_filter(_read(dataset / "debug" / "powerboard.csv"), center_t, half_window)
    perf = _window_filter(_read(dataset / "debug" / "perf.csv"), center_t, half_window)
    hub = _window_filter(_read(dataset / "hub_currents.csv"), center_t, half_window)

    return {
        "dataset_path": str(dataset),
        "center_time": center_t,
        "half_window_s": half_window if center_t else None,
        "rowcounts": {"powerboard": len(pb), "perf": len(perf), "hub": len(hub)},
        "powerboard_summary": _summary(
            pb,
            ["v28_voltage", "v5_voltage", "v3p3_voltage", "brake_voltage",
             "drive_motor_current", "steer_motor_current", "compute_current",
             "temp_sense1", "temp_sense2"],
        ),
        "perf_summary": _summary(perf, ["cpu_temp", "wifi_temp", "cpu_freq", "load_avg_1", "mem_used"]),
        "hub_summary": _summary(hub, ["battery_current", "hub_motor_current", "capacitor_voltage", "motor_temperature"]),
        "events": {
            "voltage_sag": _voltage_sags(pb),
            "current_spike": _current_spikes(pb),
            "cpu_thermal": _thermal_events(perf),
            "freq_throttle": _freq_throttle(perf),
        },
    }


def main() -> None:
    ap = argparse.ArgumentParser(description=(__doc__ or "").splitlines()[0] if __doc__ else "")
    ap.add_argument("--dataset", required=True)
    ap.add_argument("--around", type=int, default=None, help="frame_id to center on")
    ap.add_argument("--window", type=float, default=5.0, help="half-window in seconds")
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--out", default=None)
    args = ap.parse_args()

    ds = resolve_dataset(args.dataset)
    center_t = _frame_to_time(ds, args.around) if args.around is not None else None
    write_out(run(ds, center_t, args.window), args.out, args.json)


if __name__ == "__main__":
    sys.exit(main() or 0)
