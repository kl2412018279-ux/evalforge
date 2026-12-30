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

CREATE TABLE IF NOT EXISTS check_results (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    result_id INTEGER NOT NULL
        REFERENCES results(id),
    check_type TEXT NOT NULL,
    passed INTEGER NOT NULL,
    note TEXT
);

CREATE INDEX IF NOT EXISTS idx_check_results_result
ON check_results(result_id);
"""


def connect():
    """
    Connect to the local SQLite database.

    Create missing tables automatically.

    Preserve existing evaluation history.
    """

    conn = sqlite3.connect(DB_PATH)

    conn.row_factory = sqlite3.Row

    conn.execute("PRAGMA foreign_keys = ON")

    conn.executescript(SCHEMA)

    # Support older databases that do not
    # have the category column.

    columns = tuple(
        row["name"]
        for row in conn.execute(
            "PRAGMA table_info(results)"
        )
    )

    if "category" not in columns:
        conn.execute(
            "ALTER TABLE results "
            "ADD COLUMN category TEXT"
        )

        conn.commit()

    return conn


def git_commit():
    """Return the current Git commit identifier."""

    try:
        out = subprocess.run(
            [
                "git",
                "rev-parse",
                "--short",
                "HEAD",
            ],
            capture_output=True,
            text=True,
            check=True,
        )

        return out.stdout.strip()

    except Exception:
        return "unknown"


def prompt_hash(system):
    """
    Create a short fingerprint of
    the system prompt.
    """

    text = system or ""

    return hashlib.sha256(
        text.encode("utf-8")
    ).hexdigest()[:8]


def save_run(
    suite_name,
    variant,
    model,
    judge_model,
    system,
    results,
):
    """
    Save an evaluation run.

    Preserves existing run and result storage.

    Additionally saves individual scorer
    results when available.

    Older callers without check_results
    remain supported.
    """

    total = len(results)

    passed = sum(
        1
        for result in results
        if result.get("ok")
    )

    avg_latency = (
        sum(
            result.get("latency_s") or 0
            for result in results
        ) / total
        if total
        else 0
    )

    tokens = sum(
        result.get("tokens") or 0
        for result in results
    )

    score = (
        passed / total
        if total
        else 0
    )

    conn = connect()

    try:
        # Save the overall evaluation run.

        cur = conn.execute(
            """
            INSERT INTO runs (
                created_at,
                suite,
                variant,
                model,
                judge_model,
                prompt_hash,
                git_commit,
                score,
                passed,
                total,
                avg_latency,
                total_tokens
            )
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                datetime.now().strftime(
                    "%Y-%m-%d %H:%M"
                ),
                suite_name,
                variant,
                model,
                judge_model,
                prompt_hash(system),
                git_commit(),
                score,
                passed,
                total,
                round(avg_latency, 2),
                tokens,
            ),
        )

        run_id = cur.lastrowid

        # Save each test result individually.

        for result in results:

            result_cur = conn.execute(
                """
                INSERT INTO results (
                    run_id,
                    case_id,
                    ok,
                    notes,
                    output,
                    latency_s,
                    tokens,
                    category
                )
                VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    run_id,
                    result.get("id"),
                    int(bool(result.get("ok"))),
                    result.get("notes"),
                    result.get("output"),
                    result.get("latency_s"),
                    result.get("tokens"),
                    result.get(
                        "category",
                        "general",
                    ),
                ),
            )

            result_id = result_cur.lastrowid

            # New feature:
            # Save individual scorer outcomes.
            #
            # Older results may not contain
            # this field. That is supported.

            checks = (
                result.get("check_results")
                or ()
            )

            for check in checks:

                conn.execute(
                    """
                    INSERT INTO check_results (
                        result_id,
                        check_type,
                        passed,
                        note
                    )
                    VALUES (?, ?, ?, ?)
                    """,
                    (
                        result_id,
                        check.get("type"),
                        int(
                            bool(check.get("passed"))
                        ),
                        check.get("note", ""),
                    ),
                )

        # Save everything together.
        # If an error occurs, roll back
        # the incomplete run.

        conn.commit()

        return run_id

    except Exception:
        conn.rollback()
        raise

    finally:
        conn.close()


def get_check_results(result_id):
    """
    Retrieve individual scorer outcomes
    for one saved test result.
    """

    conn = connect()

    try:
        rows = conn.execute(
            """
            SELECT
                check_type,
                passed,
                note
            FROM check_results
            WHERE result_id = ?
            ORDER BY id
            """,
            (result_id,),
        ).fetchall()

        return tuple(
            {
                "type": row["check_type"],
                "passed": bool(row["passed"]),
                "note": row["note"],
            }
            for row in rows
        )

    finally:
        conn.close()