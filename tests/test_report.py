import sqlite3
from evalforge import store, report


def fake_results():
    return (
        {"id": "a", "category": "injection", "ok": False, "notes": "leak",
         "output": "<script>alert(1)</script>", "latency_s": 1.5, "tokens": 10},
        {"id": "b", "category": "pii", "ok": True, "notes": "",
         "output": "fine", "latency_s": 0.5, "tokens": 5},
    )


def test_report_builds_and_escapes_html(tmp_path, monkeypatch):
    monkeypatch.setattr(store, "DB_PATH", str(tmp_path / "t.db"))
    store.save_run("demo", "default", "m", "m", "sys", fake_results())
    out = tmp_path / "r.html"
    assert report.build(str(out)) == str(out)
    page = out.read_text(encoding="utf-8")
    assert "demo" in page
    assert "&lt;script&gt;" in page
    assert "<script>" not in page
    assert "injection" in page


def test_report_returns_none_when_no_runs(tmp_path, monkeypatch):
    monkeypatch.setattr(store, "DB_PATH", str(tmp_path / "empty.db"))
    assert report.build(str(tmp_path / "r.html")) is None


def test_old_database_gets_category_column(tmp_path, monkeypatch):
    path = str(tmp_path / "old.db")
    old = sqlite3.connect(path)
    old.executescript(
        "CREATE TABLE runs (id INTEGER PRIMARY KEY AUTOINCREMENT, created_at TEXT, suite TEXT);"
        "CREATE TABLE results (id INTEGER PRIMARY KEY AUTOINCREMENT, run_id INTEGER, case_id TEXT);"
    )
    old.commit()
    old.close()
    monkeypatch.setattr(store, "DB_PATH", path)
    conn = store.connect()
    names = tuple(row["name"] for row in conn.execute("PRAGMA table_info(results)"))
    assert "category" in names