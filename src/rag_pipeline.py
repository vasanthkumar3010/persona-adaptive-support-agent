"""
rag_pipeline.py
----------------
Retrieval-Augmented Generation pipeline.

- Embedding model: sentence-transformers/all-MiniLM-L6-v2 (free, runs locally,
  no API key required). Swappable via EMBEDDING_MODEL env var.
- Vector store: FAISS (in-memory, persisted to disk as a flat index + a
  pickled metadata sidecar so the index never needs to be rebuilt unless the
  knowledge base changes).
- Retrieval strategy: cosine similarity (via normalized inner product) top-k,
  with a confidence score derived from the top hit's similarity, used by the
  escalation module.
"""

import os
import pickle
from dataclasses import dataclass
from typing import List

import numpy as np
import faiss
from sentence_transformers import SentenceTransformer

from .document_loader import Chunk, load_knowledge_base

EMBEDDING_MODEL_NAME = os.environ.get("EMBEDDING_MODEL", "sentence-transformers/all-MiniLM-L6-v2")


@dataclass
class RetrievedChunk:
    text: str
    source: str
    section: str
    score: float  # cosine similarity, 0..1 (roughly)


class RagPipeline:
    def __init__(self, data_dir: str, index_dir: str):
        self.data_dir = data_dir
        self.index_dir = index_dir
        self.index_path = os.path.join(index_dir, "kb.index")
        self.meta_path = os.path.join(index_dir, "kb_meta.pkl")
        self._model = None
        self.index = None
        self.chunks: List[Chunk] = []

    # ------------------------------------------------------------------ #
    @property
    def model(self) -> SentenceTransformer:
        if self._model is None:
            self._model = SentenceTransformer(EMBEDDING_MODEL_NAME)
        return self._model

    def _embed(self, texts: List[str]) -> np.ndarray:
        vecs = self.model.encode(texts, convert_to_numpy=True, show_progress_bar=False)
        # Normalize for cosine similarity via inner product
        norms = np.linalg.norm(vecs, axis=1, keepdims=True)
        norms[norms == 0] = 1e-9
        return (vecs / norms).astype("float32")

    # ------------------------------------------------------------------ #
    def build_index(self, force: bool = False):
        """Builds (or rebuilds) the FAISS index from the knowledge base on disk."""
        os.makedirs(self.index_dir, exist_ok=True)
        if not force and os.path.exists(self.index_path) and os.path.exists(self.meta_path):
            self._load_index()
            return

        self.chunks = load_knowledge_base(self.data_dir)
        if not self.chunks:
            raise RuntimeError(f"No knowledge base documents found in {self.data_dir}")

        texts = [c.text for c in self.chunks]
        embeddings = self._embed(texts)

        dim = embeddings.shape[1]
        index = faiss.IndexFlatIP(dim)  # inner product on normalized vectors = cosine sim
        index.add(embeddings)

        faiss.write_index(index, self.index_path)
        with open(self.meta_path, "wb") as f:
            pickle.dump(self.chunks, f)

        self.index = index
        print(f"Built FAISS index with {len(self.chunks)} chunks (dim={dim}).")

    def _load_index(self):
        self.index = faiss.read_index(self.index_path)
        with open(self.meta_path, "rb") as f:
            self.chunks = pickle.load(f)

    # ------------------------------------------------------------------ #
    def retrieve(self, query: str, top_k: int = 4) -> List[RetrievedChunk]:
        if self.index is None:
            self.build_index()

        query_vec = self._embed([query])
        scores, indices = self.index.search(query_vec, top_k)

        results = []
        for score, idx in zip(scores[0], indices[0]):
            if idx == -1:
                continue
            chunk = self.chunks[idx]
            results.append(RetrievedChunk(
                text=chunk.text,
                source=chunk.source,
                section=chunk.section,
                score=float(score),
            ))
        return results


if __name__ == "__main__":
    here = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    pipeline = RagPipeline(
        data_dir=os.path.join(here, "data"),
        index_dir=os.path.join(here, ".index"),
    )
    pipeline.build_index(force=True)
    hits = pipeline.retrieve("Why am I getting a 401 error from the API?", top_k=3)
    for h in hits:
        print(f"[{h.score:.3f}] {h.source} | {h.section}\n  {h.text[:120]}...\n")
