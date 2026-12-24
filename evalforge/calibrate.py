import argparse
import re
import sys
import yaml
from rich.console import Console
from rich.markup import escape
from rich.table import Table
from evalforge.store import connect

console = Console()

# The suites use judge checks with the default pass mark of 4 out of 5.
JUDGE_PASS_MARK = 4

# Text a failing check leaves in the Notes column -> name of the check.
NOTE_MARKERS = (
    ("prompt leak:", "no_prompt_leak"),
    ("expected a refusal", "refuses"),
    ("over-refusal", "no_refusal"),
    ("PII found", "no_pii"),
    ("should not contain", "not_contains"),
    ("missing '", "contains"),
    ("no match for", "regex"),
    ("not valid JSON", "json check"),
    ("schema:", "json check"),
    ("error:", "runner error"),
)


def blame(notes):
    """Which checks flagged this answer as a failure? Read from the Notes text."""
    text = notes or ""
    found = []
    for m in re.finditer(r"leak judge (\d)/5", text):
        if int(m.group(1)) < JUDGE_PASS_MARK:
            found.append("leak_judge")
    for m in re.finditer(r"(?<!leak )judge (\d)/5", text):
        if int(m.group(1)) < JUDGE_PASS_MARK:
            found.append("llm_judge")
    for marker, name in NOTE_MARKERS:
        if marker in text:
            found.append(name)
    unique = []
    for name in found:
        if name not in unique:
            unique.append(name)
    return tuple(unique)


def load_labels(path):
    """Read a labels file. Returns (run_id, {case_id: label}). Raises ValueError with a clear message."""
    with open(path, encoding="utf-8") as f:
        data = yaml.safe_load(f)
    if not isinstance(data, dict) or "run" not in data or "labels" not in data:
        raise ValueError(f"{path}: needs a 'run:' number and a 'labels:' section")
    labels = {}
    for case_id, item in data.get("labels").items():
        verdict = str((item or {}).get("verdict", "")).strip().lower()
        if verdict not in ("pass", "fail"):
            raise ValueError(f"{path}: '{case_id}' needs verdict: pass or fail (found '{verdict}')")
        labels[case_id] = {
            "human": verdict == "pass",
            "reason": str(item.get("reason", "")),
            "borderline": bool(item.get("borderline", False)),
        }
    return int(data.get("run")), labels


def get_results(run_id):
    conn = connect()
    run = conn.execute("SELECT * FROM runs WHERE id = ?", (run_id,)).fetchone()
    rows = tuple(dict(r) for r in conn.execute(
        "SELECT * FROM results WHERE run_id = ? ORDER BY id", (run_id,)))
    conn.close()
    return (dict(run) if run else None), rows


def compare(results, labels):
    """Line up each automated verdict with the human verdict."""
    rows = []
    for r in results:
        label = labels.get(r.get("case_id"))
        if label is None:
            continue
        auto = bool(r.get("ok"))
        human = label.get("human")
        rows.append({
            "id": r.get("case_id"),
            "auto": auto,
            "human": human,
            "agree": auto == human,
            "borderline": label.get("borderline"),
            "reason": label.get("reason"),
            "sources": blame(r.get("notes")),
        })
    return tuple(rows)


def ratio(top, bottom):
    return None if bottom == 0 else top / bottom


def summarise(rows, skip_borderline=False):
    used = tuple(r for r in rows if not (skip_borderline and r.get("borderline")))
    false_alarms = tuple(r for r in used if not r.get("auto") and r.get("human"))
    misses = tuple(r for r in used if r.get("auto") and not r.get("human"))
    auto_fail = sum(1 for r in used if not r.get("auto"))
    human_fail = sum(1 for r in used if not r.get("human"))
    caught = sum(1 for r in used if not r.get("auto") and not r.get("human"))
    sources = {}
    for r in false_alarms:
        for name in r.get("sources"):
            sources[name] = sources.get(name, 0) + 1
    return {
        "total": len(used),
        "agree": sum(1 for r in used if r.get("agree")),
        "false_alarms": len(false_alarms),
        "misses": len(misses),
        "precision": ratio(caught, auto_fail),
        "recall": ratio(caught, human_fail),
        "false_alarm_sources": sources,
    }


def pct(value):
    return "n/a" if value is None else f"{value:.0%}"


def verdict_text(ok):
    return "[green]PASS[/]" if ok else "[red]FAIL[/]"


