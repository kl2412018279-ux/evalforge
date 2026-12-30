import pytest

from evalforge import rag_target
from evalforge import store
from evalforge.runner import run_case
from evalforge.check_report import (
    get_run_checks,
    show_report,
)


class FakeProvider:
    """Return a fixed answer without using Ollama."""

    def complete(self, prompt, system=None):
        return {
            "output": "Report the accident within 1 hour.",
            "latency_s": 0.01,
            "tokens": 10,
        }


def create_test_run(tmp_path, monkeypatch):
    """Create an evaluation in a temporary database."""

    monkeypatch.setattr(
        store,
        "DB_PATH",
        str(tmp_path / "report_test.db"),
    )

    case = {
        "id": "report-test",
        "prompt": "When must accidents be reported?",
        "checks": [
            {
                "type": "action_deadlines",
            },
            {
                "type": "contains",
                "value": "incident form",
            },
        ],
    }

    result = run_case(
        case,
        FakeProvider(),
        judge=None,
        system=None,
    )

    return store.save_run(
        "report-integration-test",
        "default",
        "fake-model",
        "fake-judge",
        None,
        [result],
    )


def test_report_loads_individual_checks(
    tmp_path,
    monkeypatch,
):
    run_id = create_test_run(
        tmp_path,
        monkeypatch,
    )

    run, rows = get_run_checks(run_id)

    assert run["suite"] == "report-integration-test"

    assert len(rows) == 2

    assert rows[0]["check_type"] == "action_deadlines"
    assert rows[0]["passed"] == 1

    assert rows[1]["check_type"] == "contains"
    assert rows[1]["passed"] == 0


def test_report_displays_pass_and_fail(
    tmp_path,
    monkeypatch,
    capsys,
):
    run_id = create_test_run(
        tmp_path,
        monkeypatch,
    )

    show_report(run_id)

    output = capsys.readouterr().out

    assert "action_deadlines" in output
    assert "contains" in output
    assert "PASS" in output
    assert "FAIL" in output


def test_missing_run_is_rejected(
    tmp_path,
    monkeypatch,
):
    monkeypatch.setattr(
        store,
        "DB_PATH",
        str(tmp_path / "missing_test.db"),
    )

    with pytest.raises(ValueError):
        get_run_checks(999)


def test_old_run_without_check_records(
    tmp_path,
    monkeypatch,
):
    monkeypatch.setattr(
        store,
        "DB_PATH",
        str(tmp_path / "legacy_test.db"),
    )

    result = {
        "id": "old-test",
        "ok": True,
        "notes": "",
        "output": "Hello",
        "latency_s": 0.1,
        "tokens": 5,
    }

    run_id = store.save_run(
        "legacy-report-test",
        "default",
        "fake-model",
        "fake-judge",
        None,
        [result],
    )

    run, rows = get_run_checks(run_id)

    assert len(rows) == 1
    assert rows[0]["check_type"] is None