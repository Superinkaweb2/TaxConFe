import json
from pathlib import Path
import sys
from dotenv import load_dotenv

ROOT_DIR = Path(__file__).resolve().parents[1]
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from backend.db.supabase_client import SupabaseRestClient


NOISY_CHUNK_MARKERS = (
    "tacna tumbes ucayali",
    "black friday",
    "chatea con nosotros",
    "seleccionar sede",
    "mapa de macroprocesos",
    "consultar registro de visitas",
    "asistente virtual sofia",
    "cargando normas",
    "suscribete al diario",
)

NOISY_DOC_TITLES = (
    "consultar registro de visitas",
    "guia-usuario",
)


def main() -> None:
    load_dotenv(ROOT_DIR / ".env", override=True)
    client = SupabaseRestClient()

    deleted_chunks = 0
    deleted_docs = 0

    offset = 0
    page_size = 1000
    noisy_chunk_ids: list[str] = []
    while offset < 6000:
        rows = client.select(
            "normative_chunks",
            params={"select": "id,content", "limit": str(page_size), "offset": str(offset)},
        )
        if not rows:
            break
        for row in rows:
            lower = str(row.get("content") or "").lower()
            if any(marker in lower for marker in NOISY_CHUNK_MARKERS):
                noisy_chunk_ids.append(str(row["id"]))
        if len(rows) < page_size:
            break
        offset += page_size

    for start in range(0, len(noisy_chunk_ids), 40):
        batch = noisy_chunk_ids[start : start + 40]
        deleted_chunks += client.delete("normative_chunks", {"id": f"in.({','.join(batch)})"})

    docs = client.select("normative_documents", params={"select": "id,title", "limit": "500"})
    for doc in docs:
        title_lower = str(doc.get("title") or "").lower()
        if any(bad in title_lower for bad in NOISY_DOC_TITLES):
            doc_id = str(doc["id"])
            client.delete("normative_chunks", {"document_id": f"eq.{doc_id}"})
            deleted_docs += client.delete("normative_documents", {"id": f"eq.{doc_id}"})

    print(
        json.dumps(
            {
                "supabase_url": client.base_url,
                "noisy_chunks_deleted": deleted_chunks,
                "noisy_docs_deleted": deleted_docs,
            },
            indent=2,
        )
    )


if __name__ == "__main__":
    main()
