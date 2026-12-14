"""Log every answer, collect thumbs up/down feedback, and summarize how the assistant is doing.

The log is one JSON object per line, so it is easy to read, append to and load into
pandas or a spreadsheet. The summary points at what to fix next: questions the
articles didn't cover (articles to write) and answers people marked unhelpful.
"""
from __future__ import annotations

import json
import statistics
import uuid
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path

from .assistant import Answer
from .evaluate import is_escalation, is_refusal


class InteractionLog:
    def __init__(self, path: str | Path):
        self.path = Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True)

    def record(self, a: Answer, source: str = "ask") -> str:
        entry = {
            "id": uuid.uuid4().hex[:8],
            "time": datetime.now(timezone.utc).isoformat(timespec="seconds"),
            "source": source,
            "question": a.question,
            "model": a.model,
            "prompt": a.prompt,
            "outcome": "escalated" if is_escalation(a.text) else "refused" if is_refusal(a.text) else "answered",
            "top_article": a.hits[0][0].id if a.hits else None,
            "top_score": round(a.top_score, 2),
            "latency_ms": round(a.latency_ms, 1),
            "input_tokens": a.input_tokens,
            "output_tokens": a.output_tokens,
            "feedback": None,
        }
        with self.path.open("a", encoding="utf-8", newline="\n") as f:
            f.write(json.dumps(entry) + "\n")
        return entry["id"]

    def entries(self) -> list[dict]:
        if not self.path.exists():
            return []
        return [json.loads(l) for l in self.path.read_text(encoding="utf-8").splitlines() if l.strip()]

    def set_feedback(self, entry_id: str, value: str) -> bool:
        if value not in ("up", "down"):
            raise ValueError("feedback must be 'up' or 'down'")
        rows, found = self.entries(), False
        for r in rows:
            if r["id"] == entry_id:
                r["feedback"], found = value, True
        if found:
            self.path.write_text("".join(json.dumps(r) + "\n" for r in rows), encoding="utf-8", newline="\n")
        return found


def summarize_log(rows: list[dict], low_score: float = 6.0) -> dict:
    if not rows:
        return {"interactions": 0}
    outcomes = Counter(r["outcome"] for r in rows)
    rated = [r for r in rows if r["feedback"]]
    lat = sorted(r["latency_ms"] for r in rows)
    p95 = lat[min(len(lat) - 1, int(round(0.95 * (len(lat) - 1))))]
    return {
        "interactions": len(rows),
        "answered": outcomes["answered"],
        "refused": outcomes["refused"],
        "escalated": outcomes["escalated"],
        "median_latency_ms": round(statistics.median(lat), 1),
        "p95_latency_ms": p95,
        "rated": len(rated),
        "helpful_rate": round(sum(r["feedback"] == "up" for r in rated) / len(rated), 3) if rated else None,
        "top_articles": Counter(r["top_article"] for r in rows if r["outcome"] == "answered").most_common(5),
        "not_covered": [r["question"] for r in rows
                        if r["outcome"] == "refused" or (r["outcome"] == "answered" and r["top_score"] < low_score)],
        "marked_unhelpful": [r["question"] for r in rows if r["feedback"] == "down"],
    }


def format_summary(s: dict) -> str:
    if not s.get("interactions"):
        return "No interactions logged yet."
    lines = [
        f"Interactions: {s['interactions']} ({s['answered']} answered, {s['refused']} refused, {s['escalated']} escalated)",
        f"Latency: median {s['median_latency_ms']} ms, p95 {s['p95_latency_ms']} ms",
        f"Feedback: {s['rated']} rated" + (f", {s['helpful_rate']:.0%} helpful" if s["helpful_rate"] is not None else ""),
        "Most-used articles: " + ", ".join(f"{a} ({n})" for a, n in s["top_articles"]),
        "Not covered by the articles (consider writing these):",
        *[f"  - {q}" for q in s["not_covered"][:10]],
    ]
    if s["marked_unhelpful"]:
        lines += ["Marked unhelpful (review these answers):", *[f"  - {q}" for q in s["marked_unhelpful"][:10]]]
    return "\n".join(lines)
