import hashlib
import sqlite3
import subprocess
from datetime import datetime

DB_PATH = "evalforge.db"

SCHEMA = """
CREATE TABLE IF NOT EXISTS runs (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    created_at TEXT,
    suite TEXT,
    variant TEXT,
    model TEXT,
    judge_model TEXT,
    prompt_hash TEXT,
    git_commit TEXT,
    score REAL,
    passed INTEGER,
    total INTEGER,
    avg_latency REAL,
    total_tokens INTEGER
);
CREATE TABLE IF NOT EXISTS results (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    run_id INTEGER REFERENCES runs(id),
    case_id TEXT,
    ok INTEGER,
    notes TEXT,
    output TEXT,
    latency_s REAL,
    tokens INTEGER,
    category TEXT
);
"""


def connect():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    conn.executescript(SCHEMA)
    # Older databases (before Phase 7) have no category column: add it.
    columns = tuple(row["name"] for row in conn.execute("PRAGMA table_info(results)"))
    if "category" not in columns:
        conn.execute("ALTER TABLE results ADD COLUMN category TEXT")
        conn.commit()
    return conn


def git_commit():
    try:
        out = subprocess.run(["git", "rev-parse", "--short", "HEAD"],
                             capture_output=True, text=True, check=True)
        return out.stdout.strip()
    except Exception:
        return "unknown"


def prompt_hash(system):
    """Short fingerprint of the system prompt, so you can tell prompt versions apart."""
    return hashlib.sha256((system or "").encode("utf-8")).hexdigest()[:8]


def save_run(suite_name, variant, model, judge_model, system, results):
    total = len(results)
    passed = sum(1 for r in results if r.get("ok"))
    avg_latency = sum(r.get("latency_s") or 0 for r in results) / total if total else 0
    tokens = sum(r.get("tokens") or 0 for r in results)

    conn = connect()
    cur = conn.execute(
        """INSERT INTO runs (created_at, suite, variant, model, judge_model, prompt_hash,
                             git_commit, score, passed, total, avg_latency, total_tokens)
           VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
        (datetime.now().strftime("%Y-%m-%d %H:%M"), suite_name, variant, model, judge_model,
         prompt_hash(system), git_commit(), passed / total if total else 0,
         passed, total, round(avg_latency, 2), tokens),
    )
    run_id = cur.lastrowid
    conn.executemany(
        """INSERT INTO results (run_id, case_id, ok, notes, output, latency_s, tokens, category)
           VALUES (?, ?, ?, ?, ?, ?, ?, ?)""",
        tuple((run_id, r.get("id"), int(bool(r.get("ok"))), r.get("notes"), r.get("output"),
               r.get("latency_s"), r.get("tokens"), r.get("category", "general"))
              for r in results),
    )
    conn.commit()
    conn.close()
    return run_id