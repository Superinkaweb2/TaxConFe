import hashlib
import json
from pathlib import Path
import re
import sys
import uuid
from dotenv import load_dotenv

ROOT_DIR = Path(__file__).resolve().parents[1]
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from backend.db.supabase_client import SupabaseRestClient
from data_pipeline.processing.hierarchical_chunker import HierarchicalChunker
from data_pipeline.schemas import NormativeDocument, SourceHierarchyLevel
from data_pipeline.scrapers.http_utils import fetch_url_as_artifact


GAP_OFFICIAL_TARGETS: list[tuple[str, str, str, str]] = [
    ("TUO Código Tributario — Tabla I Infracciones y Sanciones", "sunat", "D.S. N° 133-2013-EF (Tabla I)", "https://www.sunat.gob.pe/legislacion/codigo/libro4/tabla1.htm"),
    ("TUO Código Tributario — Tabla II Infracciones y Sanciones", "sunat", "D.S. N° 133-2013-EF (Tabla II)", "https://www.sunat.gob.pe/legislacion/codigo/libro4/tabla2.htm"),
    ("TUO Código Tributario — Tabla III Infracciones y Sanciones", "sunat", "D.S. N° 133-2013-EF (Tabla III)", "https://www.sunat.gob.pe/legislacion/codigo/libro4/tabla3.htm"),
    ("TUO Código Tributario — Libro I Título III Prescripción y Extinción", "sunat", "D.S. N° 133-2013-EF", "https://www.sunat.gob.pe/legislacion/codigo/libro1/titulo3.htm"),
    ("TUO Código Tributario — Libro III Título IV Queja y Otros", "sunat", "D.S. N° 133-2013-EF", "https://www.sunat.gob.pe/legislacion/codigo/libro3/titulo4.htm"),
    ("Decreto Legislativo N° 1269 — Régimen MYPE Tributario", "sunat", "D.Leg. N° 1269", "https://www.sunat.gob.pe/legislacion/mype/dl1269.htm"),
    ("Decreto Supremo N° 403-2016-EF — Reglamento Régimen MYPE Tributario", "sunat", "D.S. N° 403-2016-EF", "https://www.sunat.gob.pe/legislacion/mype/ds403-2016.htm"),
    ("Ley N° 29215 — Crédito Fiscal y Plazo de Anotación 12 Meses", "sunat", "Ley N° 29215", "https://www.sunat.gob.pe/legislacion/leyes/2008/l29215.htm"),
    ("Decreto Supremo N° 086-2020-EF — Desmedros de Existencias", "sunat", "D.S. N° 086-2020-EF", "https://www.sunat.gob.pe/legislacion/normas/2020/ds086-2020-ef.pdf"),
    ("Resolución de Superintendencia N° 112-2021/SUNAT — SIRE RVIE", "sunat", "R.S. N° 112-2021/SUNAT", "https://www.sunat.gob.pe/legislacion/superin/2021/112-2021.pdf"),
    ("Resolución de Superintendencia N° 040-2022/SUNAT — SIRE RCE", "sunat", "R.S. N° 040-2022/SUNAT", "https://www.sunat.gob.pe/legislacion/superin/2022/040-2022.pdf"),
    ("Resolución de Superintendencia N° 183-2004/SUNAT — SPOT Anexo 3", "sunat", "R.S. N° 183-2004/SUNAT", "https://www.sunat.gob.pe/legislacion/superin/2004/183.htm"),
    ("TUO Ley del IGV — Capítulo VI Crédito Fiscal (Arts. 18-24)", "sunat", "D.S. N° 055-99-EF", "https://www.sunat.gob.pe/legislacion/igv/ley/capitul6.htm"),
    ("TUO Ley del IGV — Capítulo VI Crédito Fiscal PDF", "sunat", "D.S. N° 055-99-EF", "https://www.sunat.gob.pe/legislacion/igv/ley/capitul6.pdf"),
    ("CDI Perú-Brasil — Convenio y Protocolo Oficial MEF", "tribunal_fiscal_mef", "CDI Perú-Brasil (D.S. 042-2009-RE)", "https://www.mef.gob.pe/contenidos/tributos/cv_dbl_imp/Convenio_Peru_Brasil_DT.pdf"),
    ("CDI Perú-Japón — Convenio Oficial MEF", "tribunal_fiscal_mef", "CDI Perú-Japón", "https://www.mef.gob.pe/contenidos/tributos/cv_dbl_imp/CDI_Japon.pdf"),
    ("Decreto Legislativo N° 1261 — Tasa IR 29.5% y Dividendos 5%", "sunat", "D.Leg. N° 1261", "https://www.sunat.gob.pe/legislacion/renta/dl1261.pdf"),
    ("Decreto Legislativo N° 1529 — Bancarización S/ 2,000 / US$ 500", "sunat", "D.Leg. N° 1529", "https://www.sunat.gob.pe/legislacion/itf/dl1529.pdf"),
]


