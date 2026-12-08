#!/usr/bin/env python3
"""config_impact.py — find which configs affect a given module.

Combines two signals:
  1. Static mapping from `references/config_impact_map.md` (hand-curated).
  2. A substring match of the module name against flattened config keys.

Prints the current value of each matching key from the dataset's allconfig.txt.

Usage:
    config_impact.py --dataset <path> --module <name>

Examples:
    config_impact.py --dataset X --module slam.yelli
    config_impact.py --dataset X --module mpc
    config_impact.py --dataset X --module exceptions
"""
from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path

from _common import die, write_out  # pyright: ignore[reportMissingImports]
from config_diff import _load_allconfig_txt, _load_toml  # pyright: ignore[reportMissingImports]


# Subset of the curated mapping — kept in sync with references/config_impact_map.md
MODULE_TO_KEYS: dict[str, list[str]] = {
    "control": ["^control\\.", "^transforms?\\.", "waypoint_tolerance"],
    "mpc": ["^control\\.mpc\\.", "^control\\.regulator\\."],
    "tracker": ["^control\\.tracker\\.", "^control\\.regulator\\."],
    "slam": ["^slam\\.", "^yelli\\.", "^ekf\\."],
    "yelli": ["^slam\\.yelli\\.", "^yelli\\."],
    "ekf": ["^ekf\\.", "^augmented_ekf\\."],
    "perception": ["^perception\\.", "^3d_bbs\\.", "^grid_"],
    "drivable": ["^perception\\.drivable\\.", "^3d_bbs\\.", "grid_resolution"],
    "drivers": ["^drivers\\.", "^transforms?\\.camera", "^transforms?\\.lidar"],
    "lidar": ["^drivers\\.lidar\\.", "^transforms?\\.lidar"],
    "camera": ["^drivers\\.camera\\.", "^cameras\\.", "^transforms?\\.camera"],
    "delfino": ["^drivers\\.delfino\\.", "^control\\.limits\\."],
    "powerboard": ["^drivers\\.powerboard\\.", "^epo\\."],
    "epo": ["^epo\\.", "^drivers\\.powerboard\\."],
    "comms": ["^fleet\\.", "^comms\\."],
    "orchestrator": ["^orchestrator\\.", "^exceptions\\."],
    "exceptions": ["^exceptions\\."],
    "safety": ["^safety\\.", "^exceptions\\."],
    "recorder": ["^recorder\\.", "^recording\\."],
}


def _load_any(dataset: Path) -> dict[str, str]:
    allcfg = dataset / "allconfig.txt"
    if allcfg.exists() and allcfg.stat().st_size:
        return _load_allconfig_txt(allcfg)
    tom = dataset / "consolidated.toml"
    if tom.exists():
        return _load_toml(tom)
    die(f"No allconfig.txt or consolidated.toml under {dataset}")
    return {}


def run(dataset: Path, module: str) -> dict:
    cfg = _load_any(dataset)
    mod = module.strip().lower()
    patterns = MODULE_TO_KEYS.get(mod, [re.escape(mod)])
    compiled = [re.compile(p, re.IGNORECASE) for p in patterns]

    hits = {}
    for k, v in cfg.items():
        if any(pat.search(k) for pat in compiled):
            hits[k] = v

    return {
        "dataset_path": str(dataset),
        "module": module,
        "patterns_used": patterns,
        "match_count": len(hits),
        "matches": dict(sorted(hits.items())),
    }


def main() -> None:
    ap = argparse.ArgumentParser(description=(__doc__ or "").splitlines()[0] if __doc__ else "")
    ap.add_argument("--dataset", required=True)
    ap.add_argument("--module", required=True)
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--out", default=None)
    args = ap.parse_args()

    write_out(run(Path(args.dataset).expanduser().resolve(), args.module), args.out, args.json)


if __name__ == "__main__":
    sys.exit(main() or 0)
