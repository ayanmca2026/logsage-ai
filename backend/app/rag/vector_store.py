"""FAISS vector store management for troubleshooting knowledge base retrieval."""

from __future__ import annotations

import hashlib
import json
import logging
import threading
from pathlib import Path
from typing import Any, Dict, List, Tuple

import faiss
import numpy as np

from app.rag.chunking import DocumentChunk, chunk_documents
from app.rag.document_loader import load_knowledge_base
from app.rag.embeddings import EmbeddingService

logger = logging.getLogger(__name__)


class FaissVectorStore:
    """Manages a persistent FAISS IndexFlatIP + JSON chunk metadata store."""

    def __init__(self, index_dir: Path, knowledge_dir: Path, embedding_service: EmbeddingService) -> None:
        self.index_dir = index_dir
        self.knowledge_dir = knowledge_dir
        self.embedding_service = embedding_service
        self.index_file = index_dir / "knowledge.faiss"
        self.meta_file = index_dir / "chunks_metadata.json"
        self._index: faiss.Index | None = None
        self._chunks: List[Dict[str, Any]] = []
        self._kb_fingerprint: str = ""
        self._lock = threading.Lock()

    def _compute_kb_fingerprint(self) -> str:
        hasher = hashlib.sha256()
        hasher.update(self.embedding_service.model_name.encode("utf-8"))
        if self.knowledge_dir.exists():
            for path in sorted(self.knowledge_dir.iterdir()):
                if path.is_file() and path.suffix.lower() in {".md", ".txt"}:
                    hasher.update(path.name.encode("utf-8"))
                    hasher.update(path.read_bytes())
        return hasher.hexdigest()

    def ensure_ready(self, force_rebuild: bool = False) -> None:
        """Load persisted FAISS index if current, otherwise ingest and index knowledge base."""
        current_fp = self._compute_kb_fingerprint()
        with self._lock:
            if (
                not force_rebuild
                and self._index is not None
                and self._kb_fingerprint == current_fp
                and len(self._chunks) > 0
            ):
                return

            if not force_rebuild and self.index_file.exists() and self.meta_file.exists():
                try:
                    meta_payload = json.loads(self.meta_file.read_text(encoding="utf-8"))
                    if meta_payload.get("kb_fingerprint") == current_fp and meta_payload.get("chunks"):
                        self._index = faiss.read_index(str(self.index_file))
                        self._chunks = meta_payload["chunks"]
                        self._kb_fingerprint = current_fp
                        return
                except Exception as exc:
                    logger.warning("Rebuilding FAISS index after load failure: %s", exc)

            self._build_index(current_fp)

    def _build_index(self, kb_fingerprint: str) -> None:
        self.index_dir.mkdir(parents=True, exist_ok=True)
        documents = load_knowledge_base(self.knowledge_dir)
        chunks: List[DocumentChunk] = chunk_documents(documents)

        if not chunks:
            self._index = faiss.IndexFlatIP(384)
            self._chunks = []
            self._kb_fingerprint = kb_fingerprint
            return

        texts = [f"{chunk.title}\n{chunk.text}" for chunk in chunks]
        vectors = self.embedding_service.embed_texts(texts)
        dim = vectors.shape[1]

        index = faiss.IndexFlatIP(dim)
        index.add(vectors)

        chunk_dicts = [
            {
                "chunk_id": chunk.chunk_id,
                "source": chunk.source,
                "title": chunk.title,
                "chunk_index": chunk.chunk_index,
                "text": chunk.text,
            }
            for chunk in chunks
        ]

        faiss.write_index(index, str(self.index_file))
        self.meta_file.write_text(
            json.dumps(
                {
                    "kb_fingerprint": kb_fingerprint,
                    "embedding_backend": self.embedding_service.backend_name,
                    "embedding_model": self.embedding_service.model_name,
                    "chunks": chunk_dicts,
                },
                indent=2,
            ),
            encoding="utf-8",
        )

        self._index = index
        self._chunks = chunk_dicts
        self._kb_fingerprint = kb_fingerprint
        logger.info("Built FAISS knowledge index with %d chunks.", len(chunk_dicts))

    def search(self, query: str, top_k: int = 3) -> List[Tuple[Dict[str, Any], float]]:
        """Return top_k (chunk_dict, cosine_similarity_score) matches for query."""
        self.ensure_ready()
        if self._index is None or not self._chunks:
            return []

        query_vec = self.embedding_service.embed_texts([query])
        if query_vec.shape[0] == 0:
            return []

        k = min(top_k, len(self._chunks))
        scores, indices = self._index.search(np.asarray(query_vec, dtype="float32"), k)
        matches: List[Tuple[Dict[str, Any], float]] = []
        for idx, score in zip(indices[0], scores[0]):
            if 0 <= idx < len(self._chunks):
                matches.append((self._chunks[idx], float(score)))
        return matches
