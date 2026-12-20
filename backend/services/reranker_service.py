import os
from typing import Optional
from data_pipeline.schemas import NormativeChunk


DEFAULT_RERANKER_MODEL = "jinaai/jina-reranker-v2-base-multilingual"


class CrossEncoderReranker:
    def __init__(self, model_name: Optional[str] = None) -> None:
        self.model_name = model_name or os.getenv("RERANKER_MODEL_NAME", DEFAULT_RERANKER_MODEL)
        self._model = None
        self._attempted = False

    def is_enabled(self) -> bool:
        return os.getenv("ENABLE_RERANKER", "true").strip().lower() in ("1", "true", "yes", "on")

    def _ensure_loaded(self) -> bool:
        if not self.is_enabled():
            return False
        if self._model is not None:
            return True
        if self._attempted:
            return False
        self._attempted = True
        try:
            from fastembed.rerank.cross_encoder import TextCrossEncoder

            self._model = TextCrossEncoder(model_name=self.model_name)
            return True
        except Exception:
            self._model = None
            return False

    def rerank(
        self,
        question: str,
        candidates: list[NormativeChunk],
        top_k: int = 2,
        min_score: float = -2.0,
    ) -> list[NormativeChunk]:
        if not candidates:
            return []
        if not self._ensure_loaded():
            return candidates[:top_k]

        passages = [
            f"{c.norm_number} ({c.article_ref or 'gral'}): {c.content[:900]}"
            for c in candidates
        ]
        try:
            scores = list(self._model.rerank(question, passages))
        except Exception:
            return candidates[:top_k]

        paired = sorted(
            zip(scores, candidates),
            key=lambda item: (float(item[0]), -int(item[1].hierarchy_level)),
            reverse=True,
        )
        filtered = [chunk for score, chunk in paired if float(score) >= min_score]
        if filtered:
            return filtered[:top_k]
        return [chunk for _, chunk in paired[:top_k]]


_SHARED_RERANKER: Optional[CrossEncoderReranker] = None


def get_shared_reranker() -> CrossEncoderReranker:
    global _SHARED_RERANKER
    if _SHARED_RERANKER is None:
        _SHARED_RERANKER = CrossEncoderReranker()
    return _SHARED_RERANKER
