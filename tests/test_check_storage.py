from evalforge import rag_target
from evalforge.runner import run_case
from evalforge import store


class FakeProvider:
    """Return a predefined answer without Ollama."""

    def __init__(self, output):
        self.output = output

    def complete(self, prompt, system=None):
        return {
            "output": self.output,
            "latency_s": 0.01,
            "tokens": 10,
        }


def make_case():
    return {
        "id": "storage-test",
        "prompt": "Explain accident reporting.",
        "checks": [
            {"type": "action_deadlines"},
            {
                "type": "contains",
                "value": "incident form",
            },
        ],
    }


def test_individual_checks_saved(tmp_path, monkeypatch):
    # Use a temporary database.
    # Never modify the user's real evaluation history.

    monkeypatch.setattr(
        store,
        "DB_PATH",
        str(tmp_path / "test_evalforge.db"),
    )

    result = run_case(
        make_case(),
        FakeProvider(
            "Report the accident within 1 hour."
        ),
        judge=None,
        system=None,
    )

    # One check should pass.
    # One check should fail.

    assert result["ok"] is False
    assert len(result["check_results"]) == 2

    run_id = store.save_run(
        "storage-integration-test",
        "default",
        "fake-model",
        "fake-judge",
        None,
        [result],
    )

    conn = store.connect()

    try:
        saved = conn.execute(
            """
            SELECT id, ok
            FROM results
            WHERE run_id = ?
            """,
            (run_id,),
        ).fetchone()

        assert saved is not None
        assert saved["ok"] == 0

        checks = store.get_check_results(
            saved["id"]
        )

        assert len(checks) == 2

        assert checks[0]["type"] == "action_deadlines"
        assert checks[0]["passed"] is True

        assert checks[1]["type"] == "contains"
        assert checks[1]["passed"] is False

    finally:
        conn.close()


def test_old_results_without_checks(tmp_path, monkeypatch):
    """Older callers must remain supported."""

    monkeypatch.setattr(
        store,
        "DB_PATH",
        str(tmp_path / "old_evalforge.db"),
    )

    result = {
        "id": "old-test",
        "category": "general",
        "ok": True,
        "notes": "",
        "output": "Hello",
        "latency_s": 0.1,
        "tokens": 5,
    }

    run_id = store.save_run(
        "legacy-test",
        "default",
        "fake-model",
        "fake-judge",
        None,
        [result],
    )

    conn = store.connect()

    try:
        saved = conn.execute(
            """
            SELECT id
            FROM results
            WHERE run_id = ?
            """,
            (run_id,),
        ).fetchone()

        assert saved is not None

        checks = store.get_check_results(
            saved["id"]
        )

        assert checks == ()

    finally:
        conn.close()