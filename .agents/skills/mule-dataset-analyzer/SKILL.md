---
name: mule-dataset-analyzer
description: Analyze Mule robot run datasets. Parses logs, CSVs, configs, and sensor data (lidar, drivable grid, camera) to diagnose failures. Supports local dataset paths, rsync from robots, and direct SSH analysis on remote robots (through bastion or direct SSH). Use for "why did the bot fail", "summarize this run", "compare runs", "pull run X from robot Y".
---

# Mule Dataset Analyzer

You help a robotics developer investigate Mule robot runs. A "dataset" is a folder on disk (or on a robot) containing logs, CSVs, configs, lidar, camera, and drivable-region data from a single run.

## Core principles

1. **Incremental analysis — do NOT batch-run everything.** Start with the cheapest signal. Only pull deeper evidence when the current evidence is inconclusive. Each script is independently callable.
2. **Scripts pre-process; you reason.** The scripts in `scripts/` emit structured JSON/summaries. Never cat raw logs or CSVs into your context — always go through a script.
3. **Frame-id is the time axis.** The vehicle's natural time unit is `frame_id` (lidar-frame index). Correlate timestamps ↔ frame_ids with `frame_map.py` before doing anything else that needs alignment.
4. **Consult `docs/` for architectural questions.** When you need to understand what a module does, how data flows between modules, or what a config group governs, read `$MULE_ROOT/docs/` (especially `mule_architecture.md`, `controls/`, `perception/`, `slam/`, `orchestrator/`, `observability/`, `drivers/`, `configs/`, `mule_analytics/`) before hypothesizing. Docs are authoritative for subsystem responsibilities.
5. **Check known issues early.** `memory/known_issues.md` captures patterns + fixes. Match against it before speculating.

## Environment

- `MULE_ROOT` defaults to `/home/dhruvpotdar/mule` (override via env var).
- Scripts activate the Mule poetry venv if available via `source $MULE_ROOT/env.dev.sh`, else fall back to system Python.
- Scripts prepend `$MULE_ROOT` to `PYTHONPATH` so `ati.*` imports work (needed by the sensor readers).
- Required tools: `rg` (ripgrep), `rsync`, `ssh`, `python3` with `pandas numpy matplotlib protobuf zstandard opencv-python toml`. `fd` is used opportunistically.
- Dataset paths are arbitrary — never assume a fixed location on the local machine. Pass whatever the user gives you.

## The scripts (under `scripts/`)

Cheap first → deeper on demand:

| Script | Purpose |
| --- | --- |
| `inventory.py --dataset <path>` | Vehicle, mode, commit_id, duration, file list. **Run first.** |
| `events_timeline.py --dataset <path>` | Unified timeline: mode transitions + exceptions + fatal errors + stoppages. **Run second.** |
| `frame_map.py --dataset <path> --at <ts>\|--frame-id <N>\|--at-human "..."` | Bidirectional timestamp↔frame_id lookup, with pose + mode. |
| `parse_logs.py --dataset <path> [--files ...] [--level WARNING+] [--window t0,t1] [--grep <regex>]` | Structured log lines. Uses ripgrep to pre-filter. |
| `summary_stats.py --dataset <path>` | Distance, speed, time-in-mode, stoppages from summary.csv. |
| `exceptions_report.py --dataset <path>` | Ranked safety/sensor exceptions + fatal error decode. |
| `power_health.py --dataset <path> [--around <frame> --window <s>]` | Voltage sag, current spike, CPU thermal throttle correlation. |
| `config_diff.py --a <path_or_toml> --b <path_or_toml>` | Semantic diff of consolidated configs; CRITICAL flag on transforms/pid_gains/safety. |
| `config_impact.py --dataset <path> --module <name>` | Which configs affect a given module + current values. |
| `read_lidar.py --dataset <path> --frame-id <N> --out <png\|npy\|pcd>` | Render/export lidar frame. |
| `read_drivable.py --dataset <path> --frame-id <N> --out <png>` | Render drivable grid heatmap. |
| `read_camera.py --dataset <path> --frame-id <N> --cam front --type rgb\|depth --out <png>` | Extract camera frame. |
| `plot_track.py --dataset <path> [--highlight-frames ...] [--color-by mode\|speed]` | x/y trajectory with error markers. |
| `plot_control.py --dataset <path> --around <frame> --window <s>` | CTE / velocity / steering traces. |
| `fetch_robot.py --ip <ip> --list [--since <days>]` | List available runs on a robot. **Always use this first before transferring.** |
| `fetch_robot.py --ip <ip> --dataset <name> [--selective logs_only\|frame <range>\|full] [--dry-run]` | Rsync from robot. |
| `commit_check.py --dataset <path>` | Parse commit_id, compare to HEAD, list touched modules. |

