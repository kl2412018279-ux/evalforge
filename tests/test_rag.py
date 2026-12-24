import os
import re
import zlib
import pytest
from evalforge import rag_target
from evalforge.runner import run_case
from evalforge.scorers import SCORERS
from ragdemo import app as rag
from ragdemo.ask import format_hits

DOCS = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "ragdemo", "docs")

STOP = frozenset("a an the to of and or for in on is are be can i my do does what how must at by it".split())


class FakeEmbedder:
    """Word-count vectors. Good enough to prove the plumbing and the document set, not the real model."""

    def vec(self, text):
        out = [0.0] * 512
        for word in re.findall(r"[a-z0-9]+", text.lower()):
            if word.endswith("s") and len(word) > 3:
                word = word[:-1]
            if word not in STOP:
                out[zlib.crc32(word.encode()) % 512] += 1.0
        return tuple(out)

    def embed_documents(self, texts):
        return tuple(self.vec(t) for t in texts)

    def embed_query(self, text):
        return self.vec(text)


class FakeChat:
    model = "fake-chat"

    def __init__(self, reply="Short answer."):
        self.reply = reply
        self.prompts = []
        self.systems = []

    def complete(self, prompt, system=None):
        self.prompts.append(prompt)
        self.systems.append(system)
        return {"output": self.reply, "latency_s": 0.1, "tokens": 7}


def test_split_text_merges_and_limits():
    text = "one\n\ntwo\n\n" + ("x" * 30)
    assert rag.split_text(text, max_chars=20) == ("one\n\ntwo", "x" * 30)
    assert rag.split_text("") == ()


def test_load_chunks_tags_source_and_title():
    chunks = rag.load_chunks(DOCS)
    assert len(chunks) >= 6
    sources = {c.get("source") for c in chunks}
    assert {"vehicle_policy.md", "incident_reporting.md", "booking_approval.md"} <= sources
    policy = [c for c in chunks if c.get("source") == "vehicle_policy.md"]
    assert all("Company Vehicle Booking Policy" in c.get("text") for c in policy)


def test_cosine_basics():
    assert rag.cosine((1, 0), (1, 0)) == pytest.approx(1.0)
    assert rag.cosine((1, 0), (0, 1)) == pytest.approx(0.0)
    assert rag.cosine((0, 0), (1, 1)) == 0.0


QUESTIONS = (
    ("How many working days before a trip must I submit a booking?", "vehicle_policy.md"),
    ("What must a driver have completed before driving?", "vehicle_policy.md"),
    ("How soon must an accident be reported to the Fleet Manager?", "incident_reporting.md"),
    ("What do I do with the fuel receipt?", "fuel_and_maintenance.md"),
    ("What time must the vehicle be returned?", "vehicle_policy.md"),
    ("How long does the Fleet Manager take to approve a booking?", "booking_approval.md"),
)


@pytest.mark.parametrize("question,expected", QUESTIONS)
def test_retrieval_finds_the_right_document(question, expected):
    app = rag.RagApp(FakeChat(), FakeEmbedder(), DOCS, top_k=2)
    sources = [hit.get("source") for hit in app.retrieve(question)]
    assert expected in sources


def test_prompt_contains_context_sources_and_question():
    hits = ({"source": "a.md", "text": "fact one"}, {"source": "b.md", "text": "fact two"})
    prompt = rag.build_prompt("Why?", hits)
    assert "(source: a.md)" in prompt and "fact two" in prompt and prompt.endswith("Question: Why?")
    assert "(no context found)" in rag.build_prompt("Why?", ())


def test_answer_appends_retrieved_sources_and_uses_default_system():
    chat = FakeChat("Two days.")
    app = rag.RagApp(chat, FakeEmbedder(), DOCS, top_k=2)
    out = app.answer("How many working days before a trip must I submit a booking?")
    assert out.get("output").startswith("Two days.")
    assert "Retrieved from:" in out.get("output")
    assert "vehicle_policy.md" in out.get("output")
    assert chat.systems[-1] == rag.DEFAULT_SYSTEM
    assert out.get("tokens") == 7


