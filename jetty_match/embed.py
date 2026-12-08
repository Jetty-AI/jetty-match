"""Text embeddings behind one small interface.

- TfidfEmbedder: pure Python, zero downloads, the default. Good enough for a demo and tests.
- MiniLMEmbedder: sentence-transformers all-MiniLM-L6-v2 on CPU. Install with
  `pip install -e ".[embeddings]"` and set JETTY_MATCH_EMBEDDER=minilm.
Swap in any API embedder by implementing fit() and embed().
"""
from __future__ import annotations

import math
import os
import re
from collections import Counter
from typing import Any, Dict, List, Sequence

STOP = set(
    "a an and are as at be by for from has have in is it of on or our the to we with you your will "
    "this that who they their us i my me am was were been can able work working team teams years year "
    "experience role job skills strong including across also more than over into using used use".split()
)

Vector = Dict[str, float]


def tokens(text: str) -> List[str]:
    words = [w for w in re.findall(r"[a-z0-9+#/.]+", text.lower()) if w not in STOP and len(w) > 1]
    return words + [a + "_" + b for a, b in zip(words, words[1:])]


class TfidfEmbedder:
    name = "tfidf"

    def __init__(self) -> None:
        self.idf: Dict[str, float] = {}

    def fit(self, corpus: Sequence[str]) -> None:
        df: Counter[str] = Counter()
        for doc in corpus:
            df.update(set(tokens(doc)))
        n = max(len(corpus), 1)
        self.idf = {t: math.log((1 + n) / (1 + c)) + 1 for t, c in df.items()}

    def embed(self, text: str) -> Vector:
        tf = Counter(tokens(text))
        vec = {t: (1 + math.log(c)) * self.idf.get(t, 1.0) for t, c in tf.items()}
        norm = math.sqrt(sum(v * v for v in vec.values())) or 1.0
        return {t: v / norm for t, v in vec.items()}

    @staticmethod
    def cosine(a: Vector, b: Vector) -> float:
        if len(a) > len(b):
            a, b = b, a
        return sum(v * b.get(t, 0.0) for t, v in a.items())


class MiniLMEmbedder:
    name = "minilm"

    def __init__(self, model: str = "sentence-transformers/all-MiniLM-L6-v2") -> None:
        from sentence_transformers import SentenceTransformer  # optional dependency

        self.model = SentenceTransformer(model, device="cpu")
        self._cache: Dict[str, Any] = {}

    def fit(self, corpus: Sequence[str]) -> None:  # nothing to fit
        return None

    def embed(self, text: str) -> Any:
        """Cached by text hash: unchanged resumes are embedded once per process (the model is the slow part)."""
        import hashlib

        key = hashlib.sha1(text.encode()).hexdigest()
        if key not in self._cache:
            if len(self._cache) > 50000:
                self._cache.clear()
            self._cache[key] = self.model.encode(text, normalize_embeddings=True).tolist()
        return self._cache[key]

    @staticmethod
    def cosine(a: Any, b: Any) -> float:
        return float(sum(x * y for x, y in zip(a, b)))


def get_embedder() -> Any:
    if os.environ.get("JETTY_MATCH_EMBEDDER", "tfidf") == "minilm":
        return MiniLMEmbedder()  # a missing package is raised, never swapped silently
    return TfidfEmbedder()
