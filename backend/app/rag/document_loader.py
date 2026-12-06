"""Knowledge base document loader for the RAG troubleshooting pipeline."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import List


@dataclass
class KnowledgeDocument:
    source: str
    title: str
    content: str


def _extract_title(markdown_text: str, fallback: str) -> str:
    for line in markdown_text.splitlines():
        stripped = line.strip()
        if stripped.startswith("# "):
            return stripped[2:].strip()
    return fallback.replace("_", " ").replace(".md", "").title()


def load_knowledge_base(knowledge_dir: Path) -> List[KnowledgeDocument]:
    """Load all markdown/text troubleshooting documents from the knowledge base directory."""
    if not knowledge_dir.exists() or not knowledge_dir.is_dir():
        return []

    documents: List[KnowledgeDocument] = []
    for path in sorted(knowledge_dir.iterdir()):
        if path.is_file() and path.suffix.lower() in {".md", ".txt"}:
            text = path.read_text(encoding="utf-8", errors="replace").strip()
            if not text:
                continue
            documents.append(
                KnowledgeDocument(
                    source=path.name,
                    title=_extract_title(text, path.name),
                    content=text,
                )
            )
    return documents
