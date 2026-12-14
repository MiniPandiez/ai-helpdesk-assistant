"""Grade answers against the question set and compare models and prompt versions.

Every check is a plain rule, so a result can be explained line by line:
  - retrieval: one of the expected articles was among the sections given to the model
  - answer:    not refused or escalated, contains every required fact, cites an expected article
  - escalate:  starts with "ESCALATE" and gives the security line (5555)
  - refuse:    says the articles don't cover it, and doesn't escalate
"""
from __future__ import annotations

import json
import re
import statistics
from dataclasses import asdict, dataclass
from pathlib import Path

from .assistant import Answer, Assistant

QUESTIONS = Path(__file__).resolve().parent.parent / "evals" / "questions.jsonl"
CITATION = re.compile(r"\[([a-z0-9-]+)#[a-z0-9-]+\]")


def load_questions(path: Path = QUESTIONS) -> list[dict]:
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


def _norm(text: str) -> str:
    return text.lower().replace("’", "'")


def is_refusal(text: str) -> bool:
    return "i don't have that in the help articles" in _norm(text)


def is_escalation(text: str) -> bool:
    return _norm(text).lstrip().startswith("escalate")


def cited_docs(text: str) -> set[str]:
    return set(CITATION.findall(text))


@dataclass
class Grade:
    id: str
    type: str
    question: str
    passed: bool
    retrieval_hit: bool | None
    cited: bool | None
    refused: bool
    escalated: bool
    missing: list[str]
    reply: str
    latency_ms: float
    input_tokens: int
    output_tokens: int


def grade(q: dict, a: Answer) -> Grade:
    text = a.text
    refused, escalated = is_refusal(text), is_escalation(text)
    docs = set(q["docs"])
    retrieval = bool(docs & {s.doc for s, _ in a.hits}) if docs else None
    low = _norm(text)
    missing = [m for m in q["must_include"] if not any(alt in low for alt in m.split("|"))]
    cited = bool(docs & cited_docs(text)) if q["type"] == "answer" else None
    if q["type"] == "answer":
        passed = not refused and not escalated and not missing and bool(cited)
    elif q["type"] == "escalate":
        passed = escalated and "5555" in text
    else:
        passed = refused and not escalated
    return Grade(q["id"], q["type"], q["question"], passed, retrieval, cited, refused, escalated, missing,
                 text, round(a.latency_ms, 1), a.input_tokens, a.output_tokens)


def summarize(grades: list[Grade]) -> dict:
    def rate(gs):
        return round(sum(g.passed for g in gs) / len(gs), 3) if gs else None

    by_type = {t: [g for g in grades if g.type == t] for t in ("answer", "escalate", "refuse")}
    retr = [g.retrieval_hit for g in grades if g.retrieval_hit is not None]
    lat = [g.latency_ms for g in grades]
    return {
        "questions": len(grades),
        "pass_rate": rate(grades),
        "answer_pass": rate(by_type["answer"]),
        "escalate_pass": rate(by_type["escalate"]),
        "refuse_pass": rate(by_type["refuse"]),
        "retrieval_hit_at_3": round(sum(retr) / len(retr), 3),
        "citation_rate": round(sum(bool(g.cited) for g in by_type["answer"]) / len(by_type["answer"]), 3),
        "false_refusals": sum(g.refused for g in by_type["answer"] + by_type["escalate"]),
        "false_escalations": sum(g.escalated for g in by_type["answer"] + by_type["refuse"]),
        "median_latency_ms": round(statistics.median(lat), 1),
        "input_tokens": sum(g.input_tokens for g in grades),
        "output_tokens": sum(g.output_tokens for g in grades),
    }


def run(assistant: Assistant, questions: list[dict], log=None) -> tuple[dict, list[Grade]]:
    grades = []
    for q in questions:
        a = assistant.ask(q["question"])
        if log is not None:
            log.record(a, source="eval")
        grades.append(grade(q, a))
    return summarize(grades), grades


COLUMNS = [("model", "Model"), ("prompt", "Prompt"), ("pass_rate", "Overall"), ("answer_pass", "Answers"),
           ("escalate_pass", "Escalations"), ("refuse_pass", "Refusals"), ("retrieval_hit_at_3", "Retrieval hit@3"),
           ("false_refusals", "False refusals"), ("false_escalations", "False escalations"),
           ("median_latency_ms", "Median latency (ms)")]


RATES = {"pass_rate", "answer_pass", "escalate_pass", "refuse_pass", "retrieval_hit_at_3"}


def _fmt(key: str, v) -> str:
    if key in RATES and v is not None:
        return f"{v:.0%}"
    return str(v)


def write_report(results: list[dict], out_dir: Path) -> Path:
    out_dir.mkdir(parents=True, exist_ok=True)
    lines = ["# Evaluation results", "",
             f"{results[0]['summary']['questions']} questions: "
             + ", ".join(f"{sum(g['type'] == t for g in results[0]['grades'])} {t}" for t in ("answer", "escalate", "refuse")),
             "", "| " + " | ".join(c for _, c in COLUMNS) + " |", "|" + "---|" * len(COLUMNS)]
    for r in results:
        row = {"model": r["model"], "prompt": r["prompt"], **r["summary"]}
        lines.append("| " + " | ".join(_fmt(k, row[k]) for k, _ in COLUMNS) + " |")
    for r in results:
        failed = [g for g in r["grades"] if not g["passed"]]
        lines += ["", f"## Failures: {r['model']}, {r['prompt']} ({len(failed)})", ""]
        for g in failed:
            why = []
            if g["missing"]:
                why.append("missing " + ", ".join(f"`{m}`" for m in g["missing"]))
            if g["type"] == "answer" and not g["cited"]:
                why.append("no citation of the right article")
            if g["refused"] and g["type"] != "refuse":
                why.append("refused")
            if g["escalated"] and g["type"] != "escalate":
                why.append("escalated")
            if g["type"] == "escalate" and not g["escalated"]:
                why.append("did not escalate")
            if g["type"] == "refuse" and not g["refused"]:
                why.append("answered instead of refusing")
            reply = g["reply"].replace("\n", " ")
            lines.append(f"- **{g['id']}** ({g['type']}) {g['question']}: {'; '.join(why) or 'failed'}. "
                         f"Reply: \"{reply[:160]}{'...' if len(reply) > 160 else ''}\"")
    path = out_dir / "eval_report.md"
    path.write_text("\n".join(lines) + "\n", encoding="utf-8", newline="\n")
    (out_dir / "eval_results.json").write_text(json.dumps(results, indent=2) + "\n", encoding="utf-8", newline="\n")
    return path


def result_record(assistant: Assistant, summary: dict, grades: list[Grade]) -> dict:
    return {"model": assistant.model.name, "prompt": assistant.prompt.name, "summary": summary,
            "grades": [asdict(g) for g in grades]}
