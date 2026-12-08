# Mule log file formats

Mule logs use **five distinct grammars**. `scripts/regex_patterns.py:parse_log_line()` tries them in order — always go through that function, never roll your own regex.

## Grammar A — Python logger with file:line

```
2026-04-06 16:36:51 - INFO [record_sensors.py:349] Starting mule_comms.log thread
```

Canonical Python logger format: `%(asctime)s - %(levelname)s [%(filename)s:%(lineno)d] %(message)s`.
Emitted by: `mule.log`, `orchestrator.log`, `mule_epo.log`, `netra.log`, most of `mule_drivers.log`.

## Grammar B — Python logger with function name

```
2026-04-06 16:36:52 - INFO [send_sherpa_status] pushing sherpa status to tx queue, {...}
```

Same shape as A but the bracketed field is a function name (no `:line`). Emitted predominantly by `mule_comms.log` (fleet-manager RPC handlers).

## Grammar C — glog (C++)

```
I20260409 15:09:49.526455    37 livox_manager.cpp:16] Couldn't get index, handle: 1895934144
W20260409 15:09:49.800491    32 kinco.cc:102] Unexpected heartbeat payload: 0
F20260409 15:11:31.923282   383 yellimonitor_utils.cpp:40] ErrorKey:runaway_monitor_error
```

Google glog format. Severity letter + packed date + microsecond time + thread id + `file:line]`. Severity map: `I→INFO, W→WARNING, E→ERROR, F→FATAL, D→DEBUG`. Emitted by C++ drivers (`livox*`, `kinco`, `yellimonitor`, etc.) in `mule_drivers.log` and sometimes `mule.log`.

`F`-level glog lines often precede a multi-line JSON payload with `ErrorKey:<name>` — captured by `GLOG_ERROR_KEY` for error attribution.

## Grammar D — Bare-level (external libs)

```
WARNING ⚠️ user config directory '/.config/Ultralytics' is not writeable, defaulting to '/tmp' or CWD.
```

No timestamp, no location. Level prefix only. Emitted by external libs (ultralytics, some warnings). Low priority — kept for completeness.

## Grammar E — Bracketed tag (cache / misc)

```
[cache] index loaded from '/app/out/lidar_.../lidar_utils.get_rotation_matrix_numba-622.py38.nbi'
```

Low-signal numba cache and similar. Kept as INFO-level info lines with `tag`.

## Continuation lines

Lines that don't match any grammar are treated as **continuations** of the previous line (e.g. JSON bodies of glog fatals, stack traces, multi-line numpy prints). `parse_logs.py` attaches them to the most recent structured line under `continuation_lines`.

Examples:
- `*** Check failure stack trace: ***` after a glog `F`
- Multi-line JSON: `{\n\t"ekf_vel" : 4.97,\n\t...}`
- Matrix prints: `[[          1       0.012           0]\n [     -0.012           1      ...`

## Level canonicalization

All grammars map to: `DEBUG < INFO < WARNING < ERROR < CRITICAL = FATAL`.
`parse_log_line()` always returns an uppercase `level` field.

## Which log to look at for what

| Symptom | Primary log | Secondary |
| --- | --- | --- |
| Control / tracking fault | `mule.log` | `orchestrator.log` (process group deaths) |
| Heartbeat timeout | `orchestrator.log` | `mule.log` |
| Runaway monitor fatal | `orchestrator.log` (glog F) | `mule.log` |
| Fleet-manager comms | `mule_comms.log` | — |
| Sensor driver issues | `mule_drivers.log` | `mule.log` (device_monitor lines) |
| EPO / battery | `mule_epo.log` | `mule_drivers.log` (powerboard) |
| Perception / YOLO / Ultralytics | `netra.log` | `mule.log` |
| Recording / file ops | `mule.log` (record_sensors.py) | — |

## Ripgrep pre-filter

`parse_logs.py` uses `rg` as the first pass. The master regex that matches *any* structured line (Grammar A/B/C prefix):

```
(^\d{4}-\d{2}-\d{2} \d{2}:\d{2}:\d{2})|(^[IWEFD]\d{8} \d{2}:\d{2}:\d{2}\.)
```

This drops bare continuations and non-log noise before Python parsing runs.
