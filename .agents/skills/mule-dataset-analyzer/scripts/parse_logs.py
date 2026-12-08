#!/usr/bin/env python3
"""parse_logs.py — structured log extraction across all Mule log files.

Uses ripgrep as a pre-filter (level/window/grep) and then applies the
multi-grammar parser from regex_patterns.parse_log_line. Continuation lines
get attached to the previous structured record.

Usage:
    parse_logs.py --dataset <path> [--files <csv>]
                  [--level WARNING+] [--window t0,t1]
                  [--grep <regex>] [--limit N] [--json]

Examples:
    # All WARNINGS and worse across all logs
    parse_logs.py --dataset X --level WARNING+

    # Narrow to a time window (unix-seconds or 'YYYY-MM-DD HH:MM:SS')
    parse_logs.py --dataset X --window "1775473629,1775473650"
    parse_logs.py --dataset X --window "2026-04-06 16:37:09,2026-04-06 16:37:30"

    # Grep a substring inside messages
    parse_logs.py --dataset X --grep "heartbeat|cte"
"""
from __future__ import annotations

import argparse
import shutil
import subprocess
import sys
from pathlib import Path
from typing import Iterable

from _common import (  # pyright: ignore[reportMissingImports]
    die,
    log_ts_to_unix,
    resolve_dataset,
    write_out,
)
from regex_patterns import (  # pyright: ignore[reportMissingImports]
    LEVEL_ORDER,
    LOG_SOURCES,
    RG_ANY_STRUCTURED,
    parse_log_line,
)


def _parse_window(s: str | None) -> tuple[float, float] | None:
    if not s:
        return None
    a, _, b = s.partition(",")
    if not b:
        die("--window needs two values separated by a comma")
        return None

    def _to_unix(x: str) -> float:
        x = x.strip()
        try:
            return float(x)
        except ValueError:
            return log_ts_to_unix(x)

    return (_to_unix(a), _to_unix(b))


def _resolve_level(spec: str | None) -> int:
    if not spec:
        return LEVEL_ORDER["DEBUG"]
    s = spec.upper().rstrip("+")
    if s not in LEVEL_ORDER:
        die(f"Unknown level: {spec}")
        return 0
    return LEVEL_ORDER[s]


def _rg_available() -> bool:
    return shutil.which("rg") is not None


def _stream_lines(files: Iterable[Path], grep: str | None) -> Iterable[tuple[Path, str]]:
    """Yield (src, line) pairs. Uses rg to pre-filter if available."""
    files = [f for f in files if f.exists() and f.stat().st_size > 0]
    if not files:
        return
    if _rg_available():
        # Filter to structured lines OR continuation lines (we need the latter
        # for multi-line error bodies). The parser is cheap; we just need rg
        # to drop gigantic files we don't care about. So we run rg per-file.
        for f in files:
            cmd = ["rg", "--no-heading", "--with-filename", "--line-number",
                   RG_ANY_STRUCTURED, str(f)]
            if grep:
                # Apply grep as a second pass via pipe
                cmd = ["rg", "--no-heading", "--with-filename", "--line-number",
                       "-e", RG_ANY_STRUCTURED, "-e", grep, str(f)]
            try:
                proc = subprocess.Popen(cmd, stdout=subprocess.PIPE, text=True)
                assert proc.stdout is not None
                for raw in proc.stdout:
                    # rg output: <path>:<lineno>:<content>
                    parts = raw.rstrip("\n").split(":", 2)
                    if len(parts) == 3:
                        yield f, parts[2]
                proc.wait()
            except FileNotFoundError:
                # rg disappeared between check and run; fall through
                pass
    else:
        # Pure Python fallback
        for f in files:
            try:
                with f.open("r", errors="replace") as fp:
                    for line in fp:
                        if grep and grep not in line:
                            continue
                        yield f, line.rstrip("\n")
            except OSError:
                continue


def _file_set(dataset: Path, files_arg: str | None) -> list[Path]:
    if files_arg:
        wanted = {x.strip() for x in files_arg.split(",")}
        candidates = [dataset / w if w.endswith(".log") else dataset / f"{w}.log" for w in wanted]
    else:
        candidates = [dataset / s for s in LOG_SOURCES]
    return [c for c in candidates if c.exists()]


import re as _re


def collect(
    files: list[Path],
    level_min: int,
    window: tuple[float, float] | None,
    grep: str | None,
    limit: int,
) -> list[dict]:
    grep_re = _re.compile(grep) if grep else None
    out: list[dict] = []
    current: dict | None = None
    for src, raw in _stream_lines(files, grep):
        parsed = parse_log_line(raw)
        if parsed is None:
            # Continuation line — attach to the last kept record if any.
            if out and out[-1] is current:
                out[-1].setdefault("continuation", []).append(raw[:500])
            continue

        # Use the structured message for grep, with the raw line as fallback.
        haystack = parsed.get("msg", "") or raw
        if grep_re is not None and not grep_re.search(haystack):
            current = None
            continue

        # Level filter
        if LEVEL_ORDER.get(parsed["level"], 0) < level_min:
            current = None
            continue

        # Time window filter (only grammars that have a ts)
        ts_iso = parsed.get("ts_iso")
        unix_ts: float | None = None
        if ts_iso:
            try:
                unix_ts = log_ts_to_unix(ts_iso)
            except ValueError:
                unix_ts = None
        if window is not None and unix_ts is not None:
            if unix_ts < window[0] or unix_ts > window[1]:
                current = None
                continue

        record = {
            "log_source": src.name,
            **parsed,
            "unix_ts": unix_ts,
        }
        out.append(record)
        current = record
        if len(out) >= limit:
            break
    return out


def main() -> None:
    ap = argparse.ArgumentParser(description=(__doc__ or "").splitlines()[0] if __doc__ else "")
    ap.add_argument("--dataset", required=True)
    ap.add_argument("--files", default=None, help="comma-sep log filenames (default: all)")
    ap.add_argument("--level", default=None, help="WARNING, ERROR+, FATAL, etc.")
    ap.add_argument("--window", default=None, help="unix,unix or ISO,ISO")
    ap.add_argument("--grep", default=None)
    ap.add_argument("--limit", type=int, default=2000)
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--out", default=None)
    args = ap.parse_args()

    ds = resolve_dataset(args.dataset)
    files = _file_set(ds, args.files)
    if not files:
        die("No log files found for the given --files selection")
        return
    level_min = _resolve_level(args.level)
    window = _parse_window(args.window)

    records = collect(files, level_min, window, args.grep, args.limit)
    # Trim bulky fields when outputting text
    if not args.json:
        trimmed = []
        for r in records:
            t = {
                "src": r["log_source"],
                "ts": r.get("ts_iso", ""),
                "level": r["level"],
                "loc": r.get("file", r.get("func", r.get("tag", "-"))),
                "msg": (r["msg"][:200] + "…") if len(r.get("msg", "")) > 200 else r.get("msg", ""),
            }
            if "continuation" in r:
                t["cont"] = f"(+{len(r['continuation'])} lines)"
            trimmed.append(t)
        write_out(trimmed, args.out, False)
    else:
        write_out(records, args.out, True)


if __name__ == "__main__":
    sys.exit(main() or 0)
