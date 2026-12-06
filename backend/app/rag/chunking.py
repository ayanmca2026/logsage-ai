"""Document chunking using LangChain RecursiveCharacterTextSplitter."""

from __future__ import annotations

from dataclasses import dataclass
from typing import List

from langchain_text_splitters import RecursiveCharacterTextSplitter

from app.rag.document_loader import KnowledgeDocument


@dataclass
class DocumentChunk:
    chunk_id: str
    source: str
    title: str
    chunk_index: int
    text: str


def chunk_documents(
    documents: List[KnowledgeDocument],
    chunk_size: int = 500,
    chunk_overlap: int = 80,
) -> List[DocumentChunk]:
    """Split knowledge base documents into overlapping semantic chunks."""
    splitter = RecursiveCharacterTextSplitter(
        chunk_size=chunk_size,
        chunk_overlap=chunk_overlap,
        separators=["\n## ", "\n### ", "\n\n", "\n", ". ", " "],
    )

    chunks: List[DocumentChunk] = []
    for doc in documents:
        parts = splitter.split_text(doc.content)
        for idx, part in enumerate(parts):
            cleaned = part.strip()
            if not cleaned:
                continue
            chunks.append(
                DocumentChunk(
                    chunk_id=f"{doc.source}#chunk-{idx}",
                    source=doc.source,
                    title=doc.title,
                    chunk_index=idx,
                    text=cleaned,
                )
            )
    return chunks
