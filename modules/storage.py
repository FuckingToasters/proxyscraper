from __future__ import annotations

from datetime import date
from pathlib import Path
from typing import Dict, List

from .config import RESULTS_DIR


def ensure_results_dir() -> Path:
    path = Path(RESULTS_DIR)
    path.mkdir(parents=True, exist_ok=True)
    return path


def save_results(working: Dict[str, List[str]]) -> List[str]:
    today = date.today().isoformat()
    results_dir = ensure_results_dir()
    written: List[str] = []
    for ptype, proxies in working.items():
        if not proxies:
            continue
        fname = results_dir / f"working_{ptype}_{today}.txt"
        with open(fname, "w", encoding="utf-8") as fh:
            fh.write("\n".join(sorted(set(proxies))) + "\n")
        written.append(str(fname))
    return written
