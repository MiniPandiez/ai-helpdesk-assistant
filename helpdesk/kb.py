"""Load the help articles and split them into sections, and find the best sections for a question.

Retrieval is BM25, written out here so every step can be tested and explained:
a section scores higher when it contains the question's words, especially words
that are rare across the knowledge base, with a penalty for very long sections.
"""
from __future__ import annotations

import math
import re
from collections import Counter
from dataclasses import dataclass
from pathlib import Path

STOPWORDS = set("""
a about after again all am an and any are as at be been before being but by can cannot
could did do does doing don't for from had has have having how i i'm if in into is it
it's its just me my myself no not of on or our out over own same should so some still such
than that the their them then there these they this those through to too under until up
very was we were what when where which while who why will with won't would you your yours
""".split())


@dataclass(frozen=True)
class Section:
    id: str          # "vpn#the-vpn-won-t-connect"
    doc: str         # "vpn"
    title: str       # "VPN > The VPN won't connect"
    text: str


def slug(s: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", s.lower()).strip("-")


def stem(word: str) -> str:
    """A very small stemmer: enough to match 'connects', 'connected' and 'connecting'."""
    for suffix in ("ing", "ed", "es", "s"):
        if len(word) > len(suffix) + 3 and word.endswith(suffix):
            return word[: -len(suffix)]
    return word


def tokenize(text: str) -> list[str]:
    words = re.findall(r"[a-z0-9]+(?:'[a-z]+)?", text.lower())
    return [stem(w) for w in words if w not in STOPWORDS and len(w) > 1]


def load_sections(kb_dir: str | Path) -> list[Section]:
    sections = []
    for path in sorted(Path(kb_dir).glob("*.md")):
        if path.name.lower() == "readme.md":
            continue
        doc = path.stem
        lines = path.read_text(encoding="utf-8").splitlines()
        doc_title = next((l[2:].strip() for l in lines if l.startswith("# ")), doc)
        intro, heading, body = [], None, []

        def flush():
            if heading and "".join(body).strip():
                text = "\n".join(body).strip()
                sections.append(Section(f"{doc}#{slug(heading)}", doc, f"{doc_title} > {heading}", text))

        for line in lines:
            if line.startswith("## "):
                flush()
                heading, body = line[3:].strip(), []
            elif heading is None:
                if not line.startswith("# "):
                    intro.append(line)
            else:
                body.append(line)
        flush()
        if "".join(intro).strip():
            sections.append(Section(f"{doc}#overview", doc, f"{doc_title} > Overview", "\n".join(intro).strip()))
    return sections


class Retriever:
    def __init__(self, sections: list[Section], k1: float = 1.5, b: float = 0.75):
        self.sections = sections
        self.k1, self.b = k1, b
        # the title counts as part of the section, twice, since a heading says what the section is about
        self.docs = [tokenize(s.title + " " + s.title + " " + s.text) for s in sections]
        self.tf = [Counter(d) for d in self.docs]
        self.avg_len = sum(len(d) for d in self.docs) / len(self.docs)
        df = Counter(t for d in self.docs for t in set(d))
        n = len(self.docs)
        self.idf = {t: math.log(1 + (n - f + 0.5) / (f + 0.5)) for t, f in df.items()}

    def score(self, query: str) -> list[float]:
        q = tokenize(query)
        scores = []
        for tf, d in zip(self.tf, self.docs):
            s = 0.0
            for t in q:
                f = tf.get(t, 0)
                if f:
                    s += self.idf[t] * f * (self.k1 + 1) / (f + self.k1 * (1 - self.b + self.b * len(d) / self.avg_len))
            scores.append(s)
        return scores

    def search(self, query: str, k: int = 3) -> list[tuple[Section, float]]:
        scores = self.score(query)
        order = sorted(range(len(scores)), key=lambda i: (-scores[i], self.sections[i].id))
        return [(self.sections[i], scores[i]) for i in order[:k] if scores[i] > 0]
