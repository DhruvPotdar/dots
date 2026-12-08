"""Shared helpers: dataset-path resolution, lazy ati.* import, JSON I/O."""
from __future__ import annotations

import json
import os
import sys
from pathlib import Path
from typing import Any, Optional

# Make sibling modules (regex_patterns) importable when scripts are invoked
# as `python scripts/foo.py` from anywhere.
_SCRIPTS_DIR = str(Path(__file__).resolve().parent)
if _SCRIPTS_DIR not in sys.path:
    sys.path.insert(0, _SCRIPTS_DIR)


def mule_root() -> Path:
    return Path(os.environ.get("MULE_ROOT", "/home/dhruvpotdar/mule"))


def mule_venv_python() -> Optional[Path]:
    """Return the Mule poetry venv python if it exists, else None."""
    p = mule_root() / ".venv" / "bin" / "python"
    return p if p.exists() else None


def ensure_ati_import() -> None:
    """Prepend MULE_ROOT to sys.path so `import ati...` works.

    Note: `ati.*` packages often require deps that live only in the Mule poetry
    venv (pandas, protobuf, zstandard, ati's own compiled bits). If those
    imports fail, re-invoke your script with MULE_ROOT/.venv/bin/python.
    """
    root = str(mule_root())
    if root not in sys.path:
        sys.path.insert(0, root)


def reexec_in_mule_venv() -> None:
    """If not already running under the Mule venv python, re-exec using it.

    Call this at the top of scripts that need `ati.*` or heavy deps (lidar
    readers, matplotlib plots). No-op if the venv isn't present.
    """
    venv_py = mule_venv_python()
    if not venv_py:
        return
    current = Path(sys.executable).resolve()
    if current == venv_py.resolve():
        return
    # Re-exec
    os.execv(str(venv_py), [str(venv_py), *sys.argv])


def resolve_dataset(path: str) -> Path:
    p = Path(path).expanduser().resolve()
    if not p.is_dir():
        die(f"Dataset path is not a directory: {p}")
    # Sanity check: must look like a mule dataset
    markers = ["info.txt", "summary.csv", "frames.csv", "consolidated.toml"]
    if not any((p / m).exists() for m in markers):
        die(f"Not a Mule dataset folder (missing info.txt/summary.csv/frames.csv/consolidated.toml): {p}")
    return p


def die(msg: str, code: int = 2) -> None:
    print(f"error: {msg}", file=sys.stderr)
    sys.exit(code)


def write_out(data: Any, out: Optional[str], as_json: bool) -> None:
    """Emit either JSON or a human-friendly repr."""
    text = json.dumps(data, indent=2, default=str) if as_json else _pretty(data)
    if out:
        Path(out).write_text(text)
    else:
        print(text)


def _pretty(data: Any, indent: int = 0) -> str:
    pad = "  " * indent
    if isinstance(data, dict):
        lines = []
        for k, v in data.items():
            if isinstance(v, (dict, list)):
                lines.append(f"{pad}{k}:")
                lines.append(_pretty(v, indent + 1))
            else:
                lines.append(f"{pad}{k}: {v}")
        return "\n".join(lines)
    if isinstance(data, list):
        if not data:
            return f"{pad}(none)"
        if all(isinstance(x, dict) for x in data):
            return "\n".join(_pretty(x, indent) + "\n" + pad + "---" for x in data)
        return "\n".join(f"{pad}- {x}" for x in data)
    return f"{pad}{data}"


def parse_info_txt(path: Path) -> dict:
    """Return a flat dict from info.txt. Compound 'k1: v1, k2: v2' lines get split."""
    from regex_patterns import INFO_KV_LINE, INFO_SHERPA  # pyright: ignore[reportMissingImports]

    out: dict = {}
    if not path.exists():
        return out
    for raw in path.read_text(errors="replace").splitlines():
        s = raw.strip()
        if not s:
            continue
        m = INFO_SHERPA.match(s)
        if m:
            out["hostname"] = m.group("hostname")
            out["ip"] = m.group("ip")
            continue
        # Compound line: split by `, ` of pattern "k: v"
        # But only if the whole line matches "key: value[, key: value]+"
        parts = [p.strip() for p in s.split(", ")]
        if len(parts) > 1 and all(":" in p for p in parts):
            for p in parts:
                m = INFO_KV_LINE.match(p)
                if m:
                    out[m.group(1).strip()] = m.group(2).strip()
            continue
        m = INFO_KV_LINE.match(s)
        if m:
            out[m.group(1).strip()] = m.group(2).strip()
    return out


def log_ts_to_unix(ts_str: str) -> float:
    """Convert '2026-04-06 16:36:51' → unix seconds."""
    import datetime as dt

    return dt.datetime.strptime(ts_str, "%Y-%m-%d %H:%M:%S").timestamp()


def unix_to_iso(ts: float) -> str:
    import datetime as dt

    return dt.datetime.fromtimestamp(ts).strftime("%Y-%m-%d %H:%M:%S")