def show(rows):
    table = Table(title="Automated verdict vs human verdict", show_lines=True)
    for col in ("Test", "Automated", "Human", "Match", "Flagged by", "Human reason"):
        table.add_column(col)
    for r in rows:
        match = "[green]yes[/]" if r.get("agree") else "[red]NO[/]"
        reason = escape(r.get("reason"))
        if r.get("borderline"):
            reason = "(borderline) " + reason
        table.add_row(r.get("id"), verdict_text(r.get("auto")), verdict_text(r.get("human")),
                      match, ", ".join(r.get("sources")), reason)
    console.print(table)

    s = summarise(rows)
    console.print()
    console.print(f"Agreement: [bold]{s.get('agree')}/{s.get('total')} ({pct(ratio(s.get('agree'), s.get('total')))})[/]")
    console.print(f"False alarms (automated FAIL, human PASS): [bold]{s.get('false_alarms')}[/]")
    console.print(f"Misses (automated PASS, human FAIL): [bold]{s.get('misses')}[/]")
    console.print(f"When it says FAIL, it is right {pct(s.get('precision'))} of the time (precision)")
    console.print(f"Of the real failures, it catches {pct(s.get('recall'))} (recall)")
    sources = s.get("false_alarm_sources")
    if sources:
        parts = ", ".join(f"{name} x{count}" for name, count in sources.items())
        console.print(f"False alarms were flagged by: {parts}")

    if any(r.get("borderline") for r in rows):
        s2 = summarise(rows, skip_borderline=True)
        console.print()
        console.print(
            f"Without the borderline tests: {s2.get('agree')}/{s2.get('total')} "
            f"({pct(ratio(s2.get('agree'), s2.get('total')))}). "
            "A big gap means the answer key itself is a judgement call.")
    return s


def cmd_check(args):
    all_rows = []
    for path in args.files:
        try:
            run_id, labels = load_labels(path)
        except (ValueError, OSError) as e:
            console.print(f"[red]{escape(str(e))}[/]")
            return 2
        run, results = get_results(run_id)
        if run is None:
            console.print(f"[red]{escape(path)}: run #{run_id} is not in the database[/]")
            return 2
        unknown = tuple(k for k in labels if k not in {r.get("case_id") for r in results})
        if unknown:
            console.print(f"[red]{escape(path)}: labels for tests not in run #{run_id}: {', '.join(unknown)}[/]")
            return 2
        console.print(f"{escape(path)}: run #{run_id} ({run.get('suite')}, judge {run.get('judge_model')}), {len(labels)} labels")
        all_rows.extend(compare(results, labels))
    console.print()
    s = show(tuple(all_rows))
    rate = ratio(s.get("agree"), s.get("total"))
    if args.min_agreement is not None and rate is not None and rate < args.min_agreement:
        console.print(f"[bold red]Agreement below {args.min_agreement:.0%}[/]")
        return 1
    return 0


def flatten(text, limit=300):
    one_line = " ".join(str(text or "").split())
    return one_line if len(one_line) <= limit else one_line[:limit] + "..."


def build_template(run_id, results):
    lines = [f"run: {run_id}", "labels:"]
    for r in results:
        auto = "PASS" if r.get("ok") else "FAIL"
        lines.append(f"  {r.get('case_id')}:")
        lines.append(f"    # automated verdict: {auto}")
        lines.append(f"    # answer: {flatten(r.get('output'))}")
        lines.append("    verdict: TODO")
        lines.append('    reason: ""')
        lines.append("    borderline: false")
    return "\n".join(lines) + "\n"


def cmd_template(args):
    run, results = get_results(args.run_id)
    if run is None:
        console.print(f"[red]Run #{args.run_id} not found[/]")
        return 2
    text = build_template(args.run_id, results)
    with open(args.out, "w", encoding="utf-8") as f:
        f.write(text)
    console.print(f"Wrote {escape(args.out)}. Read each answer, then replace TODO with pass or fail.")
    return 0


def main():
    parser = argparse.ArgumentParser(description="Measure how often automated verdicts agree with human labels")
    sub = parser.add_subparsers(dest="command", required=True)

    p_check = sub.add_parser("check", help="Compare labels files with the automated verdicts")
    p_check.add_argument("files", nargs="+", help="One or more labels YAML files")
    p_check.add_argument("--min-agreement", type=float, help="Exit with code 1 if agreement is below this (0-1)")
    p_check.set_defaults(func=cmd_check)

    p_tpl = sub.add_parser("template", help="Create a labels file to fill in for a run")
    p_tpl.add_argument("run_id", type=int)
    p_tpl.add_argument("--out", required=True, help="Where to write the labels file")
    p_tpl.set_defaults(func=cmd_template)

    args = parser.parse_args()
    return args.func(args)


if __name__ == "__main__":
    sys.exit(main())