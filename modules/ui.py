from __future__ import annotations

from rich import box
from rich.align import Align
from rich.console import Group
from rich.panel import Panel
from rich.prompt import Prompt
from rich.table import Table
from rich.text import Text

from .config import ACCENT, ACCENT2, MUTED, BRAND, BRAND_URL, VERSION, TOTAL_SOURCES, SOURCES

LOGO_LINES = [
    " __ _ _ ",
    " __ _ ___ _ _ ___ / _(_) |_ ",
    " / _` / -_) ' \\/ -_) _| | _|",
    " \\__, \\___|_||_\\___|_| |_|\\__|",
    " |___/ ",
]


def _bar(pct: float, width: int = 34) -> Text:
    filled = int(width * pct / 100)
    t = Text()
    t.append("━" * filled, style=f"bold {ACCENT}")
    t.append("━" * (width - filled), style="grey30")
    return t


def build_dashboard(
    checked: int,
    working: int,
    total: int,
    elapsed: float,
    ptype_label: str,
    threads: int,
    cores: int,
    recent_hit: float = 0.0,
) -> Panel:
    pct = (checked / total * 100) if total else 0.0
    cpm = checked / max(elapsed, 1e-6) * 60.0
    hit = (working / checked * 100) if checked else 0.0

    prog = Table.grid(padding=(0, 1))
    prog.add_column()
    prog.add_column(justify="right", style=f"bold {ACCENT}")
    prog.add_row(_bar(pct), f"{pct:5.1f}%")

    counts = Text()
    counts.append(f"{checked:,}", style="bold white")
    counts.append(f" / {total:,} checked", style=MUTED)

    metrics = Table.grid(padding=(0, 3), expand=True)
    for _ in range(5):
        metrics.add_column(justify="center")

    def cell(label: str, value: str, color: str) -> Text:
        c = Text(justify="center")
        c.append(value + "\n", style=f"bold {color}")
        c.append(label, style=MUTED)
        return c

    metrics.add_row(
        cell("WORKING", f"{working:,}", ACCENT),
        cell("HIT RATE (avg)", f"{hit:.1f}%", ACCENT2),
        cell("HIT RATE (recent)", f"{recent_hit:.1f}%", ACCENT2),
        cell("CPM", f"{cpm:,.0f}", "#ffd166"),
        cell("ELAPSED", f"{elapsed:,.0f}s", "white"),
    )

    cfg = Text()
    cfg.append(" type ", style=MUTED)
    cfg.append(ptype_label, style="white")
    cfg.append(" cores ", style=MUTED)
    cfg.append(str(cores), style="white")
    cfg.append(" threads ", style=MUTED)
    cfg.append(f"{threads} ({threads // cores}/core)", style="white")

    group = Group(cfg, Text(""), prog, Align.right(counts), Text(""), metrics)
    return Panel(
        group,
        title=f"[bold {ACCENT}]◉ validating[/] [{MUTED}]{BRAND}[/]",
        subtitle=f"[{MUTED}]{BRAND_URL}[/]",
        border_style=ACCENT,
        box=box.ROUNDED,
        padding=(1, 3),
    )


def _gradient_logo() -> Text:
    shades = ["#00e5a8", "#00d9b6", "#00ccc7", "#0ac6da", "#12c2e9"]
    art = Text()
    for i, line in enumerate(LOGO_LINES):
        art.append(line + "\n", style=f"bold {shades[i % len(shades)]}")
    art.append(".cc", style=f"bold {MUTED}")
    art.append(" proxy scraper " + VERSION, style=MUTED)
    return art


def make_header() -> Panel:
    body = Table.grid(padding=(0, 0))
    body.add_column()
    body.add_row(_gradient_logo())
    body.add_row("")
    sub = Text()
    sub.append("▸ ", style=f"bold {ACCENT}")
    sub.append(f"{TOTAL_SOURCES} API sources", style="bold white")
    sub.append(" • ", style=MUTED)
    sub.append("http / socks4 / socks5", style="white")
    sub.append(" • ", style=MUTED)
    sub.append("multi-core validation", style="white")
    body.add_row(sub)
    return Panel(
        body,
        border_style=ACCENT,
        title=f"[bold {ACCENT}]{BRAND}[/]",
        subtitle=f"[{MUTED}]{BRAND_URL}[/]",
        padding=(1, 3),
    )


def choose_types() -> list[str]:
    table = Table(
        box=box.ROUNDED,
        border_style=MUTED,
        header_style=f"bold {ACCENT}",
        title=f"[bold white]Select proxy type[/]",
        title_justify="left",
        expand=False,
        padding=(0, 2),
    )
    table.add_column("#", justify="center", style=f"bold {ACCENT2}")
    table.add_column("Type", style="bold white")
    table.add_column("Protocols", style=MUTED)
    table.add_column("Sources", justify="right", style="bold white")

    options = [
        ("1", "All", "http + socks4 + socks5", "all"),
        ("2", "HTTP", "http / https", "http"),
        ("3", "SOCKS4", "socks4", "socks4"),
        ("4", "SOCKS5", "socks5", "socks5"),
    ]
    counts = {
        "all": TOTAL_SOURCES,
        "http": len(SOURCES["http"]),
        "socks4": len(SOURCES["socks4"]),
        "socks5": len(SOURCES["socks5"]),
    }
    for num, name, desc, key in options:
        table.add_row(num, name, desc, f"{counts[key]:,}")

    from rich.console import Console
    console = Console()
    console.print(table)

    choice = Prompt.ask(
        f"[bold {ACCENT}]❯[/] [bold]Choice[/bold]",
        choices=["1", "2", "3", "4"],
        default="1",
    )
    mapping = {
        "1": ["http", "socks4", "socks5"],
        "2": ["http"],
        "3": ["socks4"],
        "4": ["socks5"],
    }
    return mapping[choice]
