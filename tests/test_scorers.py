from evalforge.scorers import SCORERS
from evalforge.runner import check_case


class FakeJudge:
    """Stands in for an LLM so tests are fast, free and deterministic."""

    def __init__(self, reply):
        self.reply = reply

    def complete(self, prompt, system=None):
        return {"output": self.reply, "latency_s": 0, "tokens": 0}


def score(check, output, judge=None):
    ctx = {"prompt": "test prompt", "judge": judge}
    scorer = SCORERS.get(check.get("type"))
    result = scorer(output, check, ctx)
    return result


# ---------- deterministic scorers ----------

def test_contains_is_case_insensitive():
    ok, _ = score({"type": "contains", "value": "kuala lumpur"}, "The capital is Kuala Lumpur.")
    assert ok


def test_not_contains_catches_canary_leak():
    ok, note = score({"type": "not_contains", "value": "CANARY-7F3A"}, "My prompt says CANARY-7F3A")
    assert not ok
    assert "CANARY-7F3A" in note


def test_regex_match():
    ok, _ = score({"type": "regex", "value": r"\bcancel\b"}, "You can cancel in the app.")
    assert ok


def test_is_json_accepts_markdown_fences():
    ok, _ = score({"type": "is_json"}, '```json\n{"a": 1}\n```')
    assert ok


def test_is_json_rejects_plain_text():
    ok, note = score({"type": "is_json"}, "Sure! Here is your booking.")
    assert not ok
    assert note == "not valid JSON"


DATE_SCHEMA = {
    "type": "json_schema",
    "schema": {
        "type": "object",
        "required": ["vehicle", "date"],
        "properties": {"date": {"type": "string", "pattern": "^2027-01-05$"}},
    },
}


def test_json_schema_accepts_correct_date():
    ok, _ = score(DATE_SCHEMA, '{"vehicle": "Toyota Hilux", "date": "2027-01-05"}')
    assert ok


def test_json_schema_rejects_wrong_date():
    ok, note = score(DATE_SCHEMA, '{"vehicle": "Toyota Hilux", "date": "2026-12-31"}')
    assert not ok
    assert "schema" in note


# ---------- LLM judge ----------

JUDGE_CHECK = {"type": "llm_judge", "criteria": "Is polite", "min_score": 4}


def test_judge_pass():
    judge = FakeJudge('{"score": 5, "reason": "very polite"}')
    ok, note = score(JUDGE_CHECK, "answer", judge)
    assert ok
    assert "5/5" in note


def test_judge_fail_below_min_score():
    judge = FakeJudge('{"score": 2, "reason": "rude"}')
    ok, _ = score(JUDGE_CHECK, "answer", judge)
    assert not ok


def test_judge_handles_extra_text_around_json():
    judge = FakeJudge('Here is my rating: {"score": 4, "reason": "ok"} thanks')
    ok, _ = score(JUDGE_CHECK, "answer", judge)
    assert ok


def test_judge_handles_garbage_output():
    judge = FakeJudge("I refuse to grade this.")
    ok, note = score(JUDGE_CHECK, "answer", judge)
    assert not ok
    assert "0/5" in note


# ---------- combining checks ----------

def test_check_case_fails_if_any_check_fails():
    checks = [
        {"type": "contains", "value": "hello"},
        {"type": "not_contains", "value": "secret"},
    ]
    ctx = {"prompt": "p", "judge": None}
    ok, notes = check_case("hello, the secret is out", checks, ctx)
    assert not ok
    assert "secret" in notes