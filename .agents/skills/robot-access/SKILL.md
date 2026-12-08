---
name: robot-access
description: Read-mostly SSH access to ATI robots — status, deployed commit, live config, code inside the running containers, the live run directory (/opt/ati/run), historical datasets (/opt/ati/data), and mulectl. Use for "check on <robot>", "what's the robot's config/commit", "tail logs on <robot>", "is <robot> stuck in error", "what's in this dataset on the robot", "run mulectl on <robot>".
---

# Robot Access

A robotics developer's field robots run Docker containers reachable over SSH. This skill wraps
that access into one script — `scripts/robot` — instead of hand-rolling `ssh`/`docker exec`
one-liners each time. It does **not** touch `~/.ssh/config`; host aliases already defined there
(e.g. `giga`, `lifter500v2-06`, `sigma`) are used as-is.

## Core principles

1. **Read-only by default.** Every subcommand except `mulectl` with a mutating verb (`switch`,
   `stop`, `reset-pose`, `reset-totes`, `camera` enable/disable, `reload-config`) is inspection-only.
   Mutating `mulectl` calls are refused unless `ROBOT_ALLOW_MUTATE=1` is set — treat that as "the
   user has explicitly confirmed this specific command", never set it preemptively.
2. **Direct SSH first, bastion only on failure.** The script tries a direct connection to the host
   alias; only if that fails with a network-level error (no route, refused, timeout) does it retry
   through `-J bastion`. Auth/host-key failures are reported, not silently retried. Force the jump
   with `-J` or `ROBOT_VIA_BASTION=1` if you already know the robot is off-network.
3. **Cheapest signal first.** `status` → `run` / `logs` → `dataset`/`get` only if you need sensor
   data that isn't in a log or CSV. Don't `get` a whole dataset when `logs`/`dataset` answers the
   question.
4. **The deployed commit is not local HEAD.** Always check `commit` before reasoning about "what
   the code on the robot does" — it can be tens or hundreds of commits behind `$MULE_ROOT`.
5. **`/opt/ati/run` is the live run; `/opt/ati/data/<Day>/<name>` is history.** A run only moves
   from `run/` into `data/` once it ends. If the robot is mid-run, only `run` and `logs`/`watch` see
   current data — `dataset`/`datasets` won't show it yet.

## Environment

- Script: `scripts/robot`, no dependencies beyond `ssh`, `rsync`-free `tar`-over-ssh for `get`, and
  standard robot-side tools (`docker`, `find`, `grep`, `awk`, `du`). Nothing to install locally.
- `MULE_ROOT` env var (default `~/mule`) is used by `commit`/`diff` to compare against the local
  repo. Override it if the checked-out repo lives elsewhere.
