# Known issues — Mule dataset analyzer memory

Append-only knowledge base. The LLM consults this file early in a run
(step 3 of the Golden Workflow) to match observed symptoms against prior
incidents + validated fixes.

**Update rules** — only add a new section after:
- the user confirms the diagnosis, or
- a fix has been validated on a follow-up run.

Never overwrite existing entries. If a prior entry turns out to be wrong,
add a dated "Correction:" block below it.

Each entry follows this structure:

```
## [<SHORT_TAG>] <One-line title>

- Symptoms: what you'll see in logs / csvs / plots
- Detection: regex or script output that reliably matches
- Configs implicated: <fqn keys>
- Fix: <what worked>
- Validated on: <run folder> — commit <hash>
- Last seen: YYYY-MM-DD
```

---

## [RUNAWAY_MONITOR] Runaway monitor fatal — EKF velocity diverges from command

- Symptoms:
  - `events_timeline` shows `sensor_exc: runaway: ekf velocity : <N> score :<N>, v_ref : <N>` repeating, then a `log_fatal: ErrorKey:runaway_monitor_error`.
  - `orchestrator.log` has glog `F` lines from `yellimonitor_utils.cpp`.
  - Process group ends with `runaway_monitor ended with return code: -6`.
- Detection: grep `ErrorKey:runaway_monitor_error` in mule.log/orchestrator.log, or check that sensor_exceptions.csv has entries with `msg` starting with `runaway:`.
- Configs implicated: `slam.yelli.*` (especially velocity-estimation thresholds), `ekf.measurement_types`, `ekf.P_sigma`, wheel-encoder configs under `drivers.*`.
- Likely causes:
  - Wheel encoders publishing stale data (watch `sensor_exc: device: ... has not published data` — if correlated, start there).
  - EKF diverging from wheel-odometry ground truth (check `plot_control` CTE in the seconds before the fatal).
  - Mechanical issue: slipping wheels, miscalibrated wheelbase.
- Fix (not yet validated in this memory): TBD — most commonly encoder-driver restart or `vehicle.parameters.*` calibration.
- Last seen: 2026-04-09 (run `2026-04-09-15-09-46-mecha-validation-blr-hq-manual`).

## [STALE_SENSOR_STARTUP] "device: X has not published data" on startup

- Symptoms: `sensor_exc: device: lidar has not published data in <N> s.` and/or the same for `camera_front`, appearing at T+0 with high count.
- Detection: In `events_timeline`, `sensor_exc` with signature `device: <name> has not published data in <N> s.` occurring at `t_plus_s: 0.0`.
- Benign if: the exceptions stop by the time the first `mode_change` happens (usually ~30–45s in). This is the orchestrator waiting for drivers to come up.
- Malignant if: exceptions persist past the first mode transition, or if the driver never reaches a ready state (no corresponding driver log line like `realsense device: ... is on firmware_version: ...`).
- Fix if malignant: inspect `mule_drivers.log` near T+0 for the driver that never started.
- Last seen: 2026-04-06 (run `...-close-to-wall-no-worky`).

## [DOCKING_DIST_THRESH] Docking fails when `station_dist_thresh` is too large

- Symptoms: vehicle stops well short of the station (x-y delta on arrival > 30 cm). No fatal error, but the station_reached flag never fires or fires at wrong pose.
- Detection: `config_diff.py` between a "works" run and a "no-worky" run highlights `control.common.station_dist_thresh` as CRITICAL.
- Configs implicated: `control.common.station_dist_thresh`.
- Fix (validated): reduce the threshold to the value that works. Example: 0.3 (works) vs 0.5 (no-worky) on `giga` hall1.
- Validated on: `/home/dhruvpotdar/adata/2026-04-06-14-42-30-giga-ati-hall1-hall1-fleet-close-to-wall-works`.
- Last seen: 2026-04-06.

## [CAN_TX_FAILURE_ACK_ERROR] can_tx_failure caused by CAN ACK error storm → error passive → ENOBUFS

- Symptoms:
  - `mule_drivers.log` has `ErrorKey:can_tx_failure { "can_tx_timeout": 0.3, "latency": 0.308... }` from `can_native.cpp`.
  - Preceded by `error writing to can socket: No buffer space available` (errno 105) and rapid `Attempting to reinitialize can interface` (3× in <0.5s, all "Reinitialized successfully" but TX still fails).
  - `can_recv.csv` (in `debug/`) stops receiving messages 0.5–1s *before* the ENOBUFS — RX goes silent first.
  - `kern.log` (via `sudo grep -a` on robot) shows `mttcan c310000.mttcan can0: Acknowledgement Error Detected` + `entered error warning state` + `entered error passive state` at the exact same second as the ENOBUFS.
  - Livox lidar disconnects within ~0.26s of CAN RX stopping (`livox2.cpp: Livox <serial> didn't get data for 0.687 secs`), then `r8168: eth0: link down` in kern.log.
  - Fatal that gets propagated is often `lidar_disconnect` (wins the race), not `can_tx_failure`, even though CAN failed first. Check `mule_drivers.log` for both.
- Detection:
  - grep `can_tx_failure\|Acknowledgement Error\|error warning state\|error passive state` in `mule_drivers.log` + kern.log.
  - Check `debug/can_recv.csv`: count rows in final 5s vs normal 5s window — a sudden drop to 0 confirms CAN bus went silent.
  - Check `debug/can_health.csv`: if empty (headers only), CAN error counters were not logged and you must rely on kern.log.
- Root cause pattern: CAN bus devices stopped ACKing frames (lost power or CAN physical layer disconnected). The mttcan controller's TEC escalated to error-passive, the kernel TX ring filled (ENOBUFS), can_native failed. Simultaneous ethernet link-down indicates a shared power rail or physical event.
- Configs implicated: `can_tx_timeout` threshold in can_native (default 0.3s — very tight; a 0.5–1.0s value would give more recovery time for transient events).
- Investigation steps:
  1. `sudo grep -a '<date> <time±1min>' /var/log/kern.log` on the robot — look for `mttcan Acknowledgement Error` and `r8168 eth link down`.
  2. Check `debug/can_battery_recv.csv` — if empty for the whole run, a CAN node was missing from startup (indicates pre-existing bus health issue).
  3. Check `debug/can_recv.csv` last-5s CAN IDs vs a normal window — disappearing IDs show which devices went offline first.
  4. Check `debug/procperf.csv` 60–90s before failure — if CPU was flat, software is not the cause.
  5. Physical inspection: 24V rail/fuses to motor controllers, CAN connector/harness, ethernet switch power.
- Fix: Hardware — reseat CAN connectors, verify power rail stability, fix any missing/dead CAN nodes (e.g. desynced battery BMS). Software mitigation: increase `can_tx_timeout` and enable `can_health.csv` logging.
- Note: `kern.log` survives runs but NOT reboots. If robot was rebooted after the incident, kern.log is gone — no recovery. Enable `Storage=persistent` in `/etc/systemd/journald.conf` or add a post-run `dmesg > <dataset>/dmesg.log` hook.
- Validated on: `2026-09-08-17-35-39-lifter500v2-04-HUL-Pondicherry-Pondicherry-fleet` — commit f156a2c8d4fe110d62c058b416e00a4cc2fb914d
- Last seen: 2026-09-08.
