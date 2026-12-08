# Run analysis — `<folder_name>`

**Vehicle / mode:** `<vehicle_type>` / `<mode>` • **Duration:** `<s>`s • **Distance:** `<m>` m
**Commit:** `<short_hash>` (`<sw_tag>`) • **Commits behind HEAD:** `<n>`

## Headline

<One sentence: what happened, and what the most likely root cause is.>

## Timeline (T+0 = run start)

| T+ | frame_id | kind | detail |
| --- | --- | --- | --- |
| `0.0s` | — | — | — |
| … | | | |

## Evidence pulled

- Logs: `parse_logs --level WARNING --window ...`  → `N` entries of interest
- Exceptions: `exceptions_report` → `X` unique signatures
- Control: `plot_control --around <fid>` → `<observation>`
- Perception: `read_drivable --frame-id <fid>` → `<observation>`
- Power: `power_health --around <fid>` → `<observation>`
- Config diff vs `<baseline>`: `N` CRITICAL differences:
  - `key_a: <old> → <new>`

## Hypothesis

<Root cause, with a confidence level (high/medium/low) and the evidence that
supports it. Call out any evidence that contradicts it.>

## Matches a known issue?

- Tag: `<SHORT_TAG>` — `memory/known_issues.md`

## Recommended next step

<Config change, code fix, calibration, or additional evidence to collect.
Be specific — include the exact key to change or the exact screenshot to
request from the visualizer.>

## Attachments

- `/tmp/track.png` — full trajectory
- `/tmp/d<fid>.png` — drivable grid at the suspect frame
- `/tmp/ctrl.png` — control window around the suspect frame
