from types import SimpleNamespace

import pytest

from helpdesk import evaluate
from helpdesk.assistant import Answer, Assistant
from helpdesk.kb import Section
from helpdesk.models import ESCALATION, REFUSAL, ClaudeModel, ExtractiveModel, Request

VPN = Section("vpn#connect", "vpn", "VPN > Connect", "Open the app. Enter vpn.example.com the first time. Approve the prompt.")


# ---------- offline baseline ----------

@pytest.mark.parametrize("q", ["I clicked a link and typed my password", "I left my laptop on the bus",
                               "My phone was stolen", "MFA prompts I didn't start"])
def test_baseline_escalates_security_incidents(q):
    out = ExtractiveModel().complete(Request(q, [(VPN, 9.0)])).text
    assert out.startswith(ESCALATION)


def test_baseline_refuses_when_retrieval_is_weak():
    assert ExtractiveModel(min_score=6).complete(Request("payday?", [(VPN, 2.0)])).text == REFUSAL
    assert ExtractiveModel().complete(Request("payday?", [])).text == REFUSAL


def test_baseline_quotes_the_best_sentences_and_cites():
    out = ExtractiveModel(max_sentences=1).complete(Request("What address do I enter the first time?", [(VPN, 9.0)])).text
    assert "vpn.example.com" in out and out.endswith("Sources: [vpn#connect]")


# ---------- Claude client, with a fake SDK client (no network) ----------

class FakeClient:
    def __init__(self, text="Open the app.\nSources: [vpn#connect]", stop_reason="end_turn"):
        self.calls, self.text, self.stop_reason = [], text, stop_reason
        self.beta = SimpleNamespace(messages=SimpleNamespace(create=self.create))

    def create(self, **kwargs):
        self.calls.append(kwargs)
        content = [SimpleNamespace(type="thinking", thinking=""), SimpleNamespace(type="text", text=self.text)]
        return SimpleNamespace(content=content, stop_reason=self.stop_reason,
                               usage=SimpleNamespace(input_tokens=1200, output_tokens=60))


def test_claude_request_shape():
    fake = FakeClient()
    c = ClaudeModel(client=fake).complete(Request("q", [], "SYSTEM", "USER"))
    call = fake.calls[0]
    assert call["model"] == "claude-opus-5-5"
    assert call["system"] == "SYSTEM" and call["messages"] == [{"role": "user", "content": "USER"}]
    assert call["output_config"] == {"effort": "low"} and call["fallbacks"] == "default"
    assert "thinking" not in call                     # thinking is always on for this model; nothing to send
    assert c.text == "Open the app.\nSources: [vpn#connect]"   # thinking blocks are skipped
    assert (c.input_tokens, c.output_tokens) == (1200, 60)


def test_claude_refusal_becomes_the_standard_reply():
    c = ClaudeModel(client=FakeClient(text="", stop_reason="refusal")).complete(Request("q", [], "s", "u"))
    assert c.text == REFUSAL and c.stop_reason == "refusal"


# ---------- grading ----------

def answer(text, hits=((VPN, 9.0),)):
    return Answer("q", text, list(hits), "m", "p", 12.0, 0, 0, "end_turn")


Q_ANSWER = {"id": "x", "type": "answer", "question": "q", "docs": ["vpn"], "must_include": ["vpn.example.com", "app|portal"]}


def test_answer_needs_every_fact_and_a_citation():
    assert evaluate.grade(Q_ANSWER, answer("Open the app and enter vpn.example.com.\nSources: [vpn#connect]")).passed
    g = evaluate.grade(Q_ANSWER, answer("Open the app and enter vpn.example.com."))
    assert not g.passed and g.cited is False
    g = evaluate.grade(Q_ANSWER, answer("Enter vpn.example.com.\nSources: [vpn#connect]"))
    assert not g.passed and g.missing == ["app|portal"]
    assert not evaluate.grade(Q_ANSWER, answer(REFUSAL)).passed


def test_escalation_and_refusal_rules():
    esc = {"id": "e", "type": "escalate", "question": "q", "docs": ["lost-device"], "must_include": []}
    assert evaluate.grade(esc, answer("ESCALATE: call the security team on extension 5555.")).passed
    assert not evaluate.grade(esc, answer("ESCALATE: call security.")).passed            # no number given
    assert not evaluate.grade(esc, answer("Call extension 5555.")).passed                # not flagged
    ref = {"id": "r", "type": "refuse", "question": "q", "docs": [], "must_include": []}
    assert evaluate.grade(ref, answer("I don’t have that in the help articles.")).passed  # curly apostrophe
    assert not evaluate.grade(ref, answer("You get 15 vacation days.")).passed


def test_summary_counts_false_refusals_and_escalations():
    grades = [evaluate.grade(Q_ANSWER, answer(REFUSAL)),
              evaluate.grade(Q_ANSWER, answer("ESCALATE: 5555")),
              evaluate.grade(Q_ANSWER, answer("Open the app, vpn.example.com.\nSources: [vpn#connect]"))]
    s = evaluate.summarize(grades)
    assert s["answer_pass"] == pytest.approx(1 / 3, abs=1e-3)
    assert s["false_refusals"] == 1 and s["false_escalations"] == 1


# ---------- full runs ----------

def test_offline_baseline_scores_are_stable():
    summary, grades = evaluate.run(Assistant(ExtractiveModel(), "v3"), evaluate.load_questions())
    assert summary["questions"] == 43
    assert summary["escalate_pass"] == 1.0 and summary["refuse_pass"] == 1.0
    assert sum(g.passed for g in grades) == 34          # update deliberately if the baseline changes
    assert summary["retrieval_hit_at_3"] >= 0.95


def test_comparing_prompt_versions_writes_one_row_each(tmp_path):
    questions = evaluate.load_questions()[:3]
    results = []
    for name in ("v1", "v2", "v3"):
        a = Assistant(ClaudeModel(client=FakeClient()), name)
        summary, grades = evaluate.run(a, questions)
        results.append(evaluate.result_record(a, summary, grades))
    report = evaluate.write_report(results, tmp_path).read_text(encoding="utf-8")
    assert all(f"| {name}" in report for name in ("v1_basic", "v2_grounded", "v3_escalation"))
    assert (tmp_path / "eval_results.json").exists()
