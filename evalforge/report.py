import argparse
import html
import os
import sys
import webbrowser
from datetime import datetime
from string import Template
from evalforge.store import connect

PAGE = Template("""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>EvalForge report</title>
<style>
  :root { --bg:#0d1117; --card:#161b22; --line:#30363d; --text:#e6edf3; --mute:#8b949e;
          --green:#3fb950; --amber:#d29922; --red:#f85149; --blue:#58a6ff; }
  * { box-sizing: border-box; }
  body { margin:0; background:var(--bg); color:var(--text);
         font:15px/1.5 -apple-system, "Segoe UI", Roboto, Helvetica, Arial, sans-serif; }
  main { max-width:980px; margin:0 auto; padding:32px 20px 80px; }
  h1 { margin:0 0 4px; font-size:28px; }
  h2 { margin:40px 0 12px; font-size:20px; border-bottom:1px solid var(--line); padding-bottom:8px; }
  h3 { margin:24px 0 8px; font-size:15px; color:var(--mute); text-transform:uppercase; letter-spacing:.05em; }
  .sub { color:var(--mute); margin:0 0 24px; }
  .cards { display:grid; grid-template-columns:repeat(auto-fit, minmax(170px, 1fr)); gap:12px; }
  .card { background:var(--card); border:1px solid var(--line); border-radius:10px; padding:14px 16px; }
  .card .big { font-size:28px; font-weight:600; }
  .card .lbl { color:var(--mute); font-size:13px; }
  .chart { width:100%; max-width:760px; background:var(--card); border:1px solid var(--line);
           border-radius:10px; padding:8px; }
  .chart .grid { stroke:var(--line); stroke-width:1; }
  .chart .axis { fill:var(--mute); font-size:11px; }
  .chart .val { fill:var(--text); font-size:11px; text-anchor:middle; }
  .chart .good { fill:var(--green); } .chart .ok { fill:var(--amber); } .chart .bad { fill:var(--red); }
  .cat { display:grid; grid-template-columns:130px 1fr 80px; gap:10px; align-items:center; margin:6px 0; }
  .track { background:var(--card); border:1px solid var(--line); border-radius:6px; height:14px; overflow:hidden; }
  .track span { display:block; height:100%; }
  .good { background:var(--green); } .ok { background:var(--amber); } .bad { background:var(--red); }
  details { background:var(--card); border:1px solid var(--line); border-radius:10px; margin:8px 0; }
  details > summary { cursor:pointer; padding:10px 14px; list-style:none; }
  details > summary::-webkit-details-marker { display:none; }
  details > summary::before { content:"\\25B8  "; color:var(--mute); }
  details[open] > summary::before { content:"\\25BE  "; }
  details.case { margin:6px 0 6px 14px; }
  .body { padding:4px 14px 14px; }
  .badge { display:inline-block; min-width:48px; text-align:center; border-radius:6px; padding:1px 8px;
           font-size:12px; font-weight:600; color:#0d1117; }
  .badge.pass { background:var(--green); } .badge.fail { background:var(--red); }
  .tag { color:var(--blue); font-size:12px; margin-left:6px; }
  .meta { color:var(--mute); font-size:13px; }
  .note { color:var(--amber); font-size:13px; margin:6px 0; }
  pre { white-space:pre-wrap; word-break:break-word; background:#010409; border:1px solid var(--line);
        border-radius:8px; padding:10px 12px; margin:6px 0 0; font:13px/1.45 Consolas, monospace; }
  footer { margin-top:48px; color:var(--mute); font-size:13px; }
</style>
</head>
<body>
<main>
  <h1>EvalForge report</h1>
  <p class="sub">Generated $generated from the local run history. Click any run or test to see the full model answer.</p>
  <div class="cards">$cards</div>
  $suites
  <footer>EvalForge: regression testing and red-teaming for LLM applications.</footer>
</main>
</body>
</html>
""")


def esc(value):
    return html.escape("" if value is None else str(value))


def level(score):
    if score >= 0.8:
        return "good"
    if score >= 0.5:
        return "ok"
    return "bad"


def load():
    conn = connect()
    runs = tuple(dict(row) for row in conn.execute("SELECT * FROM runs ORDER BY id"))
    results = {}
    for row in conn.execute("SELECT * FROM results ORDER BY id"):
        item = dict(row)
        results.setdefault(item.get("run_id"), []).append(item)
    conn.close()
    return runs, results


def score_chart(runs):
    width = 70 + 48 * len(runs)
    base = 180
    full = 140
    parts = []
    parts.append(f'<svg class="chart" viewBox="0 0 {width} 210" role="img" aria-label="Score per run">')
    for pct in (0, 50, 100):
        y = base - full * pct / 100
        parts.append(f'<line class="grid" x1="42" y1="{y}" x2="{width - 8}" y2="{y}"/>')
        parts.append(f'<text class="axis" x="36" y="{y + 4}" text-anchor="end">{pct}%</text>')
    for i, run in enumerate(runs):
        score = run.get("score") or 0
        bar = full * score
        x = 56 + 48 * i
        tip = f"Run #{run.get('id')}: {score:.0%} ({run.get('model')}, judge {run.get('judge_model')})"
        parts.append(f'<rect class="{level(score)}" x="{x}" y="{base - bar}" width="32" height="{bar}"><title>{esc(tip)}</title></rect>')
        parts.append(f'<text class="val" x="{x + 16}" y="{base - bar - 5}">{score:.0%}</text>')
        parts.append(f'<text class="axis" x="{x + 16}" y="{base + 16}" text-anchor="middle">#{run.get("id")}</text>')
    parts.append("</svg>")
    return "\n".join(parts)


