# Mule dataset schema

A Mule dataset is one folder per run. Root-level files describe the whole run; `debug/` holds per-frame sensor data.

Authoritative source: `$MULE_ROOT/ati/core/recorders/record_sensors.py` (lines 133–204, 901–931, 1639–2070).

## Root-level files

| File | Format | Purpose |
| --- | --- | --- |
| `info.txt` | key:value | vehicle_type, board_type, software_tag, commit_id, commit_date, run_id, start/end time, distance_m, mode, transition_reason |
| `map_info.txt` | key:value | ATI_MAP path + map metadata |
| `config.toml` | TOML | user/fleet config as it existed at run start |
| `consolidated.toml` | TOML | fully-resolved config (parents merged); **use this for runtime params** |
| `allconfig.txt` | text | flattened fqn key=value dump (diffable) |
| `summary.csv` | CSV | per-lidar-frame pose + mode (see columns below) |
| `frames.csv` | CSV | `time, frame_id` — primary timestamp↔frame_id table |
| `waypoints.json` | JSON | planned route waypoints |
| `grid_map_attributes.json` | JSON | grid/map constants |
| `mule.log` | text | primary application log (control, perception, recorder) |
| `mule_drivers.log` | text | driver containers (motors, lidar, camera, powerboard) |
| `mule_comms.log` | text | fleet communications |
| `orchestrator.log` | text | orchestrator/process-group lifecycle |
| `mule_epo.log` | text | EPO (emergency power off) controller |
| `netra.log` | text | netra / auxiliary services |
| `*.csv` (bias_free_gyro, drive, hall_sensor, hub_currents, imu, low_level_control, motor_can_debug, powerboard, steer_currents, system) | CSV | raw sensor streams at root |

## summary.csv columns

| Column | Type | Description |
| --- | --- | --- |
| `frame_id` | int | Lidar frame index (primary key) |
| `time` | float | Unix timestamp (sec) |
| `x, y` | float | Position (m) |
| `theta` | float | Heading (rad) |
| `mode` | str | Orchestrator mode (idle, core, manual, fleet, error…) |
| `station_reached` | bool | True on the frame a station was reached (resets) |
| `v` | float | Linear velocity (m/s) |
| `w` | float | Angular velocity (rad/s) |
| `time_dr` | float | Dead-reckoning time estimate |

## frames.csv columns

`time, frame_id` — one row per lidar frame. Use this as the canonical timestamp↔frame_id bridge.

## debug/ files

| File | Format | Reader |
| --- | --- | --- |
| `lidar-{N}.smallz` | Zstd-compressed protobuf (Ouster) | `ati.tools.reader.lidar_pb.LidarSmallPb` |
| `lidar-index.csv` | CSV `frame_id,file_num,file_offset` | — |
| `lidar-{N}.pb` | raw protobuf | `ati.tools.reader.lidar_pb.GenericPb` |
| `lidar-extra-{N}.pbz` | Zstd protobuf (intensity, reflectivity) | `ati.tools.reader.lidar_pb.LidarExtraPb` |
| `drivable.pbz` | Zstd protobuf | `ati.tools.reader.drivable_reader.DrivableDataReader` |
| `drivable_index.csv` | CSV | — |
| `drivable_debug.csv` | CSV | drivable algorithm debug |
| `monocular_depth_0.pb` | protobuf | monocular depth frames |
| `monocular_depth_index.csv` | CSV | — |
| `drive_policy.pb` + `drive_policy_index.csv` | protobuf | policy outputs |
| `objects_0.pb` + `objects_index.csv` | protobuf | object-tracker outputs |
| `cam_{id}0-0-NN.mp4` | H.265 MP4 | `ati.tools.reader.camera.Image_from_mp4` |
| `cam_{id}.csv` | CSV | per-camera frame timestamps |
| `depth_trunc_{id}-NN.mp4` | H.265 MP4 (GRAY8) | cv2 |
| `depth_trunc_vid_{id}.csv` | CSV | depth frame timestamps + scale |
| `ekf_odo.csv` | CSV | EKF pose output |
| `ekf_vw.csv` | CSV | EKF velocity output |
| `yelli.csv`, `yelli_odo.csv` | CSV | YELLI tracker output |
| `tracker.csv` | CSV | control tracker state |
| `mpc_costs.csv` | CSV | MPC cost components |
| `cand_path.csv`, `optimal_path.csv` | CSV | candidate & selected paths |
| `control_status.csv` | CSV | control module status |
| `wheel_control.csv` | CSV | wheel controller output |
| `safety_exceptions.csv` | CSV | safety subsystem exceptions |
| `sensor_exceptions.csv` | CSV | sensor stale/latency exceptions |
| `stoppages.csv` | CSV | stop events with reason |
| `status.csv` | CSV | orchestrator status ticks |
| `errors.csv` | CSV | fatal errors (if any): `timestamp,module,error_key` |
| `epo.csv`, `epo_full.csv` | CSV | EPO device state |
| `peripherals.csv` | CSV | IO/peripheral states |
| `policy.csv`, `policy_data_age.csv` | CSV | decision policy tracking |
| `route_types.csv` | CSV | route type per segment |
| `tag_*.csv` | CSV | fiducial-tag detections/poses |
| `perf.csv` | CSV | module perf (CPU, cycle times) |
| `trolley.csv`, `hitch_pose.csv` | CSV | payload attachment state |
| `nmea.csv`, `gps_odo.csv` | CSV | GPS (if equipped) |
| `trip_log.csv` | CSV | trip-level events |
| `camera_params.json` | JSON | camera intrinsics/extrinsics |
| `bbox2d.csv` | CSV | 2D bbox detections |
| `mule_mask/` | dir | per-sensor body masks (`body_mask.npy` + `extra_info.json`) |
