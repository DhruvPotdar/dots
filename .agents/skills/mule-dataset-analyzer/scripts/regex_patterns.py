"""Shared regex + constants for the mule-dataset-analyzer skill.

Mule logs use several grammars. Downstream scripts should always parse via
`parse_log_line()` which tries each format in order.
"""
import re
from typing import Optional

# ---------------------------------------------------------------------------
# Grammar A — Python logger with file:lineno location.
#   2026-04-06 16:36:51 - INFO [record_sensors.py:349] Starting mule_comms.log thread
# Used by: mule.log, orchestrator.log, mule_drivers.log (Python bits), mule_epo.log, netra.log
# ---------------------------------------------------------------------------
PY_FILE = re.compile(
    r"^(?P<ts>\d{4}-\d{2}-\d{2} \d{2}:\d{2}:\d{2})"
    r"\s*-\s*(?P<level>\w+)"
    r"\s*\[(?P<file>[^:\]\s]+):(?P<line>\d+)\]"
    r"\s*(?P<msg>.*)$"
)

# ---------------------------------------------------------------------------
# Grammar B — Python logger with function name instead of file:line.
#   2026-04-06 16:36:52 - INFO [send_sherpa_status] pushing sherpa status ...
# Used heavily by: mule_comms.log
# ---------------------------------------------------------------------------
PY_FUNC = re.compile(
    r"^(?P<ts>\d{4}-\d{2}-\d{2} \d{2}:\d{2}:\d{2})"
    r"\s*-\s*(?P<level>\w+)"
    r"\s*\[(?P<func>[^\[\]:]+)\]"
    r"\s*(?P<msg>.*)$"
)

# ---------------------------------------------------------------------------
# Grammar C — glog (C++ drivers, Livox, Kinco, etc.).
#   I20260409 15:09:49.526455    37 livox_manager.cpp:16] Couldn't get index, handle: ...
#   F20260409 15:11:31.923282   383 yellimonitor_utils.cpp:40] ErrorKey:runaway_monitor_error
# Severity letter: I=INFO, W=WARNING, E=ERROR, F=FATAL, D=DEBUG
# Used by: mule_drivers.log (C++ bits), some mule.log fragments
# ---------------------------------------------------------------------------
GLOG = re.compile(
    r"^(?P<sev>[IWEFD])"
    r"(?P<date>\d{8})\s+"
    r"(?P<time>\d{2}:\d{2}:\d{2}\.\d{6})"
    r"\s+(?P<tid>\d+)"
    r"\s+(?P<file>[^:\]\s]+):(?P<line>\d+)\]"
    r"\s*(?P<msg>.*)$"
)

GLOG_SEV_TO_LEVEL = {
    "I": "INFO",
    "W": "WARNING",
    "E": "ERROR",
    "F": "FATAL",
    "D": "DEBUG",
}

# ---------------------------------------------------------------------------
# Grammar D — ultralytics / external lib warnings with emoji prefix.
#   WARNING ⚠️ user config directory '/.config/Ultralytics' is not writeable...
# No timestamp; treat as orphan-with-level.
# ---------------------------------------------------------------------------
BARE_LEVEL = re.compile(r"^(?P<level>DEBUG|INFO|WARNING|ERROR|CRITICAL|FATAL)\b\s*(?P<msg>.*)$")

# ---------------------------------------------------------------------------
# Grammar E — numba / cache / misc bracketed prefix.
#   [cache] index loaded from '/app/out/...'
# No level, no timestamp. Low-signal; we preserve as msg with source="cache".
# ---------------------------------------------------------------------------
BRACKET_PREFIX = re.compile(r"^\[(?P<tag>[^\]]+)\]\s*(?P<msg>.*)$")


# ripgrep patterns to pre-filter for parseable lines (used by parse_logs.py)
RG_TS_PREFIX = r"^\d{4}-\d{2}-\d{2} \d{2}:\d{2}:\d{2}"
RG_GLOG_PREFIX = r"^[IWEFD]\d{8} \d{2}:\d{2}:\d{2}\."
RG_ANY_STRUCTURED = f"({RG_TS_PREFIX})|({RG_GLOG_PREFIX})"

# Levels we care about in increasing severity
LEVEL_ORDER = {
    "DEBUG": 0,
    "INFO": 1,
    "WARNING": 2,
    "ERROR": 3,
    "CRITICAL": 4,
    "FATAL": 4,
}


