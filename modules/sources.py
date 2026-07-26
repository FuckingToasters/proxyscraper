from __future__ import annotations

import concurrent.futures
import re
import threading
from collections import defaultdict
from typing import Dict, List, Set, Tuple

import requests
from rich.console import Console
from rich.progress import (
    BarColumn,
    Progress,
    SpinnerColumn,
    TaskProgressColumn,
    TextColumn,
    TimeElapsedColumn,
)

from .config import SOURCES

console = Console()
PROXY_RE = re.compile(r"(?<![\d.])((?:\d{1,3}\.){3}\d{1,3}):(\d{2,5})(?![\d.])")


def fetch_source(url: str, timeout: int = 20) -> Set[str]:
    proxies: Set[str] = set()
    try:
        resp = requests.get(url, timeout=timeout)
        if resp.status_code == 200 and resp.text:
            for ip, port in PROXY_RE.findall(resp.text):
                if 0 < int(port) <= 65535:
                    proxies.add(f"{ip}:{port}")
    except Exception:
        pass
    return proxies


def scrape(selected_types: List[str]) -> Dict[str, Set[str]]:
    jobs: List[Tuple[str, str]] = []
    for ptype in selected_types:
        for url in SOURCES[ptype]:
            jobs.append((ptype, url))

    results: Dict[str, Set[str]] = defaultdict(set)
    lock = threading.Lock()

    progress = Progress(
        SpinnerColumn(style="#00e5a8"),
        TextColumn("[bold #00e5a8]fetching sources[/]"),
        BarColumn(complete_style="#00e5a8", finished_style="#00e5a8", pulse_style="#12c2e9"),
        TaskProgressColumn(),
        TextColumn("[bold white]{task.fields[found]:,}[/] [grey62]proxies[/]"),
        TimeElapsedColumn(),
        console=console,
    )

    found_total = 0
    with progress:
        task = progress.add_task("scrape", total=len(jobs), found=0)

        def worker(job: Tuple[str, str]) -> None:
            nonlocal found_total
            ptype, url = job
            got = fetch_source(url)
            with lock:
                results[ptype].update(got)
                found_total += len(got)
                progress.update(task, advance=1, found=found_total)

        with concurrent.futures.ThreadPoolExecutor(max_workers=50) as ex:
            list(ex.map(worker, jobs))

    return results
