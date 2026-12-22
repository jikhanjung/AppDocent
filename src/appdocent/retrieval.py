"""Lexical search over topic examples and manual sections.

Both use character n-grams, which need no Korean morphological analyser, plus the
bundle's synonyms.
"""

from __future__ import annotations

import math
import re
import unicodedata
from collections import Counter

# Question wording that says nothing about the subject.
_FILLER = re.compile(
    r"어떻게|어떡해|어디서|어디에|무엇|뭐야|뭔가요|뭐예요|뭐지|무슨|하나요|되나요|인가요|있나요|있어요|있어|해줘|해요|하는 법|방법|"
    r"하고 싶어|싶어|하려면|려면|알려줘|설명해줘|입니까|습니까|\b(?:how|what|why|do|does|can|is|are|the|to|i|my|a|an|this|it)\b"
)


def normalize(text: str) -> str:
    text = unicodedata.normalize("NFKC", text).lower()
    return "".join(ch for ch in text if ch.isalnum() or ch == "-")


class _Features:
    def __init__(self, synonyms: dict[str, list[str]] | None):
        self._synonyms = {c: [normalize(w) for w in words] for c, words in (synonyms or {}).items()}

    def __call__(self, text: str, question: bool = False) -> Counter[str]:
        if question:
            # Keep the wording when it is all there is, such as "뭐야?".
            text = _FILLER.sub(" ", unicodedata.normalize("NFKC", text).lower()).strip() or text
        text = normalize(text)
        grams = Counter(text[i : i + n] for n in (2, 3, 4) for i in range(len(text) - n + 1))
        # "#" never survives normalize(), so a concept cannot collide with an n-gram.
        grams.update(f"#{c}" for c, words in self._synonyms.items() if any(w in text for w in words))
        return grams


def _weight(gram: str, concept_weight: float) -> float:
    return concept_weight if gram[0] == "#" else 1.0


class ExampleIndex:
    """Cosine similarity to short example questions; a topic scores as its best example."""

    CONCEPT_WEIGHT = 3.0

    def __init__(self, examples: dict[str, list[str]], synonyms: dict[str, list[str]] | None = None):
        self._features = _Features(synonyms)
        docs = [(key, self._features(text, question=True)) for key, texts in examples.items() for text in texts]
        df = Counter(gram for _, grams in docs for gram in grams)
        self._unseen = math.log(1 + len(docs)) + 1
        self._idf = {gram: math.log((1 + len(docs)) / (1 + n)) + 1 for gram, n in df.items()}
        self._docs = [(key, self._vector(grams)) for key, grams in docs]

    def _vector(self, grams: Counter[str]) -> dict[str, float]:
        # Unseen n-grams stay in the norm, so an unrelated question scores low.
        weights = {
            g: (1 + math.log(n)) * self._idf.get(g, self._unseen) * _weight(g, self.CONCEPT_WEIGHT)
            for g, n in grams.items()
        }
        norm = math.sqrt(sum(w * w for w in weights.values())) or 1.0
        return {g: w / norm for g, w in weights.items()}

    def rank(self, question: str) -> list[tuple[str, float]]:
        query = self._vector(self._features(question, question=True))
        return _best((key, sum(w * doc[g] for g, w in query.items() if g in doc)) for key, doc in self._docs)


class SectionIndex:
    """BM25 over long texts, divided by the best score the question could reach (0 to 1)."""

    K1, B = 1.2, 0.6
    TITLE_WEIGHT = 1.0
    CONCEPT_WEIGHT = 3.0

    def __init__(self, texts: list[tuple[str, str, str]], synonyms: dict[str, list[str]] | None = None):
        """``texts`` holds (section id, title, body), once per language."""
        self._features = _Features(synonyms)
        self._postings: dict[str, list[tuple[int, float]]] = {}
        self._keys = [key for key, _, _ in texts]
        # Title and body are scored apart, so a title match is not lost in a long body.
        titles = [self._features(title) for _, title, _ in texts]
        bodies = [self._features(f"{title}\n{body}") for _, title, body in texts]
        lengths = [sum(d.values()) for d in bodies]
        mean = sum(lengths) / len(lengths) if lengths else 1.0
        for i, (title, body) in enumerate(zip(titles, bodies)):
            room = self.K1 * (1 - self.B + self.B * lengths[i] / mean)
            for gram, n in body.items():
                tf = n / (n + room) + (self.TITLE_WEIGHT if gram in title else 0.0)
                self._postings.setdefault(gram, []).append((i, tf / (1 + self.TITLE_WEIGHT)))
        self._count = len(texts)

    def rank(self, question: str) -> list[tuple[str, float]]:
        scores: dict[int, float] = {}
        possible = 0.0
        for gram in self._features(question, question=True):
            found = self._postings.get(gram, ())
            idf = math.log(1 + (self._count - len(found) + 0.5) / (len(found) + 0.5))
            idf *= _weight(gram, self.CONCEPT_WEIGHT)
            possible += idf
            for i, tf in found:
                scores[i] = scores.get(i, 0.0) + idf * tf
        return _best((self._keys[i], score / possible) for i, score in scores.items())


def _best(scored) -> list[tuple[str, float]]:
    best: dict[str, float] = {}
    for key, score in scored:
        best[key] = max(best.get(key, 0.0), score)
    return sorted(best.items(), key=lambda item: (-item[1], item[0]))
