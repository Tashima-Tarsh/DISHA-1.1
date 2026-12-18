from __future__ import annotations
import argparse, webbrowser
from rich.console import Console
from . import db
from .config import settings

con = Console()


def cmd_init(_):
    con.print(f"[green]db at {db.init()}[/]")


def cmd_sync(_):
    db.init()
    from .ingest import espn
    try:
        fx = espn.fixtures()
        con.print(f"[green]{len(fx)} fixtures[/]")
        if len(fx):
            print(fx.to_string(index=False))
    except Exception as e:
        con.print(f"[yellow]offline: {e}[/]")


def cmd_build(args):
    settings().ensure_dirs()
    db.init()
    raise RuntimeError(
        "Real-match build blocked: use the free research intake and complete "
        "XI verification before constructing a fantasy portfolio."
    )


def cmd_watch(args):
    from .live.watcher import wait_for_xi
    con.print("[dim]waiting for toss + XI…[/]")
    m = dict(match_id=args.match_id, series_id=args.series or "", slug=args.slug or "")
    info = wait_for_xi(m)
    if not info:
        con.print("[yellow]no toss within window[/]")
        return
    con.print(f"[green]toss: {info['toss']['winner']} chose to "
              f"{info['toss']['decision']} · pitch {info['pitch_class']}[/]")
    args.pitch = info["pitch_class"]
    cmd_build(args)


def cmd_backtest(args):
    from .backtest import run_backtest
    run_backtest(args.start, args.end)


def cmd_serve(_):
    p = settings().web_dir / "dashboard.html"
    webbrowser.open(f"file://{p}")
    con.print(f"[green]{p}[/]")


def main(argv=None):
    ap = argparse.ArgumentParser(prog="edge")
    sub = ap.add_subparsers(dest="cmd", required=True)
    for n in ("init", "sync", "serve"):
        sub.add_parser(n).set_defaults(fn={"init": cmd_init, "sync": cmd_sync,
                                          "serve": cmd_serve}[n])

    def common(p):
        p.add_argument("--pitch", default="flat",
                       choices=["flat","green_seam","dry_turner","slow_low"])
        p.add_argument("--entries", type=int)
        p.add_argument("--sims", type=int)
        p.add_argument("--field", type=int)
        p.add_argument("--risk", type=float, default=0.0)
        p.add_argument("--open", action="store_true")

    b = sub.add_parser("build")
    b.add_argument("match_id", nargs="?")
    common(b)
    b.set_defaults(fn=cmd_build)

    w = sub.add_parser("watch")
    w.add_argument("match_id")
    w.add_argument("--series")
    w.add_argument("--slug")
    common(w)
    w.set_defaults(fn=cmd_watch)

    t = sub.add_parser("backtest")
    t.add_argument("start", nargs="?", default=None)
    t.add_argument("end", nargs="?", default=None)
    t.set_defaults(fn=cmd_backtest)

    a = ap.parse_args(argv)
    return a.fn(a)


if __name__ == "__main__":
    main()
