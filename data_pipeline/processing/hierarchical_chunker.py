import re
import uuid
from data_pipeline.schemas import NormativeChunk, NormativeDocument, SourceHierarchyLevel


ARTICLE_PATTERN = re.compile(r"(Art[ií]culo\s+\d+[°ºA-Za-z\-]*|Art\.\s*\d+[°ºA-Za-z\-]*)", re.IGNORECASE)


class HierarchicalChunker:
    def __init__(self, chunk_size: int = 800, chunk_overlap: int = 120) -> None:
        self.chunk_size = chunk_size
        self.chunk_overlap = chunk_overlap

    def chunk(self, document: NormativeDocument) -> list[NormativeChunk]:
        cleaned_text = re.sub(r"\s+", " ", document.raw_text).strip()
        if not cleaned_text:
            return []

        doc_id = document.document_id or str(uuid.uuid4())
        is_citable = document.hierarchy_level != SourceHierarchyLevel.SENAL_ESPECIALISTA_NO_CITABLE
        chunks: list[NormativeChunk] = []
        step = max(self.chunk_size - self.chunk_overlap, 100)
        start = 0
        chunk_index = 0

        while start < len(cleaned_text):
            piece = cleaned_text[start : start + self.chunk_size].strip()
            if piece:
                match = ARTICLE_PATTERN.search(piece)
                article_ref = match.group(1) if match else None
                chunks.append(
                    NormativeChunk(
                        chunk_id=str(uuid.uuid4()),
                        document_id=doc_id,
                        chunk_index=chunk_index,
                        article_ref=article_ref,
                        content=piece,
                        source_name=document.source_name,
                        source_url=document.source_url,
                        norm_number=document.norm_number,
                        effective_from=document.effective_from,
                        effective_to=document.effective_to,
                        hierarchy_level=document.hierarchy_level,
                        is_citable=is_citable,
                    )
                )
                chunk_index += 1
            start += step

        return chunks
