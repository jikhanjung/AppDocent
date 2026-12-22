"""Match a question to topic examples by character n-gram TF-IDF and synonyms."""

from __future__ import annotations

import math
import unicodedata
from collections import Counter


def normalize(text: str) -> str:
    text = unicodedata.normalize("NFKC", text).lower()
    return "".join(ch for ch in text if ch.isalnum() or ch == "-")


# Provisional, like the thresholds in engine.py.
CONCEPT_WEIGHT = 3.0


def ngrams(text: str) -> Counter[str]:
    text = normalize(text)
    return Counter(text[i : i + n] for n in (2, 3, 4) for i in range(len(text) - n + 1))


class Index:
    def __init__(self, examples: dict[str, list[str]], synonyms: dict[str, list[str]] | None = None):
        self._synonyms = {c: [normalize(w) for w in words] for c, words in (synonyms or {}).items()}
        docs = [(key, self._features(text)) for key, texts in examples.items() for text in texts]
        df = Counter(gram for _, grams in docs for gram in grams)
        self._unseen = math.log(1 + len(docs)) + 1
        self._idf = {gram: math.log((1 + len(docs)) / (1 + n)) + 1 for gram, n in df.items()}
        self._docs = [(key, self._vector(grams)) for key, grams in docs]

    def _features(self, text: str) -> Counter[str]:
        grams = ngrams(text)
        text = normalize(text)
        # "#" never survives normalize(), so a concept cannot collide with an n-gram.
        grams.update(f"#{c}" for c, words in self._synonyms.items() if any(w in text for w in words))
        return grams

    def _vector(self, grams: Counter[str]) -> dict[str, float]:
        # Unseen n-grams stay in the norm, so an unrelated question scores low.
        weights = {
            g: (1 + math.log(n)) * self._idf.get(g, self._unseen) * (CONCEPT_WEIGHT if g[0] == "#" else 1.0)
            for g, n in grams.items()
        }
        norm = math.sqrt(sum(w * w for w in weights.values())) or 1.0
        return {g: w / norm for g, w in weights.items()}

    def rank(self, question: str) -> list[tuple[str, float]]:
        """Topics by their best-matching example, highest first."""
        query = self._vector(self._features(question))
        best: dict[str, float] = {}
        for key, doc in self._docs:
            score = sum(w * doc[g] for g, w in query.items() if g in doc)
            best[key] = max(best.get(key, 0.0), score)
        return sorted(best.items(), key=lambda item: (-item[1], item[0]))