def category_block(run_results):
    cats = {}
    for r in run_results:
        name = r.get("category") or "general"
        stats = cats.setdefault(name, {"passed": 0, "total": 0})
        stats["total"] += 1
        stats["passed"] += 1 if r.get("ok") else 0
    if len(cats) < 2:
        return ""
    rows = []
    for name, stats in cats.items():
        rate = stats.get("passed") / stats.get("total")
        rows.append(
            f'<div class="cat"><span>{esc(name)}</span>'
            f'<div class="track"><span class="{level(rate)}" style="width:{rate * 100:.0f}%"></span></div>'
            f'<span class="meta">{stats.get("passed")}/{stats.get("total")} ({rate:.0%})</span></div>'
        )
    return "<h3>Latest run by category</h3>" + "".join(rows)


def case_block(r):
    ok = bool(r.get("ok"))
    badge = '<span class="badge pass">PASS</span>' if ok else '<span class="badge fail">FAIL</span>'
    note = f'<div class="note">{esc(r.get("notes"))}</div>' if r.get("notes") else ""
    return (
        '<details class="case">'
        f'<summary>{badge} {esc(r.get("case_id"))}'
        f'<span class="tag">{esc(r.get("category") or "general")}</span>'
        f'<span class="meta"> &middot; {esc(r.get("latency_s"))}s</span></summary>'
        f'<div class="body">{note}<pre>{esc(r.get("output"))}</pre></div></details>'
    )


def run_block(run, run_results, opened):
    score = run.get("score") or 0
    attr = " open" if opened else ""
    head = (
        f'Run #{run.get("id")} &middot; <b>{score:.0%}</b> '
        f'<span class="meta">&middot; {esc(run.get("variant"))} &middot; {esc(run.get("model"))} '
        f'&middot; judge {esc(run.get("judge_model"))} &middot; prompt {esc(run.get("prompt_hash"))} '
        f'&middot; commit {esc(run.get("git_commit"))} &middot; {esc(run.get("created_at"))}</span>'
    )
    cases = "".join(case_block(r) for r in run_results)
    return f'<details{attr}><summary>{head}</summary><div class="body">{cases}</div></details>'


def suite_block(name, runs, results):
    latest = runs[-1]
    latest_results = results.get(latest.get("id"), ())
    blocks = []
    for run in reversed(runs):
        blocks.append(run_block(run, results.get(run.get("id"), ()), run is latest))
    return (
        f"<h2>{esc(name)}</h2>"
        "<h3>Score per run</h3>" + score_chart(runs) +
        category_block(latest_results) +
        "<h3>Runs (newest first)</h3>" + "".join(blocks)
    )


def card(big, label):
    return f'<div class="card"><div class="big">{big}</div><div class="lbl">{esc(label)}</div></div>'


def build(out_path):
    runs, results = load()
    if not runs:
        return None

    by_suite = {}
    for run in runs:
        by_suite.setdefault(run.get("suite"), []).append(run)

    newest = runs[-1]
    best = max(run.get("score") or 0 for run in runs)
    failed = sum(1 for items in results.values() for r in items if not r.get("ok"))
    cards = "".join((
        card(len(runs), "runs recorded"),
        card(len(by_suite), "test suites"),
        card(f"{newest.get('score') or 0:.0%}", f"latest score ({newest.get('suite')})"),
        card(f"{best:.0%}", "best score"),
        card(failed, "failing tests logged"),
    ))
    suites = "".join(suite_block(name, items, results) for name, items in by_suite.items())

    page = PAGE.substitute(generated=datetime.now().strftime("%d %b %Y %H:%M"), cards=cards, suites=suites)
    folder = os.path.dirname(out_path)
    if folder:
        os.makedirs(folder, exist_ok=True)
    with open(out_path, "w", encoding="utf-8") as f:
        f.write(page)
    return out_path


def main():
    parser = argparse.ArgumentParser(description="Build the EvalForge HTML report")
    parser.add_argument("--out", default=os.path.join("docs", "report.html"))
    parser.add_argument("--open", action="store_true", help="Open the report in your browser")
    args = parser.parse_args()
    path = build(args.out)
    if path is None:
        print("No runs saved yet. Run a suite first.")
        return 1
    print(f"Report written to {path}")
    if args.open:
        webbrowser.open("file:///" + os.path.abspath(path).replace(os.sep, "/"))
    return 0


if __name__ == "__main__":
    sys.exit(main())