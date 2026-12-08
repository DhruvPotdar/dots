#!/usr/bin/env python3
"""commit_check.py — check the dataset's commit against the local worktree.

Parses info.txt:commit_id and runs read-only git queries against $MULE_ROOT to
tell whether:
  - the commit is reachable from the current branch (ancestor of HEAD)
  - HEAD is ahead of / behind the commit
  - which top-level paths have changed between the commit and HEAD

Never modifies the worktree. If the commit is far behind HEAD, suggests a
`git worktree add` command for the user to run manually.

Usage:
    commit_check.py --dataset <path> [--json]
    commit_check.py --dataset <path> --paths ati/core/control,ati/slam
"""
from __future__ import annotations

import argparse
import subprocess
import sys
from pathlib import Path

from _common import (  # pyright: ignore[reportMissingImports]
    die,
    mule_root,
    parse_info_txt,
    resolve_dataset,
    write_out,
)


def _git(*args: str) -> tuple[int, str]:
    r = subprocess.run(
        ["git", "-C", str(mule_root()), *args],
        capture_output=True, text=True, check=False,
    )
    return r.returncode, (r.stdout.strip() or r.stderr.strip())


def run(dataset: Path, paths: list[str] | None) -> dict:
    info = parse_info_txt(dataset / "info.txt")
    commit_id = (info.get("commit_id") or "").strip()
    if not commit_id:
        die("info.txt missing commit_id")
        return {}

    out: dict = {
        "dataset_path": str(dataset),
        "commit_id": commit_id,
        "commit_date": info.get("commit_date"),
        "software_tag": info.get("software_tag"),
        "mule_root": str(mule_root()),
    }

    # Is the commit known?
    rc, _ = _git("cat-file", "-e", f"{commit_id}^{{commit}}")
    out["commit_known"] = (rc == 0)
    if rc != 0:
        out["hint"] = (
            f"Commit {commit_id[:12]} not present in local {mule_root()}. "
            "Fetch the branch / tags that contain it, or add a worktree pointing at it:\n"
            f"  git -C {mule_root()} fetch --all\n"
            f"  git -C {mule_root()} worktree add /tmp/mule-{commit_id[:8]} {commit_id}"
        )
        return out

    # HEAD + branch
    _, head = _git("rev-parse", "HEAD")
    _, branch = _git("rev-parse", "--abbrev-ref", "HEAD")
    out["head"] = head
    out["branch"] = branch

    # Ancestor relationship
    rc, _ = _git("merge-base", "--is-ancestor", commit_id, "HEAD")
    out["commit_is_ancestor_of_head"] = (rc == 0)

    rc_b, behind = _git("rev-list", "--count", f"{commit_id}..HEAD")
    rc_a, ahead = _git("rev-list", "--count", f"HEAD..{commit_id}")
    out["commits_between_head_and_dataset"] = int(behind) if rc_b == 0 and behind.isdigit() else None
    out["commits_dataset_has_that_head_lacks"] = int(ahead) if rc_a == 0 and ahead.isdigit() else None

    # Top-level change summary
    _, changed = _git("diff", "--name-only", f"{commit_id}..HEAD")
    changed_files = [f for f in changed.splitlines() if f.strip()]
    out["changed_file_count"] = len(changed_files)
    # Top-level folders hit by the diff
    top_level = sorted({f.split("/", 1)[0] for f in changed_files})
    out["changed_top_level"] = top_level
    out["changed_files_sample"] = changed_files[:20]

    if paths:
        touched = [f for f in changed_files if any(f.startswith(p) for p in paths)]
        out["changed_in_paths"] = {"paths": paths, "count": len(touched), "sample": touched[:30]}

    if out["commits_between_head_and_dataset"] and out["commits_between_head_and_dataset"] > 0:
        out["hint"] = (
            f"HEAD ({branch}) is {out['commits_between_head_and_dataset']} commits ahead of the "
            f"dataset's commit. If you need the exact code that produced this run, "
            f"create a worktree:\n"
            f"  git -C {mule_root()} worktree add /tmp/mule-{commit_id[:8]} {commit_id}"
        )
    return out


def main() -> None:
    ap = argparse.ArgumentParser(description=(__doc__ or "").splitlines()[0] if __doc__ else "")
    ap.add_argument("--dataset", required=True)
    ap.add_argument("--paths", default=None, help="comma-sep prefixes to narrow the diff")
    ap.add_argument("--json", action="store_true")
    args = ap.parse_args()

    paths = [p.strip() for p in args.paths.split(",")] if args.paths else None
    write_out(run(resolve_dataset(args.dataset), paths), None, args.json)


if __name__ == "__main__":
    sys.exit(main() or 0)