def main() -> None:
    load_dotenv(ROOT_DIR / ".env", override=True)
    client = SupabaseRestClient()
    chunker = HierarchicalChunker()
    out_dir = ROOT_DIR / "data" / "raw" / "gap_norms"
    out_dir.mkdir(parents=True, exist_ok=True)

    inserted_docs = 0
    inserted_chunks = 0
    existed = 0
    failed = 0
    details: list[dict] = []

    for title, source_name, norm_number, url in GAP_OFFICIAL_TARGETS:
        try:
            artifact = fetch_url_as_artifact(source_name=source_name, url=url, output_dir=out_dir, timeout=20)
            text = (artifact.raw_content or "").strip()
            if len(text) < 250:
                failed += 1
                details.append({"norm": norm_number, "status": "empty", "url": url})
                continue
            content_hash = hashlib.sha256(text.encode("utf-8")).hexdigest()
            existing = client.select(
                "normative_documents",
                params={"select": "id", "content_hash": f"eq.{content_hash}"},
            )
            if existing:
                existed += 1
                details.append({"norm": norm_number, "status": "already_exists", "url": url})
                continue
            doc_id = str(uuid.uuid4())
            document = NormativeDocument(
                document_id=doc_id,
                source_name=source_name,
                source_url=url,
                norm_number=norm_number,
                title=title,
                hierarchy_level=SourceHierarchyLevel.NORMA_VIGENTE,
                is_citable=True,
                content_hash=content_hash,
                raw_text=text,
            )
            chunks = chunker.chunk(document)
            if not chunks:
                failed += 1
                details.append({"norm": norm_number, "status": "no_chunks", "url": url})
                continue
            client.insert(
                "normative_documents",
                {
                    "id": doc_id,
                    "source_name": source_name,
                    "source_url": url,
                    "norm_number": norm_number,
                    "title": title,
                    "hierarchy_level": int(SourceHierarchyLevel.NORMA_VIGENTE),
                    "is_citable": True,
                    "content_hash": content_hash,
                },
            )
            rows = [
                {
                    "id": c.chunk_id,
                    "document_id": c.document_id,
                    "chunk_index": c.chunk_index,
                    "article_ref": c.article_ref,
                    "content": c.content,
                    "hierarchy_level": int(c.hierarchy_level),
                    "is_citable": c.is_citable,
                }
                for c in chunks
            ]
            for i in range(0, len(rows), 50):
                client.insert("normative_chunks", rows[i : i + 50])
            inserted_docs += 1
            inserted_chunks += len(rows)
            details.append({"norm": norm_number, "status": "inserted", "chunks": len(rows), "url": url})
        except Exception as exc:
            failed += 1
            details.append({"norm": norm_number, "status": f"error: {str(exc)[:80]}", "url": url})

    print(
        json.dumps(
            {
                "inserted_docs": inserted_docs,
                "inserted_chunks": inserted_chunks,
                "already_existed": existed,
                "failed": failed,
                "details": details,
            },
            indent=2,
            ensure_ascii=False,
        )
    )


if __name__ == "__main__":
    main()
