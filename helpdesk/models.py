"""Prompt templates and the two models that can answer: Claude, and an offline baseline.

The offline baseline needs no API key or network. It does not read the prompt; it
follows the same answer format with fixed rules (keyword escalation, a retrieval-score
threshold for refusing, and the best-matching sentences of the top article). It exists
so the pipeline and the graders can be tested anywhere, and as a floor that Claude and
each prompt version have to beat.
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field
from pathlib import Path

from .kb import Section, tokenize

PROMPT_DIR = Path(__file__).resolve().parent.parent / "prompts"
REFUSAL = "I don't have that in the help articles. Please contact the service desk on extension 4357."
ESCALATION = "ESCALATE: Contact the security team now on the 24/7 line, extension 5555, before anything else."
DEFAULT_CLAUDE_MODEL = "claude-opus-5-5"


@dataclass(frozen=True)
class Prompt:
    name: str
    system: str
    user: str

    def render(self, question: str, hits: list[tuple[Section, float]]) -> tuple[str, str]:
        context = "\n\n".join(f'<article id="{s.id}" title="{s.title}">\n{s.text}\n</article>' for s, _ in hits)
        return self.system, self.user.replace("{context}", context).replace("{question}", question)


def load_prompt(name: str, prompt_dir: Path = PROMPT_DIR) -> Prompt:
    matches = sorted(prompt_dir.glob(f"{name}*.txt"))
    if not matches:
        raise FileNotFoundError(f"no prompt named {name!r} in {prompt_dir}")
    text = matches[0].read_text(encoding="utf-8")
    m = re.search(r"### system\s*\n(.*?)\n### user\s*\n(.*)", text, re.S)
    if not m:
        raise ValueError(f"{matches[0].name} needs '### system' and '### user' sections")
    return Prompt(matches[0].stem, m.group(1).strip(), m.group(2).strip())


@dataclass
class Request:
    question: str
    hits: list[tuple[Section, float]]
    system: str = ""
    user: str = ""


@dataclass
class Completion:
    text: str
    input_tokens: int = 0
    output_tokens: int = 0
    stop_reason: str = "end_turn"
    extra: dict = field(default_factory=dict)


class ClaudeModel:
    """Calls Claude through the official Anthropic SDK.

    Credentials come from the environment (`ant auth login`, or ANTHROPIC_API_KEY).
    Server-side refusal fallback is turned on, so a request that the model declines
    is retried on a fallback model within the same call.
    """

    def __init__(self, model: str = DEFAULT_CLAUDE_MODEL, effort: str = "low", client=None):
        if client is None:
            import anthropic  # imported here so the offline mode works without the SDK
            client = anthropic.Anthropic()
        self.client, self.model, self.effort = client, model, effort
        self.name = f"{model} (effort {effort})"

    def complete(self, req: Request) -> Completion:
        resp = self.client.beta.messages.create(
            model=self.model,
            max_tokens=4000,
            system=req.system,
            messages=[{"role": "user", "content": req.user}],
            output_config={"effort": self.effort},
            betas=["server-side-fallback-2026-07-01"],
            fallbacks="default",
        )
        if resp.stop_reason == "refusal":
            return Completion(REFUSAL, resp.usage.input_tokens, resp.usage.output_tokens, "refusal")
        text = "".join(b.text for b in resp.content if b.type == "text").strip()
        return Completion(text, resp.usage.input_tokens, resp.usage.output_tokens, resp.stop_reason)


ESCALATE_PATTERNS = [
    r"\b(clicked|opened|entered|typed)\b.*\b(link|attachment|password)\b",
    r"\b(lost|left|stolen|stole|missing)\b.*\b(laptop|phone|device|computer|tablet)\b",
    r"\b(laptop|phone|device|computer|tablet)\b.*\b(lost|stolen|missing)\b",
    r"\b(didn't|did not|never)\b.*\b(start|request|wrote|write|send|sent)\b",
    r"\bsomeone else\b|\bhacked\b|\bcompromised\b",
]


class ExtractiveModel:
    """Offline baseline: no language model, just rules over the retrieved articles."""

    name = "offline extractive baseline"

    def __init__(self, min_score: float = 6.0, max_sentences: int = 3):
        self.min_score, self.max_sentences = min_score, max_sentences

    def complete(self, req: Request) -> Completion:
        q = req.question.lower()
        if any(re.search(p, q) for p in ESCALATE_PATTERNS):
            src = f"\nSources: [{req.hits[0][0].id}]" if req.hits else ""
            return Completion(ESCALATION + src)
        if not req.hits or req.hits[0][1] < self.min_score:
            return Completion(REFUSAL)
        section = req.hits[0][0]
        pieces = [p.strip(" -") for p in re.split(r"(?<=[.!?])\s+|\n+", section.text) if p.strip(" -|")]
        pieces = [re.sub(r"^\d+\.\s*", "", p).strip() for p in pieces if not p.startswith("|")]
        pieces = [p for p in pieces if p]
        qwords = set(tokenize(req.question))
        ranked = sorted(range(len(pieces)), key=lambda i: (-len(qwords & set(tokenize(pieces[i]))), i))
        keep = sorted(ranked[: self.max_sentences])
        return Completion(" ".join(pieces[i] for i in keep) + f"\nSources: [{section.id}]")
