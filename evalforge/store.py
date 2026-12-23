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
    tokens INTEGER
);
"""


def connect():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    conn.executescript(SCHEMA)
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
    passed = sum(1 for r in results if r["ok"])
    avg_latency = sum(r["latency_s"] for r in results) / total if total else 0
    tokens = sum(r["tokens"] for r in results)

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
        """INSERT INTO results (run_id, case_id, ok, notes, output, latency_s, tokens)
           VALUES (?, ?, ?, ?, ?, ?, ?)""",
        [(run_id, r["id"], int(r["ok"]), r["notes"], r["output"], r["latency_s"], r["tokens"])
         for r in results],
    )
    conn.commit()
    conn.close()
    return run_id