Each script accepts `--json` for machine output. Default is concise human-readable text suitable for direct inclusion in your reasoning.

## Golden workflow

For a "why did this run fail?" question:

1. **Orient.** `inventory.py` then `events_timeline.py`. You now know vehicle, duration, commit, and the first-order sequence of what happened.
2. **Read relevant docs.** If the timeline implicates a subsystem you're unsure about (e.g. EKF, YELLI, MPC, orchestrator heartbeat), read the matching doc under `$MULE_ROOT/docs/` before hypothesizing.
3. **Consult memory.** Check `memory/known_issues.md` for matching symptoms.
4. **Hypothesize and pull targeted evidence.** Use `frame_map.py` to anchor a suspect event on a frame_id, then:
   - Log windows: `parse_logs.py --window <t0,t1> --level WARNING+`
   - Motion: `plot_control.py --around <frame> --window 5`
   - Perception: `read_drivable.py --frame-id <N>` and/or `read_lidar.py --frame-id <N>`
   - Power/thermal: `power_health.py --around <frame>`
   - Config-suspected: `config_diff.py --a <this_run> --b <baseline>` (ask user for the baseline)
5. **Visual confirmation when needed.** Prefer scripted plots. Request a user screenshot from the Streamlit visualizer only for modes that have no scripted equivalent (sanity, swept_path_view, payload_detection, obstacle_detection). When requesting: always specify the mode and exact `frame_id`. Example: _"Please open the visualizer, switch to **Swept Path View**, navigate to **frame_id=842**, and paste the screenshot."_
6. **Check code correlation.** If the dataset commit is far from HEAD, run `commit_check.py` and consider whether intervening changes matter.
7. **Synthesize.** Produce a compact summary: root cause (or best hypothesis), supporting evidence, recommended fix. Structure per `templates/analysis_report.md`.
8. **Update memory (only after user confirms).** If a new pattern + fix emerges, append a section to `memory/known_issues.md`.

## For "summarize this run"

Just steps 1 + `summary_stats.py`. Produce a narrative: start mode → mode transitions → distance → notable events → end state.

## For "compare these two runs"

Run both through `inventory.py` + `events_timeline.py` + `summary_stats.py`, then `config_diff.py`. Highlight CRITICAL config changes first.

## Remote robot analysis (SSH — through bastion or direct)

Datasets often live on a robot in the field rather than locally. Prefer **direct SSH analysis** (grep/python over SSH) over fetching when you only need a few files — it's faster and avoids unnecessary data transfer.

### SSH connectivity

The SSH config at `~/.ssh/config` defines known hosts. The standard pattern:

```
# Jump through bastion for field robots
ssh -o StrictHostKeyChecking=no -J bastion ati@<robot-ip> "command"

# Direct SSH for robots on the same network
ssh ati@<robot-ip> "command"
```

**First connection to a new robot IP** will add it to `known_hosts`. If host key verification fails on the first try, re-run with `-o StrictHostKeyChecking=no` — after that the key is cached and subsequent commands work normally.

### Robot dataset location

Datasets on robots live at:
```
/opt/ati/data/<Weekday>/<dataset-folder-name>/
```
Example: `/opt/ati/data/Tue/2026-09-08-17-35-39-lifter500v2-04-HUL-Pondicherry-Pondicherry-fleet/`

### Dataset directory layout — what's where

