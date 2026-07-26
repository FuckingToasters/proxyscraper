from __future__ import annotations

import multiprocessing as mp
import os
import queue as thread_queue
import random
import re
import threading
import time
from collections import defaultdict, deque
from typing import Dict, List, Set, Tuple

import requests
from requests.adapters import HTTPAdapter
from rich.console import Console
from rich.live import Live

from .config import DEFAULT_RETRIES, JUDGE_URLS
from .sources import PROXY_RE
from .ui import build_dashboard

console = Console()

try:
    import socks  # noqa: F401
    SOCKS_AVAILABLE = True
except Exception:
    SOCKS_AVAILABLE = False

_thread_local = threading.local()


def _get_session() -> requests.Session:
    session = getattr(_thread_local, "session", None)
    if session is None:
        session = requests.Session()
        adapter = HTTPAdapter(pool_connections=16, pool_maxsize=16, max_retries=0)
        session.mount("http://", adapter)
        session.mount("https://", adapter)
        session.headers.update({
            "User-Agent": "Mozilla/5.0",
            "Connection": "close",
        })
        _thread_local.session = session
    return session


def _raise_fd_limit() -> None:
    try:
        import resource
        soft, hard = resource.getrlimit(resource.RLIMIT_NOFILE)
        target = min(65536, hard) if hard > 0 else 65536
        if soft < target:
            resource.setrlimit(resource.RLIMIT_NOFILE, (target, hard))
    except Exception:
        pass


def _looks_valid(text: str, marker: str) -> bool:
    if marker and marker in text:
        return True
    stripped = text.strip()
    return bool(PROXY_RE.search(stripped) or re.match(r"^\d{1,3}(\.\d{1,3}){3}", stripped))


def check_proxy(session: requests.Session, proxy: str, ptype: str, timeout: float = 8.0, retries: int = DEFAULT_RETRIES) -> bool:
    if ptype in ("http", "https"):
        proxy_url = f"http://{proxy}"
    else:
        proxy_url = f"{ptype}://{proxy}"

    proxies = {"http": proxy_url, "https": proxy_url}
    connect_to = min(4.0, timeout)
    read_to = timeout

    attempts = max(1, retries)
    for attempt in range(attempts):
        judge_url, marker = JUDGE_URLS[attempt % len(JUDGE_URLS)]
        try:
            resp = session.get(judge_url, proxies=proxies, timeout=(connect_to, read_to))
            if resp.status_code == 200 and _looks_valid(resp.text, marker):
                return True
        except Exception:
            pass
    return False


def _proc_worker(chunk: List[Tuple[str, str]], threads_per_proc: int, timeout: float, retries: int, checked, working_count, result_q) -> None:
    q: "thread_queue.Queue[Tuple[str, str]]" = thread_queue.Queue()
    for item in chunk:
        q.put(item)

    def thread_body() -> None:
        session = _get_session()
        while True:
            try:
                proxy, ptype = q.get_nowait()
            except thread_queue.Empty:
                return
            ok = check_proxy(session, proxy, ptype, timeout, retries)
            with checked.get_lock():
                checked.value += 1
            if ok:
                with working_count.get_lock():
                    working_count.value += 1
                result_q.put((ptype, proxy))

    threads = [threading.Thread(target=thread_body, daemon=True) for _ in range(max(1, threads_per_proc))]
    for t in threads:
        t.start()
    for t in threads:
        t.join()


def validate(proxies_by_type: Dict[str, Set[str]], threads: int, timeout: float = 8.0, retries: int = DEFAULT_RETRIES) -> Dict[str, List[str]]:
    _raise_fd_limit()

    work: List[Tuple[str, str]] = []
    for ptype, proxies in proxies_by_type.items():
        for p in proxies:
            work.append((p, ptype))
    random.shuffle(work)

    total = len(work)
    working: Dict[str, List[str]] = defaultdict(list)
    type_label = ", ".join(sorted(proxies_by_type.keys()))

    cores = max(1, os.cpu_count() or 1)
    cores = min(cores, total) if total else 1
    threads_per_proc = max(1, threads // cores)

    chunks: List[List[Tuple[str, str]]] = [[] for _ in range(cores)]
    for i, item in enumerate(work):
        chunks[i % cores].append(item)

    checked = mp.Value("i", 0)
    working_count = mp.Value("i", 0)
    result_q = mp.Queue()

    procs = [
        mp.Process(target=_proc_worker, args=(chunk, threads_per_proc, timeout, retries, checked, working_count, result_q), daemon=True)
        for chunk in chunks if chunk
    ]

    start = time.time()
    for p in procs:
        p.start()

    def drain() -> None:
        while True:
            try:
                ptype, proxy = result_q.get_nowait()
            except thread_queue.Empty:
                return
            working[ptype].append(proxy)

    samples = deque(maxlen=60)

    def recent_hit_rate() -> float:
        if len(samples) < 2:
            return 0.0
        t_old, c_old, w_old = samples[0]
        t_new, c_new, w_new = samples[-1]
        dc = c_new - c_old
        dw = w_new - w_old
        return (dw / dc * 100.0) if dc > 0 else 0.0

    with Live(build_dashboard(0, 0, total, 0.0, type_label, threads, cores), console=console, refresh_per_second=8) as live:
        while any(p.is_alive() for p in procs):
            drain()
            samples.append((time.time(), checked.value, working_count.value))
            live.update(build_dashboard(checked.value, working_count.value, total, time.time() - start, type_label, threads, cores, recent_hit_rate()))
            time.sleep(0.1)
        time.sleep(0.2)
        drain()
        live.update(build_dashboard(checked.value, working_count.value, total, time.time() - start, type_label, threads, cores, recent_hit_rate()))

    for p in procs:
        p.join()
    drain()
    return working
