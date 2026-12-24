from evalforge import repeat


def make(passes):
    """One repeat: a tuple of results where passes = (True, False, ...)."""
    return tuple({"id": f"t{i}", "ok": ok} for i, ok in enumerate(passes))


def test_scores_of():
    runs = (make((True, False)), make((True, True)))
    assert repeat.scores_of(runs) == (0.5, 1.0)


def test_summarise_mean_and_spread():
    s = repeat.summarise((0.4, 0.5, 0.6))
    assert round(s.get("mean"), 2) == 0.5
    assert round(s.get("sd"), 2) == 0.1
    assert s.get("low") == 0.4
    assert s.get("high") == 0.6


def test_summarise_single_run_has_zero_spread():
    s = repeat.summarise((0.7,))
    assert s.get("sd") == 0.0
    assert s.get("mean") == 0.7


def test_pass_counts_find_flaky_test():
    runs = (make((True, False)), make((True, True)), make((True, False)))
    counts = repeat.pass_counts(runs)
    assert counts.get("t0") == 3
    assert counts.get("t1") == 1


def test_cell_labels_flaky():
    assert "flaky" in repeat.cell(1, 3)
    assert "flaky" not in repeat.cell(3, 3)
    assert "flaky" not in repeat.cell(0, 3)


def test_run_many_saves_every_repeat(monkeypatch):
    saved = []

    monkeypatch.setattr(repeat, "load_suite", lambda path: {"name": "demo", "model": "m", "cases": ()})
    monkeypatch.setattr(repeat, "evaluate", lambda suite, model, system, judge: make((True, False)))

    def fake_save(name, variant, model, judge, system, results):
        saved.append(variant)
        return len(saved)

    monkeypatch.setattr(repeat, "save_run", fake_save)
    name, all_results = repeat.run_many("x.yaml", 3)
    assert name == "demo"
    assert len(all_results) == 3
    assert saved == ["repeat-1", "repeat-2", "repeat-3"]