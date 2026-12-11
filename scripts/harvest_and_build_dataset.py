import hashlib
import json
from pathlib import Path
import re
import sys
from urllib.parse import urlparse
import uuid
from dotenv import load_dotenv
import openpyxl

ROOT_DIR = Path(__file__).resolve().parents[1]
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from backend.db.supabase_client import SupabaseRestClient
from data_pipeline.datasets.jsonl_builder import JsonlDatasetBuilder
from data_pipeline.processing.hierarchical_chunker import HierarchicalChunker
from data_pipeline.schemas import NormativeChunk, NormativeDocument, SourceHierarchyLevel
from data_pipeline.scrapers.http_utils import fetch_url_as_artifact, is_substantive_legal_document
from data_pipeline.scrapers.sync_runner import SCRAPER_REGISTRY


OFFICIAL_DOMAINS = (
    "sunat.gob.pe",
    "mef.gob.pe",
    "elperuano.pe",
    "congreso.gob.pe",
    "gob.pe",
    "sbs.gob.pe",
    "comunidadandina.org",
)


def classify_source_by_url(url: str) -> str:
    host = urlparse(url).netloc.lower()
    if "sunat.gob.pe" in host:
        return "sunat"
    if "elperuano.pe" in host:
        return "el_peruano"
    if "congreso.gob.pe" in host:
        return "congreso"
    if "mef.gob.pe" in host:
        return "tribunal_fiscal_mef"
    if "sbs.gob.pe" in host:
        return "sbs"
    if "gob.pe" in host:
        if "72915" in url or "tribunal-fiscal" in url:
            return "tribunal_fiscal_gob"
        return "gob_pe_congreso"
    if "comunidadandina.org" in host:
        return "tribunal_fiscal_mef"
    return "sunat"


def extract_official_urls_from_excel(excel_path: Path) -> list[str]:
    if not excel_path.exists():
        return []
    wb = openpyxl.load_workbook(excel_path, data_only=True)
    urls: list[str] = []
    seen: set[str] = set()
    for ws in wb.worksheets:
        for row in ws.iter_rows():
            for cell in row:
                if not cell.value:
                    continue
                for match in re.findall(r"https?://[^\s\)\]\>,;]+", str(cell.value)):
                    clean = match.rstrip(".,;:")
                    host = urlparse(clean).netloc.lower()
                    if any(dom in host for dom in OFFICIAL_DOMAINS) and clean not in seen:
                        seen.add(clean)
                        urls.append(clean)
    return urls


def collect_all_target_urls(excel_path: Path, max_per_scraper: int = 4) -> list[tuple[str, str]]:
    targets: list[tuple[str, str]] = []
    seen: set[str] = set()

    for url in extract_official_urls_from_excel(excel_path):
        if url not in seen:
            seen.add(url)
            targets.append((classify_source_by_url(url), url))

    for source_key, scraper_cls in SCRAPER_REGISTRY.items():
        try:
            scraper = scraper_cls()
            for url in scraper.discover(max_items=max_per_scraper):
                if url not in seen:
                    seen.add(url)
                    targets.append((source_key, url))
        except Exception:
            continue

    return targets


