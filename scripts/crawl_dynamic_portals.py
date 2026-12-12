import argparse
import hashlib
import json
from pathlib import Path
import sys
import uuid
from dotenv import load_dotenv

ROOT_DIR = Path(__file__).resolve().parents[1]
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from backend.db.supabase_client import SupabaseRestClient
from data_pipeline.processing.hierarchical_chunker import HierarchicalChunker
from data_pipeline.schemas import NormativeDocument, SourceHierarchyLevel
from data_pipeline.scrapers.playwright_crawler import PlaywrightDynamicCrawler


def main() -> None:
    load_dotenv(ROOT_DIR / ".env", override=True)
    parser = argparse.ArgumentParser(prog="crawl_dynamic_portals")
    parser.add_argument("--sources", nargs="*", default=None)
    parser.add_argument("--output-dir", type=Path, default=Path("data/raw/playwright"))
    parser.add_argument("--max-depth", type=int, default=2)
    parser.add_argument("--max-pages", type=int, default=12)
    parser.add_argument("--skip-supabase", action="store_true")
    args = parser.parse_args()

    crawler = PlaywrightDynamicCrawler()
    artifacts = crawler.crawl_all_dynamic_portals(
        output_root=args.output_dir,
        sources=args.sources,
        max_depth=args.max_depth,
        max_pages_per_source=args.max_pages,
    )
    chunker = HierarchicalChunker()
    client = None if args.skip_supabase else SupabaseRestClient()

    report: dict[str, object] = {
        "pages_crawled": len(artifacts),
        "docs_inserted": 0,
        "docs_already_existed": 0,
        "chunks_inserted": 0,
        "by_source": {},
    }

    for art in artifacts:
        src_stats = report["by_source"].setdefault(art.source_name, {"pages": 0, "chunks": 0})
        src_stats["pages"] += 1
        raw_text = (art.raw_content or "").strip()
        content_hash = hashlib.sha256(raw_text.encode("utf-8")).hexdigest()
        doc_id = str(uuid.uuid4())
        is_citable = art.hierarchy_level != SourceHierarchyLevel.SENAL_ESPECIALISTA_NO_CITABLE

        document = NormativeDocument(
            document_id=doc_id,
            source_name=art.source_name,
            source_url=art.url,
            norm_number=art.norm_number,
            title=art.title,
            effective_from=art.effective_from,
            hierarchy_level=art.hierarchy_level,
            is_citable=is_citable,
            content_hash=content_hash,
            raw_text=raw_text,
        )
        chunks = chunker.chunk(document)
        src_stats["chunks"] += len(chunks)

        if client is None:
            continue
        try:
            existing = client.select(
                "normative_documents",
                params={"select": "id", "content_hash": f"eq.{content_hash}"},
            )
            if existing:
                report["docs_already_existed"] = int(report["docs_already_existed"]) + 1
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
            report["docs_inserted"] = int(report["docs_inserted"]) + 1
            if chunks:
                for start in range(0, len(chunks), 40):
                    batch = chunks[start : start + 40]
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
                    report["chunks_inserted"] = int(report["chunks_inserted"]) + len(batch)
        except Exception:
            continue

    print(json.dumps(report, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
