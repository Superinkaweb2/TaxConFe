from abc import ABC, abstractmethod
from datetime import date
from typing import Optional
from data_pipeline.schemas import NormativeChunk, NormativeDocument, SourceHierarchyLevel


class BaseVectorIndexer(ABC):
    @abstractmethod
    def upsert_document(self, document: NormativeDocument, chunks: list[NormativeChunk]) -> str:
        raise NotImplementedError

    @abstractmethod
    def search(
        self,
        query: str,
        top_k: int = 8,
        reference_date: Optional[date] = None,
        max_level: SourceHierarchyLevel = SourceHierarchyLevel.OTRAS_RTF_CASACIONES,
    ) -> list[NormativeChunk]:
        raise NotImplementedError


class PgVectorIndexer(BaseVectorIndexer):
    def upsert_document(self, document: NormativeDocument, chunks: list[NormativeChunk]) -> str:
        raise NotImplementedError

    def search(
        self,
        query: str,
        top_k: int = 8,
        reference_date: Optional[date] = None,
        max_level: SourceHierarchyLevel = SourceHierarchyLevel.OTRAS_RTF_CASACIONES,
    ) -> list[NormativeChunk]:
        raise NotImplementedError
