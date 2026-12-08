#!/usr/bin/env python3
"""config_diff.py — semantic diff of two Mule configs.

Primary source: `allconfig.txt` (already flattened as `a.b.c = value` per line).
Fallback: parse `consolidated.toml` with `tomllib` / `tomli` / `toml`.

Semantic awareness:
  - `0.5` == `0.50`, `1` == `1.0`, `True` == `true`
  - whitespace stripped
  - arrays compared element-wise via JSON

Critical tagging: any key matching transforms / pid_gains / safety / exceptions
/ *limit* / *threshold* / calibration / wheelbase (see regex_patterns) gets
severity=CRITICAL; output sorts CRITICAL first.

Usage:
    config_diff.py --a <run_or_toml> --b <run_or_toml> [--only-critical] [--json]
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from _common import die, write_out  # pyright: ignore[reportMissingImports]
from regex_patterns import classify_config_key  # pyright: ignore[reportMissingImports]


def _load_allconfig_txt(path: Path) -> dict[str, str]:
    out: dict[str, str] = {}
    for line in path.read_text(errors="replace").splitlines():
        line = line.strip()
        if not line or "=" not in line:
            continue
        k, _, v = line.partition("=")
        out[k.strip()] = v.strip()
    return out


def _flatten_toml(obj, prefix: str = "") -> dict[str, str]:
    """Recursively flatten a parsed TOML dict into `a.b.c = value`."""
    out: dict[str, str] = {}
    if isinstance(obj, dict):
        for k, v in obj.items():
            key = f"{prefix}.{k}" if prefix else str(k)
            out.update(_flatten_toml(v, key))
    elif isinstance(obj, (list, tuple)):
        out[prefix] = json.dumps(list(obj))
    else:
        out[prefix] = str(obj)
    return out


def _load_toml(path: Path) -> dict[str, str]:
    try:
        import tomllib  # py3.11+
        data = tomllib.loads(path.read_text())
    except ModuleNotFoundError:
        try:
            import tomli
            data = tomli.loads(path.read_text())
        except ModuleNotFoundError:
            try:
                import toml
                data = toml.loads(path.read_text())
            except ModuleNotFoundError:
                die("No TOML parser available (tomllib/tomli/toml). Run with the Mule venv.")
                return {}
    return _flatten_toml(data)


def _load_config(p: Path) -> tuple[dict[str, str], str]:
    if p.is_dir():
        allcfg = p / "allconfig.txt"
        if allcfg.exists() and allcfg.stat().st_size:
            return _load_allconfig_txt(allcfg), str(allcfg)
        tom = p / "consolidated.toml"
        if tom.exists():
            return _load_toml(tom), str(tom)
        die(f"No allconfig.txt or consolidated.toml under {p}")
    if p.is_file():
        if p.name == "allconfig.txt" or p.suffix == ".txt":
            return _load_allconfig_txt(p), str(p)
        return _load_toml(p), str(p)
    die(f"Not a file or directory: {p}")
    return {}, ""


def _parse_array(s: str):
    """Parse a simple array-literal string into a Python list via JSON.

    Handles Python-ish forms like `[True, False, 1]` by lower-casing bools
    and stripping trailing commas. Returns None if it can't be parsed safely.
    """
    t = s.strip()
    if not (t.startswith("[") and t.endswith("]")):
        return None
    norm = t.replace("'", '"').replace("True", "true").replace("False", "false").replace("None", "null")
    try:
        return json.loads(norm)
    except (json.JSONDecodeError, ValueError):
        return None


def _semantic_equal(a: str, b: str) -> bool:
    a = (a or "").strip()
    b = (b or "").strip()
    if a == b:
        return True
    al, bl = a.lower(), b.lower()
    if al == bl and al in ("true", "false", "none", "null"):
        return True
    try:
        return float(a) == float(b)
    except ValueError:
        pass
    if a.startswith("[") and b.startswith("["):
        ea, eb = _parse_array(a), _parse_array(b)
        if ea is not None and eb is not None:
            return ea == eb
    return False


def run(a: Path, b: Path) -> dict:
    A, a_src = _load_config(a)
    B, b_src = _load_config(b)
    keys = sorted(set(A) | set(B))

    diffs = []
    for k in keys:
        va = A.get(k, "<missing>")
        vb = B.get(k, "<missing>")
        if va == "<missing>" and vb == "<missing>":
            continue
        if va == "<missing>" or vb == "<missing>":
            diffs.append({
                "key": k,
                "severity": classify_config_key(k),
                "a_val": va,
                "b_val": vb,
                "kind": "added" if va == "<missing>" else "removed",
            })
            continue
        if _semantic_equal(va, vb):
            continue
        diffs.append({
            "key": k,
            "severity": classify_config_key(k),
            "a_val": va,
            "b_val": vb,
            "kind": "changed",
        })

    diffs.sort(key=lambda d: (0 if d["severity"] == "CRITICAL" else 1, d["key"]))
    return {
        "a_source": a_src,
        "b_source": b_src,
        "diff_count": len(diffs),
        "critical_count": sum(1 for d in diffs if d["severity"] == "CRITICAL"),
        "diffs": diffs,
    }


def main() -> None:
    ap = argparse.ArgumentParser(description=(__doc__ or "").splitlines()[0] if __doc__ else "")
    ap.add_argument("--a", required=True, help="dataset dir OR allconfig.txt OR consolidated.toml")
    ap.add_argument("--b", required=True)
    ap.add_argument("--only-critical", action="store_true")
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--out", default=None)
    args = ap.parse_args()

    result = run(Path(args.a).expanduser().resolve(), Path(args.b).expanduser().resolve())
    if args.only_critical:
        result["diffs"] = [d for d in result["diffs"] if d["severity"] == "CRITICAL"]
    write_out(result, args.out, args.json)


if __name__ == "__main__":
    sys.exit(main() or 0)