```
<dataset>/
  ├── mule.log            ← orchestrator + all Python modules
  ├── mule_drivers.log    ← CAN drivers, lidar, camera drivers (C++ glog + Python)
  ├── mule_comms.log      ← ZMQ/comms layer
  ├── orchestrator.log    ← orchestrator-only
  ├── netra.log           ← vision/detection
  ├── info.txt            ← vehicle id, commit, run timing, distance
  ├── consolidated.toml   ← full merged config for this run
  ├── summary.csv         ← per-frame summary (mode, speed, pose, …)
  ├── motor_can_debug.csv ← motor controller CAN data (frame-aligned)
  ├── imu.csv, bias_free_gyro.csv, drive.csv, low_level_control.csv …
  └── debug/              ← higher-frequency / diagnostic CSVs
        ├── can_send.csv        ← every frame written to CAN socket
        ├── can_recv.csv        ← every frame read from CAN socket
        ├── can_health.csv      ← CAN error counters (bus_off, tx_errors, …)
        ├── can_battery_recv.csv
        ├── sensor_exceptions.csv
        ├── procperf.csv        ← per-process CPU/mem/fd (time,pid,cpu_user,…)
        ├── procnames.csv       ← pid→cmdline map for procperf
        ├── stoppages.csv
        ├── control_status.csv
        └── … (livox-index, drivable_debug, epo_full, yelli, …)
```

**`can_send.csv` and `can_recv.csv` are under `debug/`**, not the dataset root — a common mistake.

### Remote analysis workflow

**Step 1 — Orient cheaply over SSH (no transfer needed):**
```bash
# List dataset contents
ssh -J bastion ati@<ip> "ls -lh /opt/ati/data/<Day>/<dataset>/"
ssh -J bastion ati@<ip> "ls -lh /opt/ati/data/<Day>/<dataset>/debug/"

# Read info.txt, tail logs
ssh -J bastion ati@<ip> "cat /opt/ati/data/<Day>/<dataset>/info.txt"
ssh -J bastion ati@<ip> "grep -n 'ErrorKey\|FATAL\|error writing' /opt/ati/data/<Day>/<dataset>/mule_drivers.log | tail -30"
```

**Step 2 — Targeted log grep over SSH:**
```bash
# Search for specific errors in a time window
ssh -J bastion ati@<ip> "grep '18:2[45]' /opt/ati/data/<Day>/<dataset>/mule_drivers.log | grep -i 'error\|warn\|fail'"

# Pipe a remote CSV through python for analysis (handles NUL bytes)
ssh -J bastion ati@<ip> "python3 << 'EOF'
with open('/opt/ati/data/<Day>/<dataset>/debug/can_recv.csv', 'rb') as f:
    data = f.read().replace(b'\x00', b'').decode('utf-8', errors='replace')
lines = data.strip().split('\n')
print('rows:', len(lines)-1)
print('header:', lines[0])
print('last 3:', lines[-3:])
EOF"
```

**Step 3 — Check system logs on the robot for hardware events:**

These persist across runs (but NOT across reboots):
```bash
# kern.log survives ~1 week of rotation — has kernel CAN/USB/ethernet events
sudo grep -a 'Sep  8 18:2[456]' /var/log/kern.log

# syslog.1 covers yesterday / recent days
sudo grep -a 'Sep  8 18:2[456]' /var/log/syslog.1 | grep -v 'ati\|python\|mule'
```

Key patterns to look for in kern.log:
- `mttcan.*can0: Acknowledgement Error Detected` → CAN ACK errors (bus devices not responding)
- `mttcan.*entered error warning/passive state` → CAN error counter escalation
- `r8168: eth0: link down` / `eth1: link down` → ethernet link loss (kills Livox)
- `xhci_hcd.*disconnect` → USB disconnect
- `usb.*reset` → USB device reset

**If kern.log shows CAN ACK errors + ethernet link-down at the same timestamp → power event or shared connector failure.**

**Step 4 — Fetch only if scripts or sensor data are needed:**

