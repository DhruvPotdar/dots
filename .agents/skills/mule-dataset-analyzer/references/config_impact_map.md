# Config group → affected module map

`consolidated.toml` flattens the parent chain. Keys are fully qualified (e.g. `slam.yelli.min_points`). This map lets you go from a symptom to the config groups worth inspecting, and vice versa.

Authoritative sources: `$MULE_ROOT/docs/configs/`, `$MULE_ROOT/ati/std_configs/`, and the individual module docs under `$MULE_ROOT/docs/` (controls, slam, perception, drivers, orchestrator, comms).

## By symptom

| Symptom | Config groups to inspect |
| --- | --- |
| Vehicle goes off-track / high CTE | `slam.yelli.*`, `ekf.*`, `control.mpc.*`, `control.regulator.*`, `transforms.lidar`, `control.waypoint_tolerances.*` |
| Sluggish or jerky motion | `control.mpc.*`, `drivers.delfino.*`, `control.regulator.kp/ki/kd`, `control.max_v`, `control.max_w`, `control.limits.*` |
| Vehicle refuses to start a trip | `control.route_application`, `control.sherpa_application`, `control.use_precomputed_routes`, `fleet.*` |
| Wrong drivable area / phantom obstacles | `perception.drivable.*`, `3d_bbs.*`, `perception.grid_resolution`, `transforms.camera`, `transforms.lidar` |
| Sensor exceptions / stale data | `exceptions.*`, `drivers.lidar.*`, `drivers.camera.*`, `drivers.powerboard.*`, latency thresholds under `device_monitor.*` |
| Emergency stop / EPO triggered | `epo.*`, `drivers.powerboard.*`, `exceptions.motors`, safety-related keys |
| Incorrect starting pose | `slam.yelli.initial_pose`, `[vehicle]` section, `ekf.initial.*` |
| Comms flapping / fleet-manager 400s | `fleet.ip`, `fleet.port`, `fleet.api_key`, `fleet.version_compatibility` |
| Wrong lidar type detected | `drivers.lidar.type`, `drivers.lidar.serial`, `drivers.lidar.livox.*`, `drivers.lidar.ouster.*` |
| Recorder disk/space issues | `recorder.*`, `recorder.base_dir` (default `/opt/ati/data`) |

## By module

| Module (from docs/) | Governing config groups |
| --- | --- |
| `control/` — MPC + regulator + tracker | `control.*`, `transforms.*`, `control.waypoint_tolerances.*`, `control.mpc.*`, `control.regulator.*` |
| `slam/yelli` | `slam.yelli.*`, `transforms.lidar`, `yelli.*` |
| `slam/ekf` | `ekf.*`, `ekf.measurement_types`, `ekf.P_sigma`, `ekf.max_delay`, `ekf.motion_type` |
| `perception/drivable` | `perception.drivable.*`, `3d_bbs.*`, `perception.grid_resolution`, `transforms.lidar`, `transforms.camera` |
| `perception/tracker` | `perception.tracker.*`, `drivers.camera.*` |
| `orchestrator/` | `orchestrator.*`, `exceptions.*`, all `[process_group]` configs |
| `drivers/delfino` | `drivers.delfino.*`, `control.limits.*` |
| `drivers/camera` | `drivers.camera.*`, `drivers.use_gstreamer`, `transforms.camera` |
| `drivers/lidar` | `drivers.lidar.*`, `transforms.lidar` |
| `drivers/indicators` | `drivers.indicators.*` |
| `drivers/epo` | `epo.*`, `drivers.powerboard.*` |
| `comms/` | `fleet.*`, `comms.*` |
| `recorders/` | `recorder.*` |

## "Always-check" keys when a run goes wrong

These keys have high blast radius; always glance at them when diffing runs:

- `[vehicle]` — vehicle type, board type, wheelbase, rear_axle_offset
- `[transforms]` — lidar, camera, yelli, hitch
- `[safety]` / `[exceptions]`
- `[control.limits]` — max velocities, accelerations
- `[fleet]` — customer/location/site (wrong → wrong map loaded)

## Heuristics for `config_diff.py` CRITICAL tagging

See `scripts/regex_patterns.py:CRITICAL_CONFIG_PATTERNS`. CRITICAL any key matching:
`transforms.*`, `*pid_gains*`, `*.kp`/`.ki`/`.kd`, `safety.*`, `exceptions.*`, any `*limit*`, any `*threshold*`, any `*calibration*`, `wheelbase|track_width|rear_axle`.

Everything else → `INFO` severity. Sort CRITICAL first in diff output.
