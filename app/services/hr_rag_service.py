import re
import threading
from pathlib import Path
from typing import Dict, List, Optional, Tuple

import faiss
import numpy as np


_WORD_RE = re.compile(r"[a-zA-Z0-9\+\#]+")


def _tokenize(text: str) -> List[str]:
    return [m.group(0).lower() for m in _WORD_RE.finditer(text)]


class SimpleHashingVectorizer:
    """Very small hashing-based vectorizer for FAISS (no external model)."""

    def __init__(self, dim: int = 512) -> None:
        self.dim = dim

    def encode(self, text: str) -> np.ndarray:
        vec = np.zeros(self.dim, dtype="float32")
        tokens = _tokenize(text)
        if not tokens:
            return vec

        for token in tokens:
            idx = hash(token) % self.dim
            vec[idx] += 1.0

        norm = np.linalg.norm(vec)
        if norm > 0:
            vec /= norm
        return vec


def _split_into_chunks(text: str, max_chars: int = 400) -> List[str]:
    paragraphs = [p.strip() for p in text.split("\n\n") if p.strip()]
    chunks: List[str] = []
    for para in paragraphs:
        if len(para) <= max_chars:
            chunks.append(para)
        else:
            start = 0
            while start < len(para):
                end = min(start + max_chars, len(para))
                chunks.append(para[start:end].strip())
                start = end
    return chunks


class HRRAGService:
    """RAG-style service over local HR policy text using FAISS."""

    def __init__(self, policy_path: Path, dim: int = 512) -> None:
        self.policy_path = policy_path
        self.dim = dim
        self.vectorizer = SimpleHashingVectorizer(dim)
        self.index = faiss.IndexFlatIP(dim)
        self.chunks: List[str] = []
        self._loaded = False
        self._lock = threading.Lock()

    def _load_index(self) -> None:
        if not self.policy_path.exists():
            return

        text = self.policy_path.read_text(encoding="utf-8")
        raw_chunks = _split_into_chunks(text)
        if not raw_chunks:
            return

        vectors = []
        for chunk in raw_chunks:
            v = self.vectorizer.encode(chunk)
            vectors.append(v)
            self.chunks.append(chunk)

        mat = np.stack(vectors, axis=0)
        self.index.add(mat)

    def _ensure_loaded(self) -> None:
        if self._loaded:
            return
        with self._lock:
            if self._loaded:
                return
            self._load_index()
            self._loaded = True

    def search(self, question: str, top_k: int = 3) -> List[Tuple[str, float]]:
        self._ensure_loaded()
        if not self.chunks or self.index.ntotal == 0:
            return []

        q_vec = self.vectorizer.encode(question)
        q_mat = np.expand_dims(q_vec, axis=0)
        scores, indices = self.index.search(q_mat, top_k)

        results: List[Tuple[str, float]] = []
        for idx, score in zip(indices[0], scores[0]):
            if 0 <= idx < len(self.chunks):
                results.append((self.chunks[idx], float(score)))
        return results

    def answer_question(self, question: str) -> Dict[str, object]:
        hits = self.search(question)
        if not hits:
            return {
                "answer": "I could not find any matching HR policy information for this question.",
                "sources": [],
            }

        lines: List[str] = [
            "Based on the HR policy documents, here are the most relevant details:",
            "",
        ]
        sources: List[str] = []
        for idx, (chunk, score) in enumerate(hits, start=1):
            lines.append(f"{idx}. {chunk.strip()}")
            sources.append(chunk.strip())

        answer = "\n".join(lines)
        return {"answer": answer, "sources": sources}


_hr_rag_service: Optional[HRRAGService] = None


def get_hr_rag_service() -> HRRAGService:
    """Return a singleton HRRAGService instance."""
    global _hr_rag_service
    if _hr_rag_service is None:
        base_dir = Path(__file__).resolve().parents[1]
        policy_path = base_dir / "data" / "hr_policies_sample.txt"
        _hr_rag_service = HRRAGService(policy_path=policy_path)
    return _hr_rag_service
