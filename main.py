from __future__ import annotations

import multiprocessing as mp
from datetime import date

from rich import box
from rich.console import Console
from rich.panel import Panel
from rich.prompt import IntPrompt
from rich.table import Table
from rich.text import Text

from modules.config import ACCENT, MUTED, BRAND, BRAND_URL
from modules.sources import scrape
from modules.storage import ensure_results_dir, save_results
from modules.ui import choose_types, make_header
from modules.validator import SOCKS_AVAILABLE, validate

console = Console()


def main() -> None:
    ensure_results_dir()
    console.print()
    console.print(make_header())
    console.print()

    selected_types = choose_types()

    if not SOCKS_AVAILABLE and any(t in ("socks4", "socks5") for t in selected_types):
        console.print(Panel(
            "[yellow]PySocks is not installed, so SOCKS4/SOCKS5 proxies cannot be validated and would all be marked dead.[/yellow]\n"
            "Install it with: [bold]pip install requests[socks][/bold]\n"
            "Continuing with SOCKS types skipped.",
            title="[bold red]SOCKS support missing[/bold red]",
            border_style="red",
        ))
        selected_types = [t for t in selected_types if t not in ("socks4", "socks5")]
        if not selected_types:
            console.print("[red]No validatable types remain. Exiting.[/red]")
            return

    threads = IntPrompt.ask("[bold]Validation thread count[/bold]", default=500)
    if threads < 1:
        threads = 1

    console.rule(f"[bold {ACCENT}]▸ scraping[/]", style=MUTED)
    scraped = scrape(selected_types)

    summary = Table(
        box=box.ROUNDED,
        border_style=MUTED,
        header_style=f"bold {ACCENT}",
        title="[bold white]Scrape results[/]",
        title_justify="left",
        expand=False,
        padding=(0, 2),
    )
    summary.add_column("Type", style="bold white")
    summary.add_column("Unique proxies", justify="right", style="#12c2e9")
    grand_total = 0
    for ptype in selected_types:
        n = len(scraped.get(ptype, set()))
        grand_total += n
        summary.add_row(ptype, f"{n:,}")
    summary.add_section()
    summary.add_row("[bold]TOTAL[/bold]", f"[bold {ACCENT}]{grand_total:,}[/]")
    console.print(summary)

    if grand_total == 0:
        console.print("[red]No proxies scraped. Exiting.[/red]")
        return

    console.rule(f"[bold {ACCENT}]▸ validating[/]", style=MUTED)
    working = validate(scraped, threads)

    console.rule(f"[bold {ACCENT}]▸ saving[/]", style=MUTED)
    files = save_results(working)

    result = Table(
        box=box.ROUNDED,
        border_style=MUTED,
        header_style=f"bold {ACCENT}",
        title="[bold white]Working proxies[/]",
        title_justify="left",
        expand=False,
        padding=(0, 2),
    )
    result.add_column("Type", style="bold white")
    result.add_column("Working", justify="right", style=ACCENT)
    result.add_column("File", style=MUTED)
    total_working = 0
    today = date.today().isoformat()
    for ptype in selected_types:
        n = len(working.get(ptype, []))
        total_working += n
        fname = f"results/working_{ptype}_{today}.txt" if n else "-"
        result.add_row(ptype, f"{n:,}", fname)
    result.add_section()
    result.add_row("[bold]TOTAL[/bold]", f"[bold {ACCENT}]{total_working:,}[/]", "")
    console.print(result)

    console.print()
    if files:
        done = Text()
        done.append(" ✓ saved ", style=f"bold black on {ACCENT}")
        done.append(" " + ", ".join(files), style="white")
        console.print(done)
    else:
        console.print("[yellow]No working proxies found.[/yellow]")
    console.print(f"\n[{MUTED}]powered by[/] [bold {ACCENT}]{BRAND}[/] [{MUTED}]— {BRAND_URL}[/]\n")


if __name__ == "__main__":
    mp.freeze_support()
    try:
        if "fork" in mp.get_all_start_methods():
            mp.set_start_method("fork")
        else:
            mp.set_start_method("spawn")
    except RuntimeError:
        pass
    try:
        main()
    except KeyboardInterrupt:
        console.print("\n[red]Interrupted by user.[/red]")