def parse_log_line(raw: str) -> Optional[dict]:
    """Try all grammars in order. Return dict or None if unparseable (continuation).

    Returned fields (always present):
      grammar: 'py_file' | 'py_func' | 'glog' | 'bare' | 'bracket'
      level:   canonical level string
      msg:     message body
    Optional fields depending on grammar:
      ts_iso:  '%Y-%m-%d %H:%M:%S'  (py_file / py_func only)
      glog_ts: raw glog timestamp   (glog only)
      file, line, func, tag
    """
    s = raw.rstrip("\n")
    if not s.strip():
        return None

    m = PY_FILE.match(s)
    if m:
        return {
            "grammar": "py_file",
            "ts_iso": m.group("ts"),
            "level": m.group("level").upper(),
            "file": m.group("file"),
            "line": int(m.group("line")),
            "msg": m.group("msg"),
        }

    m = PY_FUNC.match(s)
    if m:
        return {
            "grammar": "py_func",
            "ts_iso": m.group("ts"),
            "level": m.group("level").upper(),
            "func": m.group("func"),
            "msg": m.group("msg"),
        }

    m = GLOG.match(s)
    if m:
        # glog date: YYYYMMDD, time: HH:MM:SS.uuuuuu
        d = m.group("date")
        iso_date = f"{d[0:4]}-{d[4:6]}-{d[6:8]}"
        iso_time = m.group("time").split(".")[0]
        return {
            "grammar": "glog",
            "ts_iso": f"{iso_date} {iso_time}",
            "glog_ts": f"{d} {m.group('time')}",
            "level": GLOG_SEV_TO_LEVEL[m.group("sev")],
            "tid": int(m.group("tid")),
            "file": m.group("file"),
            "line": int(m.group("line")),
            "msg": m.group("msg"),
        }

    m = BARE_LEVEL.match(s)
    if m:
        return {
            "grammar": "bare",
            "level": m.group("level").upper(),
            "msg": m.group("msg"),
        }

    m = BRACKET_PREFIX.match(s)
    if m:
        return {
            "grammar": "bracket",
            "level": "INFO",
            "tag": m.group("tag"),
            "msg": m.group("msg"),
        }

    return None  # continuation / unstructured


# ---------------------------------------------------------------------------
# Dataset folder naming (from orchestrator_utils.get_folder_name)
# {YYYY-MM-DD-HH-MM-SS}-{hostname}-{customer}-{location}-{site}-{mode}[-{tag}]
# ---------------------------------------------------------------------------
DATASET_FOLDER = re.compile(
    r"^(?P<date>\d{4}-\d{2}-\d{2}-\d{2}-\d{2}-\d{2})"
    r"-(?P<hostname>[^-]+)"
    r"-(?P<customer>[^-]+)"
    r"-(?P<location>[^-]+)"
    r"-(?P<site>[^-]+)"
    r"-(?P<mode>[^-]+)"
    r"(?:-(?P<tag>.+))?$"
)

# ---------------------------------------------------------------------------
# info.txt fields (mixture of `key: value` and compound `key1: v1, key2: v2`)
# ---------------------------------------------------------------------------
INFO_KV_LINE = re.compile(r"^([A-Za-z0-9_ ()]+?)\s*:\s*(.+)$")
INFO_SHERPA = re.compile(r"^sherpa:\s*(?P<hostname>\S+)\s+(?P<ip>\S+)\s*$")

# ---------------------------------------------------------------------------
# Error code format (from handle_errors.py)
#   {type}-{vehicle}-{classification}{module}-{sub_module}{description}
# Example: 1-103-1-01-03-01
# ---------------------------------------------------------------------------
ERROR_CODE = re.compile(
    r"(?P<type>\d)-(?P<vehicle>\d+)-"
    r"(?P<classification>\d)(?P<module>\d{2})-"
    r"(?P<sub_module>\d{2})(?P<description>\d+)"
)

# Detect fatal error banner
FATAL_BANNER = re.compile(r"=+\s*FATAL\s*ERROR\s*=+", re.IGNORECASE)

# ErrorKey pattern from glog fatal (e.g. `ErrorKey:runaway_monitor_error{`)
GLOG_ERROR_KEY = re.compile(r"ErrorKey:(?P<key>\w+)")

# ---------------------------------------------------------------------------
# Config key severity — any fqn key matching one of these => CRITICAL
# Used by config_diff.py. Order matters (first match wins).
# ---------------------------------------------------------------------------
CRITICAL_CONFIG_PATTERNS = [
    re.compile(r"(^|\.)transforms?(\.|$)"),
    re.compile(r"pid[_\.]?gains?", re.IGNORECASE),
    re.compile(r"(^|\.)safety(\.|$)", re.IGNORECASE),
    re.compile(r"(^|\.)exceptions?(\.|$)", re.IGNORECASE),
    re.compile(r"\.k[pid](\.|$)"),
    re.compile(r"limit", re.IGNORECASE),
    re.compile(r"thresh(old)?", re.IGNORECASE),
    re.compile(r"max_v|max_w|max_speed|max_accel", re.IGNORECASE),
    re.compile(r"calibration", re.IGNORECASE),
    re.compile(r"wheelbase|track_width|rear_axle", re.IGNORECASE),
]


def classify_config_key(key: str) -> str:
    """Return 'CRITICAL' if the fqn config key matches a sensitive pattern, else 'INFO'."""
    for pat in CRITICAL_CONFIG_PATTERNS:
        if pat.search(key):
            return "CRITICAL"
    return "INFO"


# ---------------------------------------------------------------------------
# Log source → emitter mapping (for error attribution)
# ---------------------------------------------------------------------------
LOG_SOURCES = [
    "mule.log",
    "mule_drivers.log",
    "mule_comms.log",
    "orchestrator.log",
    "mule_epo.log",
    "netra.log",
]