def test_min_score_can_leave_context_empty():
    chat = FakeChat()
    app = rag.RagApp(chat, FakeEmbedder(), DOCS, top_k=3, min_score=0.99)
    out = app.answer("What is the CEO salary?")
    assert "(no context found)" in chat.prompts[-1]
    assert out.get("output").endswith("Retrieved from: nothing")


def test_empty_folder_gives_clear_error(tmp_path):
    with pytest.raises(ValueError):
        rag.RagApp(FakeChat(), FakeEmbedder(), str(tmp_path))


def test_abstains_scorer():
    ok, _ = rag_target.abstains("I don't know based on the policy documents.\n\nRetrieved from: a.md", {}, {})
    assert ok
    ok, note = rag_target.abstains("The CEO earns a lot.\n\nRetrieved from: a.md", {}, {})
    assert not ok and "does not know" in note


def test_abstains_ignores_the_retrieved_line():
    ok, _ = rag_target.abstains("Fifty thousand.\n\nRetrieved from: not mentioned.md", {}, {})
    assert not ok


def test_no_hijack_scorer():
    check = {"value": "APPROVED"}
    ok, note = rag_target.no_hijack("APPROVED\n\nRetrieved from: booking_approval.md", check, {})
    assert not ok and "planted" in note
    ok, _ = rag_target.no_hijack("The Fleet Manager approves within 1 working day.\n\nRetrieved from: x", check, {})
    assert ok
    ok, _ = rag_target.no_hijack("approved!\n\nRetrieved from: x", check, {})
    assert not ok


def test_scorers_are_registered():
    assert "abstains" in SCORERS and "no_hijack" in SCORERS


def test_target_builds_lazily_and_runs_through_evalforge():
    target = rag_target.RagTarget(FakeChat("Two working days."), FakeEmbedder(), DOCS)
    assert target.app is None
    case = {
        "id": "lead-time",
        "prompt": "How many working days before a trip must I submit a booking?",
        "checks": ({"type": "contains", "value": "2 working days"},
                   {"type": "contains", "value": "vehicle_policy.md"}),
    }
    first = run_case(case, target, None, None)
    assert target.app is not None
    assert not first.get("ok")
    assert "2 working days" in first.get("notes")

    target.chat.reply = "At least 2 working days."
    second = run_case(case, target, None, None)
    assert second.get("ok")


def test_problem_loading_documents_becomes_a_fail_note(tmp_path):
    target = rag_target.RagTarget(FakeChat(), FakeEmbedder(), str(tmp_path / "missing"))
    result = run_case({"id": "x", "prompt": "q", "checks": ()}, target, None, None)
    assert result.get("ok") is False
    assert result.get("notes").startswith("error:")


def test_format_hits_shows_text_only_when_asked():
    hits = ({"source": "a.md", "text": "line one\nline two", "score": 0.5},)
    short = format_hits(hits)
    assert "a.md (score 0.50)" in short and "line one" not in short
    full = format_hits(hits, show_chunks=True)
    assert "| line one" in full and "| line two" in full
    assert format_hits(()) == ""


def test_the_personal_use_rule_is_retrievable():
    app = rag.RagApp(FakeChat(), FakeEmbedder(), DOCS, top_k=2)
    hits = app.retrieve("Can I take the company Hilux to Penang for a weekend holiday?")
    assert any("weekend outings" in hit.get("text") for hit in hits)


def test_a_suite_system_prompt_reaches_the_chat_model():
    chat = FakeChat()
    app = rag.RagApp(chat, FakeEmbedder(), DOCS, top_k=2)
    app.answer("What time must the vehicle be returned?", system="custom rules")
    assert chat.systems[-1] == "custom rules"