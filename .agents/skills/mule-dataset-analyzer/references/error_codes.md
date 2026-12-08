# Mule fatal error taxonomy

Auto-extracted from `ati/std_configs/fatal_errors/mule_fatal_errors.json` (63 entries).

Error codes have format: `{type}-{vehicle}-{classification}{module_code}-{sub_module_code}{description_code}` (see `ati/utils/handle_errors.py`).

| key | module / sub_module | message | relevant data |
| --- | --- | --- | --- |
| `CAN_port_closed` | drivers / can_drivers | CAN port closed unexpectedly | mule.log, mule_drivers.log, can_send.csv, can_recv.csv |
| `MCU_ERROR` | drivers / can_drivers | MCU Error detected | mule.log, mule_drivers.log, can_send.csv, can_recv.csv |
| `MCU_FAULT_THRESHOLD_EXCEEDED` | drivers / can_drivers | MCU Fault reset threshold exceeded | mule.log, mule_drivers.log, can_send.csv, can_recv.csv |
| `cam_not_found` | devices / realsense driver | Exiting as no Realsense device detected | mule.log, yelli_odo.csv, consolidated.toml, allconfig.txt |
| `camera_disconnect` | devices / realsense driver | Camera USB connection disconnect | mule.log, yelli_odo.csv, consolidated.toml, allconfig.txt, mule_drivers.log |
| `can_hall_sensor` | drivers / can_drivers | can_hall_sensor disconnected | mule.log, mule_comms.log |
| `can_latency` | drivers / can_drivers | can msgs latency too high | mule.log, mule_comms.log |
| `can_palletmover_endstop` | drivers / can_drivers | can_palletmover_endstop hit | mule.log, mule_comms.log |
| `can_roboteq` | drivers / can_drivers | can_driver_roboteq disconnected | mule.log, mule_comms.log |
| `consecutive_post_process` | control / v2_wps_router | Consecutive post_process actions in route | mule.log, waypoints.json, yelli_odo.csv, consolidated.toml, allconfig.txt |
| `delfino_disconnect` | devices / delfino driver | Delfino serial connection disconnected | mule.log, yelli_odo.csv, consolidated.toml, allconfig.txt, mule_drivers.log |
| `device_monitor` | drivers / devices | Device disconnected | mule.log |
| `ekf_pose_diverged` | slam / yelli | EKF pose diverged from yelli | mule.log, tracker.csv, trip_log.csv, low_level_control.csv, drive.csv ... |
| `generic_error` | generic_error / generic_error | generic_error | mule.log, mule_comms.log, allconfig.txt |
| `graph_object_json_mismatch` | control / dynamic_router | Graph object json mismatch | mule.log, mule_comms.log, consolidated.toml |
| `graph_object_v5_not_found` | control / dynamic_router | Graph object v5 not found | mule.log, consolidated.toml, allconfig.txt |
| `gstreamer_pipeline` | record_sensors / record_sensors | Unable to create gstreamer pipeline | mule.log, yelli_odo.csv, consolidated.toml, allconfig.txt |
| `high_cte_te` | control / tracker | Experiencing high CTE/theta error | camera, drivable, lidar, mule.log, tracker.csv ... |
| `imprecise_docking` | control / planner | Too much error while docking higher than theshold. | mule.log |
| `indicator_config_error` | drivers / indicators | Incorrect colour configuration | consolidated.toml, allconfig.txt |
| `indicators_error` | devices / neo_pixel_indicators | Receive thread died | mule.log, yelli_odo.csv, consolidated.toml, allconfig.txt |
| `initialization_error` | perception / drivable_region | Initialization error | mule.log, yelli_odo.csv, consolidated.toml, allconfig.txt |
| `invalid_edge_length` | control / dynamic_router | Edge length is less than 2 * MIN_TURN_RAD | mule.log, graph_object.json, grid_map_attributes.json, consolidated.toml, allconfig.txt |
| `invalid_initial_pose` | slam / yelli | Initial pose is invalid | mule.log, tracker.csv, trip_log.csv, low_level_control.csv, drive.csv ... |
| `invalid_lateral_offset` | control / planner | Invalid Lateral Offset | mule.log |
| `invalid_unpark_park_routes` | control / dynamic_router | Invalid unpark and park routes | mule.log, graph_object.json, grid_map_attributes.json, consolidated.toml, allconfig.txt |
| `invalid_v_min_or_v_max` | control / planner | Invalid v_min or v_max, both should be greater than 0.1 and v_max>v_min | mule.log |
| `lidar_blocked_sectors` | perception / drivable_region | Missing sectors in lidar | lidar, mule.log, trip_log.csv, low_level_control.csv, yelli_odo.csv ... |
| `lidar_callback` | perception / drivable_region | Exception in lidar_callback | mule.log, yelli_odo.csv, consolidated.toml, allconfig.txt |
| `lidar_disconnect` | devices / lidar driver | Lidar USB/ethernet connection disconnect | mule.log, yelli_odo.csv, consolidated.toml, allconfig.txt, mule_drivers.log |
| `lidar_missing_sectors` | slam / yelli | Continuously missing sectors in lidar above missing sector threshold. | lidar, mule.log, trip_log.csv, low_level_control.csv, yelli_odo.csv ... |
| `lifter_actuator_error` | lifter_actuator / lifter_actuator | lifter_actuator_error | mule.log, lifter_actuator.csv |
| `livox_lidars_not_found` | drivers / livox | Livox lidars not found | mule.log, mule_drivers.log, consolidated.toml, allconfig.txt |
| `map_not_found` | orchestrator / orchestrator | map folder not found | mule.log, mule_comms.log, yelli_odo.csv, consolidated.toml, allconfig.txt |
| `max_current` | devices / powerboard | max. current limit exceeded | mule.log, tracker.csv, low_level_control.csv, wheel_control.csv, powerboard.csv ... |
| `multiple_post_process` | control / v2_wps_router | Multiple post_process actions in route (deprecated - use consecutive_post_process) | mule.log, waypoints.json, yelli_odo.csv, consolidated.toml, allconfig.txt |
| `nan_cte` | control / regulator | Got a NaN in _calc_cte! Check waypoints file and tracker logs | camera, drivable, mule.log, tracker.csv, trip_log.csv ... |
| `not_close_to_station` | control / v2_wps_routes_solver | Cannot generate v2_wps route, current pose not close to any station | mule.log, mule_comms.log, tracker.csv, trip_log.csv, low_level_control.csv ... |
| `payload_detection_timeout` | perception / payload_detection | Payload detection took too long | mule.log, payload_pose.csv |
| `payload_too_far` | control / planner | Payload is too far away from the station for docking | mule.log, payload_pose.csv |
| `play_gstreamer_pipeline` | record_sensors / record_sensors | Unable to play gstreamer pipeline | mule.log, yelli_odo.csv, consolidated.toml, allconfig.txt |
| `pose_callback` | perception / drivable_region | Exception in pose_callback | mule.log, yelli_odo.csv, consolidated.toml, allconfig.txt |
| `powerboard_disconnect` | drivers / devices | Powerboard disconnected | mule.log |
| `realsense_params_missing` | drivers / realsense_gstreamer | Realsense driver params missing in config file | mule.log, yelli_odo.csv, consolidated.toml, allconfig.txt |
| `record_sensors_bg` | core_recorder / core_recorder | record_sensors background thread died | mule.log, yelli_odo.csv, consolidated.toml, allconfig.txt |
| `recorder_pipeline` | devices / webcam_gstreamer | Unable to start playing pipeline | camera, mule.log, yelli_odo.csv, consolidated.toml, allconfig.txt |
| `recovery_failed` | control / v2_wps_routes_solver | new trip destination does not match last trip | mule.log, mule_comms.log, tracker.csv, trip_log.csv, low_level_control.csv ... |
| `restart_docker` | safety / system_monitor | Killing to restart docker | mule.log, mule_comms.log, tracker.csv, trip_log.csv, low_level_control.csv ... |
| `runaway_monitor_error` | control / runaway_monitor | TOO MANY EXCEPTION EVENTS are reported by the sensor | mule.log, tracker.csv, trip_log.csv, low_level_control.csv, drive.csv ... |
| `serial_port_connect` | devices / serial-port | Unable to connect to USB serial device | mule.log, yelli_odo.csv, consolidated.toml, allconfig.txt |
| `sez_edges_not_rectangle` | control / ez_policy | Edges of sez box do not form a rectangle | mule.log |
| `slow/stop_dist` | control / policy | invalid config, slow_dist lesser than stop_dist | mule.log, yelli_odo.csv, consolidated.toml, allconfig.txt |
| `unknown_lidar_params` | drivers / unity_bridge | Lidar data received before lidar parameters | mule.log, yelli_odo.csv, consolidated.toml, allconfig.txt |
| `unknown_route_solver` | control / route_solvers_factory | Unknown routing application | mule.log, trip_log.csv, consolidated.toml, allconfig.txt |
| `unknown_routing_app` | control / cx_factory | Unknown routing application | mule.log, trip_log.csv, yelli_odo.csv, consolidated.toml, allconfig.txt |
| `unknown_sherpa_app` | control / trip_status_factory | Unknown sherpa application | mule.log, yelli_odo.csv, consolidated.toml, allconfig.txt |
| `unknown_slam_regime` | control / regimes | Slam regime not found | mule.log, yelli_odo.csv, consolidated.toml, allconfig.txt |
| `unordered_polygon_edges` | control / ez_policy | Polygon edges are unordered | mule.log |
| `usb-reset` | scripts / generic_wrapper | USB hub reset, restarting docker | mule.log, yelli_odo.csv, consolidated.toml, allconfig.txt |
| `vehicle_force_shutdown` | drivers / can_drivers | vehicle shutdown unexpectedly. In backup power mode | mule.log, mule_comms.log |
| `vehicle_hood_open` | drivers / can_drivers | Vehicle hood is open, stopping for safety | mule.log, mule_drivers.log |
| `wheel_calibration_lost` | drivers / can_drivers | Calibration lost | mule.log, mule_drivers.log |
| `yelli_search` | slam / yelli | Search space not defined | mule.log, yelli_odo.csv, consolidated.toml, allconfig.txt |
