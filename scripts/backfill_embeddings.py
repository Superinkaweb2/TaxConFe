import argparse
import json
from pathlib import Path
import sys
from dotenv import load_dotenv

ROOT_DIR = Path(__file__).resolve().parents[1]
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from backend.db.supabase_client import SupabaseRestClient
from backend.services.embedding_service import EmbeddingService, format_pgvector_literal


def backfill_embeddings(batch_size: int = 32, max_rows: int = 4000) -> dict[str, int]:
    client = SupabaseRestClient()
    embedder = EmbeddingService()
    if not embedder.is_enabled():
        raise RuntimeError("ENABLE_VECTOR_EMBEDDINGS esta deshabilitado")

    doc_rows = client.select(
        "normative_documents",
        params={"select": "id,norm_number,title", "limit": "500"},
    )
    docs_by_id = {row["id"]: row for row in doc_rows}

    total_updated = 0
    total_failed = 0
    offset = 0

    while total_updated + total_failed < max_rows:
        rows = client.select(
            "normative_chunks",
            params={
                "select": "id,document_id,article_ref,content",
                "embedding": "is.null",
                "limit": str(batch_size),
                "offset": str(offset),
            },
        )
        if not rows:
            break

        passages = []
        for row in rows:
            doc = docs_by_id.get(row["document_id"], {})
            header = f"{doc.get('norm_number', '')} {doc.get('title', '')} {row.get('article_ref') or ''}".strip()
            passages.append(f"{header}\n{row['content']}")

        vectors = embedder.embed_passages(passages)
        if not vectors:
            raise RuntimeError("No se pudo cargar fastembed ni sentence_transformers para calcular embeddings")

        for row, vec in zip(rows, vectors):
            try:
                client.update(
                    "normative_chunks",
                    match_params={"id": f"eq.{row['id']}"},
                    payload={"embedding": format_pgvector_literal(vec)},
                )
                total_updated += 1
            except Exception:
                total_failed += 1
                offset += 1

    return {"updated": total_updated, "failed": total_failed}


def main() -> None:
    load_dotenv(ROOT_DIR / ".env", override=True)
    parser = argparse.ArgumentParser(prog="backfill_embeddings")
    parser.add_argument("--batch-size", type=int, default=32)
    parser.add_argument("--max-rows", type=int, default=4000)
    args = parser.parse_args()
    result = backfill_embeddings(batch_size=args.batch_size, max_rows=args.max_rows)
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