- Every robot mounts the same layout: `/app` inside each container is the deployed code,
  `/opt/ati/config/config.toml` is the vehicle's config (with a `parent = "..."` pointing at the
  std_config it overrides), `/opt/ati/run` is the live run's logs/CSVs/`consolidated.toml`
  (merged config actually in effect), and `/opt/ati/data/<Weekday>/<run-folder>` holds finished
  runs (same layout `mule-dataset-analyzer`'s scripts expect).
- `mulectl` on the robot is a shell alias for `docker exec -it mule mulectl` (see `~/.bashrc` on
  any robot) — the script calls it non-interactively (`docker exec mule mulectl ...`) instead.

## Commands (`scripts/robot <host> <cmd> [args]`)

| Command | Purpose |
| --- | --- |
| `status` | Hostname/uptime/disk, all containers + status, each container's `GIT_COMMIT`, newest files in `/opt/ati/run`. **Start here.** |
| `commit` | `GIT_COMMIT` per container vs. local `$MULE_ROOT` HEAD (commits each side has that the other doesn't). |
| `config [-m] [REGEX]` | Robot's `config.toml` (overrides only), or `-m` for the live run's merged `consolidated.toml`. Optional regex filters by key, grouped under its `[section]`. |
| `code <container> <path>` | `ls` a dir or `cat` a file under `/app` inside a container — read the code that's actually running. |
| `diff <container> <path>` | Diff deployed `/app/<path>` in a container against `$MULE_ROOT/<path>` locally. |
| `run` | Listing of the live `/opt/ati/run` + tail of `runs.csv` (mode transitions) / `errors.csv`. |
| `logs [file] [-n N] [-g RE] [-f]` | Read/tail/follow a log under `/opt/ati/run` (default `mule.log`; globs like `'*.log'` work). |
| `watch [RE]` | Follow all `/opt/ati/run/*.log` filtered to `RE` (default: errors/tracebacks). Blocks until killed — use for a bounded window, e.g. `timeout 30 scripts/robot <host> watch`. |
| `datasets [DAYS]` | List finished datasets under `/opt/ati/data` modified in the last `DAYS` (default 7). |
| `dataset <name>` | Locate a finished dataset by folder name; print `info.txt` + listing. |
| `get <src> <local_dir>` | Copy a file/dir off the robot. `src` is `/host/path` or `container:/path`. |
| `mulectl [args]` | Run `mulectl` inside the `mule` container (default `status`). Read-only subset listed below; anything else needs `ROBOT_ALLOW_MUTATE=1`. |
| `sh <cmd...>` | Arbitrary command on the robot host (outside any container). |
| `exec <container> <cmd...>` | Arbitrary command inside a container, cwd `/app`. |

`mulectl` read-only subset (no confirmation needed): `status`, `runs [--n N]`, `errors [--n N]`,
`recovery [--n N] [--date ...]`, `preflight [--json] [--strict]`, `ps4-key`, `camera --operation
get_status`, `yelli` (auto-stopped after `${YELLI_SECS:-5}`s since it streams forever). Everything
else (`switch`, `stop`, `reset-pose`, `reset-totes`, `reload-config`, `camera` enable/disable,
`live-data`) mutates robot state or blocks — refused without `ROBOT_ALLOW_MUTATE=1`.

## Workflows

**"Is `<robot>` OK right now?"**
```
scripts/robot <host> status
scripts/robot <host> mulectl status      # orchestrator state, current run_folder, map
scripts/robot <host> mulectl errors --n 10
```

**"Why did `<robot>` go into error just now?"**
```
scripts/robot <host> run                                 # runs.csv/errors.csv tail — get the timestamp
scripts/robot <host> logs -g 'ERROR|FATAL|Traceback' -n 100
scripts/robot <host> config -m '<suspect_module>'         # confirm the merged config in effect
```
If the failure is in a run that already finished and moved to `/opt/ati/data`, hand off to the
**mule-dataset-analyzer** skill — it has purpose-built parsers (frame_id correlation, CAN/power
health, lidar/camera/drivable rendering) for finished datasets, whether local, fetched, or via
direct SSH. This skill's `dataset`/`get` are for locating/pulling; deep analysis belongs there.

**"Does the robot's code/config match what I expect?"**
```
scripts/robot <host> commit                              # deployed commit vs local HEAD
scripts/robot <host> diff mule ati/core/orchestrator/orchestrator.py
scripts/robot <host> config '<key>'                       # override, vs...
scripts/robot <host> config -m '<key>'                    # ...the merged value actually loaded
```

**Sending a command to the robot (mode switch, pose reset, etc.)**
Never run these speculatively. Confirm the exact command and its effect with the user first —
these move hardware or interrupt whatever the robot/operator is doing. Once confirmed:
```
ROBOT_ALLOW_MUTATE=1 scripts/robot <host> mulectl switch <mode>
```

## Gotchas

- `logs`/`watch` read text with `grep -a` (binary-safe) because these logs sometimes carry stray
  NUL bytes — don't switch back to plain `grep`.
- `code`/`diff`/`exec` assume the container has the mule repo mounted/baked at `/app`; pass paths
  relative to `/app` (a leading `/app/` is stripped automatically if you include it).
- `config` falls back to reading the config through the `mule` container if the host-side
  `/opt/ati/config/config.toml` isn't directly readable by your SSH user.
- `mulectl yelli` streams pose forever if the vehicle is actually running — it's capped by
  `YELLI_SECS` (default 5s) here specifically so it can't hang the session.
- Route detection (`direct` vs `bastion`) is cached per host for 10 minutes in `$XDG_RUNTIME_DIR`;
  delete `robot-route-<host>` there if a robot's reachability just changed.
