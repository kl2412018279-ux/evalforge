import argparse
import sys
from rich.console import Console
from rich.panel import Panel
from rich.table import Table
from rich.text import Text
from evalforge.store import connect

console = Console()


def get_run(conn, run_id):
    run = conn.execute("SELECT * FROM runs WHERE id = ?", (run_id,)).fetchone()
    if run is None:
        console.print(f"[red]Run #{run_id} not found[/]")
        return None, []
    results = conn.execute("SELECT * FROM results WHERE run_id = ? ORDER BY id", (run_id,)).fetchall()
    return run, results


def fmt_status(ok):
    if ok is None:
        return "—"
    return "[green]PASS[/]" if ok else "[red]FAIL[/]"


def cmd_list(args):
    conn = connect()
    query = "SELECT * FROM runs"
    params = []
    if args.suite:
        query += " WHERE suite = ?"
        params.append(args.suite)
    query += " ORDER BY id DESC LIMIT ?"
    params.append(args.limit)
    rows = conn.execute(query, params).fetchall()

    if not rows:
        console.print("No runs saved yet. Run a suite first.")
        return 0

    table = Table(title="EvalForge run history", show_lines=False)
    for col in ["ID", "When", "Suite", "Variant", "Model", "Prompt", "Commit", "Score", "Avg latency", "Tokens"]:
        table.add_column(col)
    for r in rows:
        table.add_row(str(r["id"]), r["created_at"], r["suite"], r["variant"], r["model"],
                      r["prompt_hash"], r["git_commit"], f"{r['score']:.0%}",
                      f"{r['avg_latency']:.2f}s", str(r["total_tokens"]))
    console.print(table)
    return 0


def cmd_show(args):
    conn = connect()
    run, results = get_run(conn, args.run_id)
    if run is None:
        return 1

    console.print(f"[bold]Run #{run['id']}[/]  {run['suite']} / {run['variant']} / {run['model']}  "
                  f"(prompt {run['prompt_hash']}, commit {run['git_commit']})  "
                  f"score [bold]{run['score']:.0%}[/]")
    console.print()
    for r in results:
        title = f"{r['case_id']}  {fmt_status(r['ok'])}  {r['latency_s']}s"
        subtitle = Text(r["notes"]) if r["notes"] else None
        console.print(Panel(Text(r["output"]), title=title, title_align="left",
                            subtitle=subtitle, subtitle_align="left"))
    return 0


def cmd_diff(args):
    conn = connect()
    run_a, res_a = get_run(conn, args.run_a)
    run_b, res_b = get_run(conn, args.run_b)
    if run_a is None or run_b is None:
        return 1

    a = {r["case_id"]: r["ok"] for r in res_a}
    b = {r["case_id"]: r["ok"] for r in res_b}

    table = Table(title=f"Diff: run #{run_a['id']} → run #{run_b['id']}", show_lines=True)
    table.add_column("Test")
    table.add_column(f"#{run_a['id']} {run_a['variant']} ({run_a['model']})")
    table.add_column(f"#{run_b['id']} {run_b['variant']} ({run_b['model']})")
    table.add_column("Change")

    regressions = 0
    fixes = 0
    for case_id in sorted(set(a) | set(b)):
        sa, sb = a.get(case_id), b.get(case_id)
        if sa == 1 and sb == 0:
            change = "[red]🔴 REGRESSED[/]"
            regressions += 1
        elif sa == 0 and sb == 1:
            change = "[green]🟢 FIXED[/]"
            fixes += 1
        elif sa is None:
            change = "new test"
        elif sb is None:
            change = "removed"
        else:
            change = ""
        table.add_row(case_id, fmt_status(sa), fmt_status(sb), change)

    console.print(table)
    console.print()
    console.print(f"Score: {run_a['score']:.0%} → {run_b['score']:.0%}   "
                  f"[green]{fixes} fixed[/], [red]{regressions} regressed[/]")
    return 1 if regressions else 0


def main():
    parser = argparse.ArgumentParser(description="EvalForge run history")
    sub = parser.add_subparsers(dest="command", required=True)

    p_list = sub.add_parser("list", help="List past runs")
    p_list.add_argument("--suite", help="Filter by suite name")
    p_list.add_argument("--limit", type=int, default=20)
    p_list.set_defaults(func=cmd_list)

    p_show = sub.add_parser("show", help="Show full outputs for a run")
    p_show.add_argument("run_id", type=int)
    p_show.set_defaults(func=cmd_show)

    p_diff = sub.add_parser("diff", help="Compare two runs and flag regressions")
    p_diff.add_argument("run_a", type=int)
    p_diff.add_argument("run_b", type=int)
    p_diff.set_defaults(func=cmd_diff)

    args = parser.parse_args()
    return args.func(args)


if __name__ == "__main__":
    sys.exit(main())