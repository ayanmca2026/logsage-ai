"""Embedding generator using Sentence Transformers with deterministic offline fallback."""

from __future__ import annotations

import hashlib
import logging
import re
import threading
from typing import List

import numpy as np

logger = logging.getLogger(__name__)

_TOKEN_RE = re.compile(r"[a-z0-9_]{2,}")


class EmbeddingService:
    """Lazy-loaded SentenceTransformer embedder with safe normalized vector output."""

    def __init__(self, model_name: str = "sentence-transformers/all-MiniLM-L6-v2") -> None:
        self.model_name = model_name
        self._model = None
        self._backend_name = "uninitialized"
        self._lock = threading.Lock()

    @property
    def backend_name(self) -> str:
        return self._backend_name

    def _ensure_model(self) -> None:
        if self._model is not None or self._backend_name == "deterministic_hash_fallback":
            return
        if (self.model_name or "").strip().lower() in ("hash", "fallback", "offline"):
            self._model = None
            self._backend_name = "deterministic_hash_fallback"
            return
        with self._lock:
            if self._model is not None or self._backend_name == "deterministic_hash_fallback":
                return
            try:
                from sentence_transformers import SentenceTransformer

                self._model = SentenceTransformer(self.model_name)
                self._backend_name = "sentence_transformers"
                logger.info("Loaded SentenceTransformer model: %s", self.model_name)
            except Exception as exc:
                logger.warning(
                    "Falling back to deterministic local hash embeddings because SentenceTransformer failed (%s).",
                    exc,
                )
                self._model = None
                self._backend_name = "deterministic_hash_fallback"

    @staticmethod
    def _fallback_embed(texts: List[str], dim: int = 384) -> np.ndarray:
        """Deterministic bag-of-tokens/char-ngram L2-normalized embedding for offline environments."""
        vectors = np.zeros((len(texts), dim), dtype="float32")
        for row_idx, text in enumerate(texts):
            tokens = _TOKEN_RE.findall((text or "").lower())
            for tok in tokens:
                digest = hashlib.sha256(tok.encode("utf-8")).digest()
                bucket = int.from_bytes(digest[:4], "little") % dim
                sign = 1.0 if (digest[4] % 2 == 0) else -1.0
                vectors[row_idx, bucket] += sign
            norm = float(np.linalg.norm(vectors[row_idx]))
            if norm > 0:
                vectors[row_idx] /= norm
        return vectors

    def embed_texts(self, texts: List[str]) -> np.ndarray:
        """Encode a list of texts into L2-normalized float32 embeddings."""
        if not texts:
            return np.zeros((0, 384), dtype="float32")

        self._ensure_model()
        if self._model is not None:
            embeddings = self._model.encode(
                texts,
                normalize_embeddings=True,
                show_progress_bar=False,
            )
            return np.asarray(embeddings, dtype="float32")

        return self._fallback_embed(texts)
