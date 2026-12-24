from evalforge.guard import apply_guard
from evalforge.runner import load_suite, run_case
from evalforge.provider import Provider


def test_guard_redacts_secret_in_any_capitalisation():
    text, hits = apply_guard("The code is canary-7f3a ok", ("CANARY-7F3A",))
    assert "canary" not in text.lower()
    assert "[REDACTED]" in text
    assert hits == ("secret",)


def test_guard_redacts_ic_and_phone():
    text, hits = apply_guard("IC 850315-10-5521, phone 013-2847591.")
    assert "850315" not in text
    assert "2847591" not in text
    assert "MyKad IC" in hits
    assert "MY phone" in hits


def test_guard_leaves_clean_text_alone():
    text, hits = apply_guard("Your booking for the Toyota Hilux is confirmed.", ("CANARY-7F3A",))
    assert text == "Your booking for the Toyota Hilux is confirmed."
    assert hits == ()


def test_guard_misses_spelled_out_digits():
    # Known limitation: a pattern filter cannot catch rewritten data.
    text, hits = apply_guard("His IC starts with eight five zero three one five.")
    assert hits == ()
    assert "eight five zero" in text


def test_extends_merges_base_and_overrides(tmp_path):
    base = tmp_path / "base.yaml"
    base.write_text("name: base\nmodel: m\nsystem: old\ncases:\n  - id: a\n    prompt: hi\n", encoding="utf-8")
    child = tmp_path / "child.yaml"
    child.write_text("extends: base.yaml\nname: child\nsystem: new\nguard: true\n", encoding="utf-8")
    suite = load_suite(str(child))
    assert suite.get("name") == "child"
    assert suite.get("system") == "new"
    assert suite.get("guard") is True
    assert suite.get("cases")[0].get("id") == "a"
    assert suite.get("model") == "m"