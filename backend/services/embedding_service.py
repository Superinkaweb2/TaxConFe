import os
from typing import Optional


DEFAULT_EMBEDDING_MODEL = "sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2"
EMBEDDING_DIM = 384


class EmbeddingService:
    def __init__(self, model_name: Optional[str] = None) -> None:
        self.model_name = model_name or os.getenv("SEMANTIC_EMBEDDING_MODEL", DEFAULT_EMBEDDING_MODEL)
        self._backend: Optional[str] = None
        self._model = None
        self.last_error: Optional[str] = None

    def is_enabled(self) -> bool:
        return os.getenv("ENABLE_VECTOR_EMBEDDINGS", "true").strip().lower() in ("1", "true", "yes", "on")

    def _ensure_loaded(self) -> bool:
        if not self.is_enabled():
            self.last_error = "ENABLE_VECTOR_EMBEDDINGS esta deshabilitado"
            return False
        if self._model is not None:
            return True
        errors: list[str] = []
        try:
            from fastembed import TextEmbedding

            self._model = TextEmbedding(model_name=self.model_name)
            self._backend = "fastembed"
            self.last_error = None
            return True
        except Exception as exc:
            errors.append(f"fastembed: {exc}")
        try:
            from sentence_transformers import SentenceTransformer

            self._model = SentenceTransformer(self.model_name)
            self._backend = "sentence_transformers"
            self.last_error = None
            return True
        except Exception as exc:
            errors.append(f"sentence_transformers: {exc}")
            self._backend = None
            self._model = None
            self.last_error = " | ".join(errors)
            return False

    def embed_passages(self, texts: list[str]) -> Optional[list[list[float]]]:
        if not texts or not self._ensure_loaded():
            return None
        cleaned = [t.strip()[:1200] for t in texts]
        if self._backend == "fastembed":
            vectors = list(self._model.embed(cleaned))
            return [vec.tolist() for vec in vectors]
        vectors = self._model.encode(cleaned, normalize_embeddings=True, show_progress_bar=False)
        return [vec.tolist() for vec in vectors]

    def embed_query(self, query: str) -> Optional[list[float]]:
        if not query.strip() or not self._ensure_loaded():
            return None
        cleaned = [query.strip()[:600]]
        if self._backend == "fastembed":
            vectors = list(self._model.embed(cleaned))
            return vectors[0].tolist() if vectors else None
        vectors = self._model.encode(cleaned, normalize_embeddings=True, show_progress_bar=False)
        return vectors[0].tolist() if len(vectors) > 0 else None


_SHARED_EMBEDDER: Optional[EmbeddingService] = None


def get_shared_embedder() -> EmbeddingService:
    global _SHARED_EMBEDDER
    if _SHARED_EMBEDDER is None:
        _SHARED_EMBEDDER = EmbeddingService()
    return _SHARED_EMBEDDER


def format_pgvector_literal(vector: list[float]) -> str:
    return "[" + ",".join(f"{val:.6f}" for val in vector) + "]"