```bash
# Rsync through bastion — logs/CSVs only (no lidar/camera)
DATASET="<dataset-folder-name>"
LOCAL="/tmp/dataset-scratch/${DATASET}"
mkdir -p "$LOCAL"
rsync -az -e "ssh -o StrictHostKeyChecking=no -J bastion" \
  "ati@<ip>:/opt/ati/data/<Day>/${DATASET}/" "$LOCAL/" \
  --include="*.csv" --include="*.log" --include="*.toml" \
  --include="*.json" --include="*.txt" --include="*/" \
  --exclude="lidar*" --exclude="camera*" --exclude="drivable*" \
  --exclude="*.pb" --exclude="*.zst" --exclude="*.bag" --exclude="*.mp4" --exclude="*.pbz"
```

Direct SSH (no bastion):
```bash
rsync -az ati@<ip>:/opt/ati/data/<Day>/${DATASET}/ "$LOCAL/" \
  --include="*.csv" --include="*.log" --include="*.toml" \
  --include="*.json" --include="*.txt" --include="*/" \
  --exclude="lidar*" --exclude="*.pbz" --exclude="*.mp4"
```

### CSV NUL-byte handling

Many robot CSVs contain NUL bytes (incomplete writes at shutdown) and will fail with `csv.Error: line contains NUL`. Always open in binary mode and strip:

```python
with open(path, 'rb') as f:
    data = f.read().replace(b'\x00', b'').decode('utf-8', errors='replace')
import io, csv
rows = list(csv.DictReader(io.StringIO(data)))
```

### procperf analysis tips

`debug/procperf.csv` has columns: `time, pid, cpu_user, cpu_sys, cpu_cuser, cpu_csys, cpu_iowait, mem_vms, mem_rss, mem_shared, mem_data, mem_text, threads, fds, ctxv, ctxi`

- CPU values are per-process percentages summed over the sample interval — total across all processes can exceed 100% on a multi-core board.
- Cross-reference pids with `debug/procnames.csv` (`time, pid, cmdline`). **Watch out**: the short name derived from `cmdline.split('/')[-1].split('-')[0]` can be misleading — e.g. `record_sensors.py --folder /data/Tue/2026-09-08-...` gets short name `2026` because the last `/`-segment is the dataset folder path argument.
- A CPU spike at the moment of failure is typically a consequence (error handlers firing), not a cause. Look at the 60–90s window *before* the failure for trends.

## For robot fetches

Prefer **direct SSH analysis** (see "Remote robot analysis" above) over fetching when you only need logs and CSVs — the rsync commands in that section are faster than `fetch_robot.py` for targeted greps.

Use `fetch_robot.py` when you need to run the local analyzer scripts against the dataset:

1. **Always preview first:** `fetch_robot.py --ip <ip> --list --since 7`. Show the user the candidates.
2. Pick `--selective logs_only` first — logs + CSVs triage 80% of issues at <10 MB.
3. Only escalate to `--selective frame <range>` or `--selective full` when sensor data is actually needed.
4. If the robot is behind bastion, use the rsync command from "Remote robot analysis" directly — `fetch_robot.py` may not handle jump hosts.

## Screenshot protocol

When a scripted plot doesn't capture what you need:

- Tell the user: the exact visualizer mode, the exact `frame_id`, and what you expect to see / confirm.
- The visualizer lives at `$MULE_ROOT/ati/tools/visualizer/visualizer.py`; the user launches it via `runvis.sh` or `streamlit run visualizer.py` with `ATI_CONFIG` pointed at the dataset's `consolidated.toml`.
- Modes available: Body mask, Camera, Combined View, Control View, Swept Path View, CSV Viewer, Display Sensor FOV, Lidar, Lidar Data Processor, Low control View, Obstacle detection, Payload Detection, Perf, Sanity Check, Status, Timeline, Time Slice Data.

## Memory update rules

Append to `memory/known_issues.md` only after:
- user confirms the diagnosis, **or**
- a fix has been validated on a subsequent run.

Never overwrite existing entries; only add. If a prior entry was wrong, add a correction block dated below it.

## References

- `references/dataset_schema.md` — every file in a dataset, its columns, units.
- `references/log_format.md` — log line grammar and which module emits which log.
- `references/config_impact_map.md` — config group → affected module map.
- `references/error_codes.md` — parsed taxonomy from `ati/std_configs/fatal_errors/mule_fatal_errors.json`.
