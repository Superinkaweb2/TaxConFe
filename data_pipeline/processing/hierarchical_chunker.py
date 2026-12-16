import re
import uuid
from data_pipeline.schemas import NormativeChunk, NormativeDocument, SourceHierarchyLevel


ARTICLE_SPLIT_PATTERN = re.compile(
    r"(?=(?:^|\n)\s*(?:Art[ií]culo\s+\d+[°ºA-Za-z\-]*|Art\.\s*\d+[°ºA-Za-z\-]*|CAP[IÍ]TULO\s+[IVXLCDM\d]+))",
    re.IGNORECASE,
)
ARTICLE_REF_PATTERN = re.compile(
    r"(Art[ií]culo\s+\d+[°ºA-Za-z\-]*|Art\.\s*\d+[°ºA-Za-z\-]*|CAP[IÍ]TULO\s+[IVXLCDM\d]+)",
    re.IGNORECASE,
)


def _split_long_section(text: str, max_chars: int, overlap: int) -> list[str]:
    if len(text) <= max_chars:
        return [text]
    paragraphs = [p.strip() for p in re.split(r"\n{2,}", text) if p.strip()]
    pieces: list[str] = []
    current = ""
    for para in paragraphs:
        if len(para) > max_chars:
            if current:
                pieces.append(current.strip())
                current = ""
            step = max(max_chars - overlap, 160)
            for start in range(0, len(para), step):
                part = para[start : start + max_chars].strip()
                if part:
                    pieces.append(part)
            continue
        candidate = f"{current}\n\n{para}".strip() if current else para
        if len(candidate) <= max_chars:
            current = candidate
        else:
            if current:
                pieces.append(current.strip())
            current = para
    if current:
        pieces.append(current.strip())
    return pieces


class HierarchicalChunker:
    def __init__(self, chunk_size: int = 1000, chunk_overlap: int = 140) -> None:
        self.chunk_size = chunk_size
        self.chunk_overlap = chunk_overlap

    def chunk(self, document: NormativeDocument) -> list[NormativeChunk]:
        raw = re.sub(r"\r\n?", "\n", document.raw_text).strip()
        if not raw:
            return []

        doc_id = document.document_id or str(uuid.uuid4())
        is_citable = document.hierarchy_level != SourceHierarchyLevel.SENAL_ESPECIALISTA_NO_CITABLE
        sections = [s.strip() for s in ARTICLE_SPLIT_PATTERN.split(raw) if s and s.strip()]
        if not sections:
            sections = [raw]

        chunks: list[NormativeChunk] = []
        chunk_index = 0
        header_prefix = f"{document.norm_number} | {document.title}".strip(" |")

        for section in sections:
            match = ARTICLE_REF_PATTERN.search(section[:160])
            article_ref = match.group(1).strip() if match else None
            sub_pieces = _split_long_section(section, self.chunk_size, self.chunk_overlap)
            for piece in sub_pieces:
                clean_piece = re.sub(r"[ \t]+", " ", piece).strip()
                if len(clean_piece) < 40:
                    continue
                context_tag = f"[{header_prefix}{f' · {article_ref}' if article_ref else ''}]\n"
                contextual_content = (
                    clean_piece if clean_piece.startswith("[") else f"{context_tag}{clean_piece}"
                )
                chunks.append(
                    NormativeChunk(
                        chunk_id=str(uuid.uuid4()),
                        document_id=doc_id,
                        chunk_index=chunk_index,
                        article_ref=article_ref,
                        content=contextual_content,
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

        return chunks
