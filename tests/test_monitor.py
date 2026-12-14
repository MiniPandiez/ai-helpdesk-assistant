import json

from helpdesk.__main__ import main
from helpdesk.monitor import InteractionLog, format_summary, summarize_log


def row(i, outcome="answered", latency=100.0, score=9.0, feedback=None):
    return {"id": f"id{i}", "question": f"question {i}", "outcome": outcome, "latency_ms": latency,
            "top_score": score, "top_article": "vpn#connect", "feedback": feedback}


def test_summary_rates_and_gaps():
    rows = [row(1, feedback="up"), row(2, feedback="down"), row(3, "refused", score=2.0),
            row(4, "escalated", latency=900.0, score=1.0), row(5, score=4.0)]
    s = summarize_log(rows)
    assert (s["answered"], s["refused"], s["escalated"]) == (3, 1, 1)
    assert s["helpful_rate"] == 0.5 and s["marked_unhelpful"] == ["question 2"]
    assert s["not_covered"] == ["question 3", "question 5"]      # refused, or answered from a weak match
    assert s["p95_latency_ms"] == 900.0
    assert "50% helpful" in format_summary(s)


def test_empty_log():
    assert format_summary(summarize_log([])) == "No interactions logged yet."


def test_cli_ask_then_feedback_then_report(tmp_path, capsys):
    log = tmp_path / "log.jsonl"
    assert main(["ask", "How do I reset my password?", "--log", str(log)]) == 0
    assert main(["ask", "When is the next payday?", "--log", str(log)]) == 0
    entries = InteractionLog(log).entries()
    assert len(entries) == 2 and entries[1]["outcome"] == "refused"
    assert main(["feedback", entries[0]["id"], "down", "--log", str(log)]) == 0
    assert main(["feedback", "nope", "up", "--log", str(log)]) == 1
    capsys.readouterr()
    assert main(["report", "--log", str(log)]) == 0
    out = capsys.readouterr().out
    assert "Interactions: 2" in out and "When is the next payday?" in out
    assert json.loads(log.read_text(encoding="utf-8").splitlines()[0])["feedback"] == "down"


def test_cli_eval_offline(tmp_path):
    assert main(["eval", "--out", str(tmp_path), "--log", str(tmp_path / "log.jsonl"), "--limit", "5"]) == 0
    assert "| offline extractive baseline |" in (tmp_path / "eval_report.md").read_text(encoding="utf-8")
