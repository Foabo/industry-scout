from __future__ import annotations

import json
import math
import re
from dataclasses import dataclass
from pathlib import Path
from typing import Any


TOKEN_RE = re.compile(r"[A-Za-z0-9_\-\u4e00-\u9fff]+")


@dataclass
class VectorDocument:
    id: str
    text: str
    metadata: dict[str, Any]


def tokenize(text: str) -> list[str]:
    return [token.lower() for token in TOKEN_RE.findall(text)]


def _term_counts(text: str) -> dict[str, int]:
    counts: dict[str, int] = {}
    for token in tokenize(text):
        counts[token] = counts.get(token, 0) + 1
    return counts


def _cosine(left: dict[str, int], right: dict[str, int]) -> float:
    if not left or not right:
        return 0.0
    dot = sum(value * right.get(token, 0) for token, value in left.items())
    left_norm = math.sqrt(sum(value * value for value in left.values()))
    right_norm = math.sqrt(sum(value * value for value in right.values()))
    if left_norm == 0 or right_norm == 0:
        return 0.0
    return dot / (left_norm * right_norm)


def append_documents(store_path: Path, documents: list[VectorDocument]) -> None:
    store_path.parent.mkdir(parents=True, exist_ok=True)
    with store_path.open("a", encoding="utf-8") as file:
        for document in documents:
            file.write(json.dumps(document.__dict__, ensure_ascii=False) + "\n")


def load_documents(store_path: Path) -> list[VectorDocument]:
    if not store_path.exists():
        return []
    documents = []
    with store_path.open("r", encoding="utf-8") as file:
        for line in file:
            if line.strip():
                item = json.loads(line)
                documents.append(VectorDocument(id=str(item["id"]), text=str(item["text"]), metadata=dict(item.get("metadata", {}))))
    return documents


def query_documents(store_path: Path, query: str, limit: int = 5) -> list[dict[str, Any]]:
    query_counts = _term_counts(query)
    scored = []
    for document in load_documents(store_path):
        score = _cosine(query_counts, _term_counts(document.text))
        if score > 0:
            scored.append({"id": document.id, "score": round(score, 4), "text": document.text, "metadata": document.metadata})
    return sorted(scored, key=lambda item: item["score"], reverse=True)[:limit]


def documents_from_evidence_json(path: Path) -> list[VectorDocument]:
    data = json.loads(path.read_text(encoding="utf-8"))
    if isinstance(data, dict):
        items = data.get("evidence_appendix") or data.get("conclusion_ready") or data.get("records") or []
    else:
        items = data
    documents = []
    for item in items:
        doc_id = str(item.get("id") or item.get("source_title") or item.get("title"))
        text = " ".join(
            str(item.get(key, ""))
            for key in ("claim", "source_title", "title", "notes", "source_type", "evidence_level")
        ).strip()
        documents.append(VectorDocument(id=doc_id, text=text, metadata=item))
    return documents

