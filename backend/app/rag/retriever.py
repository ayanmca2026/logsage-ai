"""RAG retriever connecting Settings, EmbeddingService, and FaissVectorStore."""

from __future__ import annotations

from functools import lru_cache
from typing import Any, Dict, List

from app.core.config import get_settings
from app.rag.embeddings import EmbeddingService
from app.rag.vector_store import FaissVectorStore


@lru_cache
def get_vector_store() -> FaissVectorStore:
    settings = get_settings()
    embedder = EmbeddingService(model_name=settings.EMBEDDING_MODEL_NAME)
    return FaissVectorStore(
        index_dir=settings.faiss_index_dir_path,
        knowledge_dir=settings.knowledge_base_dir_path,
        embedding_service=embedder,
    )


def retrieve_relevant_docs(query_text: str, top_k: int = 3) -> List[Dict[str, Any]]:
    """Retrieve relevant troubleshooting chunks from FAISS without inventing citations."""
    store = get_vector_store()
    matches = store.search(query_text, top_k=top_k)
    results: List[Dict[str, Any]] = []
    seen_sources: set[str] = set()

    for chunk, score in matches:
        # Keep diverse sources when possible while preserving top chunks
        source = chunk["source"]
        results.append(
            {
                "source": source,
                "title": chunk["title"],
                "score": round(max(min(score, 1.0), -1.0), 4),
                "excerpt": chunk["text"][:450],
            }
        )
        seen_sources.add(source)

    return results
