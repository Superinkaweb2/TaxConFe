import hashlib
from pathlib import Path
from typing import Any, Optional
import uuid
from pydantic import BaseModel, Field
from data_pipeline.processing.hierarchical_chunker import HierarchicalChunker
from data_pipeline.schemas import NormativeDocument, SourceHierarchyLevel
from data_pipeline.scrapers.congreso import CongresoScraper
from data_pipeline.scrapers.el_peruano import ElPeruanoScraper
from data_pipeline.scrapers.gob_pe_congreso import GobPeCongresoScraper
from data_pipeline.scrapers.http_utils import is_substantive_legal_document
from data_pipeline.scrapers.sbs import SbsScraper
from data_pipeline.scrapers.sunat import SunatScraper
from data_pipeline.scrapers.tribunal_fiscal_gob import TribunalFiscalGobScraper
from data_pipeline.scrapers.tribunal_fiscal_mef import TribunalFiscalMefScraper


class SourceSyncSummary(BaseModel):
    source_name: str
    discovered: int = 0
    ingested: int = 0
    skipped_duplicates: int = 0
    chunks_indexed: int = 0
    errors: list[str] = Field(default_factory=list)


class OfficialSyncReport(BaseModel):
    total_ingested: int = 0
    total_chunks_indexed: int = 0
    sources: list[SourceSyncSummary] = Field(default_factory=list)


SCRAPER_REGISTRY = {
    "sunat": SunatScraper,
    "el_peruano": ElPeruanoScraper,
    "congreso": CongresoScraper,
    "gob_pe_congreso": GobPeCongresoScraper,
    "tribunal_fiscal_gob": TribunalFiscalGobScraper,
    "tribunal_fiscal_mef": TribunalFiscalMefScraper,
    "sbs": SbsScraper,
}


def sync_official_sources_to_supabase(
    sources: Optional[list[str]] = None,
    max_per_source: int = 4,
    raw_dir: Path = Path("data/raw"),
    supabase_client: Optional[Any] = None,
) -> OfficialSyncReport:
    if supabase_client is None:
        from backend.db.supabase_client import SupabaseRestClient
        client = SupabaseRestClient()
    else:
        client = supabase_client
    chunker = HierarchicalChunker()
    selected = sources or list(SCRAPER_REGISTRY.keys())
    report = OfficialSyncReport()

    for source_key in selected:
        scraper_cls = SCRAPER_REGISTRY.get(source_key)
        if scraper_cls is None:
            continue
        summary = SourceSyncSummary(source_name=source_key)
        scraper = scraper_cls()
        try:
            urls = scraper.discover(max_items=max_per_source)
            summary.discovered = len(urls)
        except Exception as exc:
            summary.errors.append(str(exc))
            report.sources.append(summary)
            continue

        for url in urls:
            try:
                artifact = scraper.fetch(url=url, output_dir=raw_dir)
                raw_text = (artifact.raw_content or "").strip()
                if not is_substantive_legal_document(raw_text):
                    continue
                content_hash = hashlib.sha256(raw_text.encode("utf-8")).hexdigest()
                existing = client.select(
                    "normative_documents",
                    params={"select": "id", "content_hash": f"eq.{content_hash}"},
                )
                if existing:
                    summary.skipped_duplicates += 1
                    continue

                doc_id = str(uuid.uuid4())
                is_citable = artifact.hierarchy_level != SourceHierarchyLevel.SENAL_ESPECIALISTA_NO_CITABLE
                document = NormativeDocument(
                    document_id=doc_id,
                    source_name=artifact.source_name,
                    source_url=artifact.url,
                    norm_number=artifact.norm_number,
                    title=artifact.title,
                    effective_from=artifact.effective_from,
                    hierarchy_level=artifact.hierarchy_level,
                    is_citable=is_citable,
                    content_hash=content_hash,
                    raw_text=raw_text,
                )
                chunks = chunker.chunk(document)

                client.insert(
                    "normative_documents",
                    {
                        "id": doc_id,
                        "source_name": document.source_name,
                        "source_url": document.source_url,
                        "norm_number": document.norm_number,
                        "title": document.title,
                        "effective_from": document.effective_from.isoformat() if document.effective_from else None,
                        "hierarchy_level": int(document.hierarchy_level),
                        "is_citable": document.is_citable,
                        "content_hash": content_hash,
                    },
                )
                if chunks:
                    chunk_rows = [
                        {
                            "id": chunk.chunk_id,
                            "document_id": doc_id,
                            "chunk_index": chunk.chunk_index,
                            "article_ref": chunk.article_ref,
                            "content": chunk.content,
                            "hierarchy_level": int(chunk.hierarchy_level),
                            "is_citable": chunk.is_citable,
                            "effective_from": chunk.effective_from.isoformat() if chunk.effective_from else None,
                        }
                        for chunk in chunks
                    ]
                    client.insert("normative_chunks", chunk_rows)

                summary.ingested += 1
                summary.chunks_indexed += len(chunks)
                report.total_ingested += 1
                report.total_chunks_indexed += len(chunks)
            except Exception as exc:
                summary.errors.append(f"{url}: {exc}")

        report.sources.append(summary)

    return report