def main() -> None:
    load_dotenv(ROOT_DIR / ".env")
    excel_path = ROOT_DIR / "documentos" / "Bateria de consultas 621 y 617 FF.xlsx"
    harvest_dir = ROOT_DIR / "data" / "raw" / "harvest"
    datasets_dir = ROOT_DIR / "data" / "datasets"
    harvest_jsonl = datasets_dir / "harvest_official_chunks.jsonl"
    bateria_jsonl = datasets_dir / "bateria_ff_621_617.jsonl"
    master_jsonl = datasets_dir / "train_master_v0.2.jsonl"

    targets = collect_all_target_urls(excel_path=excel_path, max_per_scraper=4)
    chunker = HierarchicalChunker()
    builder = JsonlDatasetBuilder()
    client = SupabaseRestClient()

    docs_for_dataset: list[tuple[NormativeDocument, list[NormativeChunk]]] = []
    stats = {
        "total_urls_targeted": len(targets),
        "downloaded_ok": 0,
        "skipped_non_substantive": 0,
        "failed_fetch": 0,
        "txt_files_saved": 0,
        "supabase_docs_inserted": 0,
        "supabase_docs_already_existed": 0,
        "supabase_chunks_inserted": 0,
        "by_source": {},
    }

    for source_key, url in targets:
        src_bucket = stats["by_source"].setdefault(source_key, {"ok": 0, "failed": 0, "chunks": 0})
        try:
            artifact = fetch_url_as_artifact(
                source_name=source_key,
                url=url,
                output_dir=harvest_dir / source_key,
                timeout=22,
            )
        except Exception:
            stats["failed_fetch"] += 1
            src_bucket["failed"] += 1
            continue

        raw_text = (artifact.raw_content or "").strip()
        if not is_substantive_legal_document(raw_text):
            stats["skipped_non_substantive"] += 1
            continue

        stats["downloaded_ok"] += 1
        src_bucket["ok"] += 1

        content_hash = hashlib.sha256(raw_text.encode("utf-8")).hexdigest()
        txt_dir = harvest_dir / source_key
        txt_dir.mkdir(parents=True, exist_ok=True)
        safe_stem = re.sub(r"[^a-zA-Z0-9_-]+", "_", artifact.norm_number)[:60].strip("_") or content_hash[:12]
        txt_path = txt_dir / f"{safe_stem}_{content_hash[:8]}.txt"
        txt_path.write_text(
            f"FUENTE: {source_key}\nURL: {url}\nNORMA: {artifact.norm_number}\n"
            f"TITULO: {artifact.title}\nNIVEL: {int(artifact.hierarchy_level)}\n\n{raw_text}\n",
            encoding="utf-8",
        )
        stats["txt_files_saved"] += 1

        doc_id = str(uuid.uuid4())
        is_citable = artifact.hierarchy_level != SourceHierarchyLevel.SENAL_ESPECIALISTA_NO_CITABLE
        document = NormativeDocument(
            document_id=doc_id,
            source_name=source_key,
            source_url=url,
            norm_number=artifact.norm_number,
            title=artifact.title,
            effective_from=artifact.effective_from,
            hierarchy_level=artifact.hierarchy_level,
            is_citable=is_citable,
            content_hash=content_hash,
            raw_text=raw_text,
        )
        chunks = chunker.chunk(document)
        docs_for_dataset.append((document, chunks))
        src_bucket["chunks"] += len(chunks)

        try:
            existing = client.select(
                "normative_documents",
                params={"select": "id", "content_hash": f"eq.{content_hash}"},
            )
            if existing:
                stats["supabase_docs_already_existed"] += 1
                continue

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
            stats["supabase_docs_inserted"] += 1
            if chunks:
                batch_size = 50
                for start in range(0, len(chunks), batch_size):
                    batch = chunks[start : start + batch_size]
                    client.insert(
                        "normative_chunks",
                        [
                            {
                                "id": c.chunk_id,
                                "document_id": doc_id,
                                "chunk_index": c.chunk_index,
                                "article_ref": c.article_ref,
                                "content": c.content,
                                "hierarchy_level": int(c.hierarchy_level),
                                "is_citable": c.is_citable,
                                "effective_from": c.effective_from.isoformat() if c.effective_from else None,
                            }
                            for c in batch
                        ],
                    )
                    stats["supabase_chunks_inserted"] += len(batch)
        except Exception:
            continue

    harvest_samples = builder.build_from_documents(docs_for_dataset, harvest_jsonl, max_chunks_per_doc=12)
    master_count = builder.merge_jsonl_files([bateria_jsonl, harvest_jsonl], master_jsonl)
    stats["harvest_jsonl_samples"] = len(harvest_samples)
    stats["master_jsonl_samples"] = master_count
    stats["harvest_dir"] = str(harvest_dir)
    stats["master_jsonl"] = str(master_jsonl)
    print(json.dumps(stats, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
