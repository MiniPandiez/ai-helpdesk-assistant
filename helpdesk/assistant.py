"""The question-answering pipeline: retrieve articles, fill in the prompt, ask the model."""
from __future__ import annotations

import time
from dataclasses import dataclass
from pathlib import Path

from .kb import Retriever, Section, load_sections
from .models import Prompt, Request, load_prompt

KB_DIR = Path(__file__).resolve().parent.parent / "kb"


@dataclass
class Answer:
    question: str
    text: str
    hits: list[tuple[Section, float]]
    model: str
    prompt: str
    latency_ms: float
    input_tokens: int
    output_tokens: int
    stop_reason: str

    @property
    def top_score(self) -> float:
        return self.hits[0][1] if self.hits else 0.0


class Assistant:
    def __init__(self, model, prompt: Prompt | str = "v3", kb_dir: Path = KB_DIR, k: int = 3):
        self.model = model
        self.prompt = load_prompt(prompt) if isinstance(prompt, str) else prompt
        self.retriever = Retriever(load_sections(kb_dir))
        self.k = k

    def ask(self, question: str) -> Answer:
        hits = self.retriever.search(question, self.k)
        system, user = self.prompt.render(question, hits)
        t0 = time.perf_counter()
        c = self.model.complete(Request(question, hits, system, user))
        ms = (time.perf_counter() - t0) * 1000
        return Answer(question, c.text, hits, self.model.name, self.prompt.name, ms,
                      c.input_tokens, c.output_tokens, c.stop_reason)
