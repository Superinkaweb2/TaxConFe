import hashlib
import json
from pathlib import Path
import re
import sys
from urllib.parse import urljoin
import uuid
from dotenv import load_dotenv
import httpx

ROOT_DIR = Path(__file__).resolve().parents[1]
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from backend.db.supabase_client import SupabaseRestClient
from data_pipeline.processing.hierarchical_chunker import HierarchicalChunker
from data_pipeline.schemas import NormativeDocument, SourceHierarchyLevel
from data_pipeline.scrapers.http_utils import fetch_url_as_artifact


INDEX_SEEDS: list[tuple[str, str, str, str]] = [
    ("TUO LIR (D.S. 179-2004-EF)", "sunat", "D.S. N° 179-2004-EF", "https://www.sunat.gob.pe/legislacion/renta/ley/fdetalle.htm"),
    ("Reglamento LIR (D.S. 122-94-EF)", "sunat", "D.S. N° 122-94-EF", "https://www.sunat.gob.pe/legislacion/renta/regla/fdetalle.htm"),
    ("TUO Código Tributario (D.S. 133-2013-EF)", "sunat", "D.S. N° 133-2013-EF", "https://www.sunat.gob.pe/legislacion/codigo/fdetalle.htm"),
    ("TUO Ley IGV (D.S. 055-99-EF)", "sunat", "D.S. N° 055-99-EF", "https://www.sunat.gob.pe/legislacion/igv/ley/fdetalle.htm"),
    ("Reglamento IGV (D.S. 029-94-EF)", "sunat", "D.S. N° 029-94-EF", "https://www.sunat.gob.pe/legislacion/igv/regla/fdetalle.htm"),
]

DIRECT_NORMS: list[tuple[str, str, str, str]] = [
    ("Decreto Legislativo 1269 - Régimen MYPE Tributario", "sunat", "D.Leg. N° 1269", "https://www.sunat.gob.pe/legislacion/mype/dl1269.htm"),
    ("Decreto Legislativo 1372 - Beneficiario Final", "sunat", "D.Leg. N° 1372", "https://www.sunat.gob.pe/legislacion/beneficiarioFinal/dl1372.htm"),
    ("Decreto Supremo 145-2019-EF - Parámetros Norma XVI", "sunat", "D.S. N° 145-2019-EF", "https://www.sunat.gob.pe/legislacion/normaXVI/ds145-2019-ef.pdf"),
    ("Resolución de Superintendencia 183-2004/SUNAT - SPOT Detracciones", "sunat", "R.S. N° 183-2004/SUNAT", "https://www.sunat.gob.pe/legislacion/superin/2004/183.htm"),
    ("Resolución de Superintendencia 123-2022/SUNAT - Guía de Remisión Electrónica", "sunat", "R.S. N° 123-2022/SUNAT", "https://www.sunat.gob.pe/legislacion/superin/2022/123-2022.pdf"),
    ("TUO Ley 28194 - Bancarización e ITF", "sunat", "D.S. N° 150-2007-EF (Ley 28194)", "https://www.sunat.gob.pe/legislacion/itf/ley/index.html"),
    ("Resolución de Superintendencia 063-2007/SUNAT - Régimen de Gradualidad", "sunat", "R.S. N° 063-2007/SUNAT", "https://www.sunat.gob.pe/legislacion/superin/2007/063.htm"),
]

HEADERS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36",
    "Accept-Language": "es-PE,es;q=0.9",
}


FALLBACK_CHAPTERS: dict[str, list[tuple[str, str]]] = {
    "TUO LIR (D.S. 179-2004-EF)": [
        (f"https://www.sunat.gob.pe/legislacion/renta/ley/cap{rom}.pdf", f"Capítulo {rom.upper()}")
        for rom in ["i", "ii", "iii", "iv", "v", "vi", "vii", "viii", "ix", "x", "xi", "xii", "xiii", "xiv", "xv", "xvi", "xvii"]
    ],
    "Reglamento LIR (D.S. 122-94-EF)": [
        (f"https://www.sunat.gob.pe/legislacion/renta/regla/cap{i}.pdf", f"Capítulo {i}") for i in range(1, 19)
    ] + [
        (f"https://www.sunat.gob.pe/legislacion/renta/regla/cap{i}.htm", f"Capítulo {i}") for i in range(1, 19)
    ],
    "TUO Código Tributario (D.S. 133-2013-EF)": [
        ("https://www.sunat.gob.pe/legislacion/codigo/titulopr.htm", "Título Preliminar"),
        ("https://www.sunat.gob.pe/legislacion/codigo/libro1/libro.htm", "Libro I - La Obligación Tributaria"),
        ("https://www.sunat.gob.pe/legislacion/codigo/libro2/libro.htm", "Libro II - La Administración Tributaria"),
        ("https://www.sunat.gob.pe/legislacion/codigo/libro3/libro.htm", "Libro III - Procedimientos Tributarios"),
        ("https://www.sunat.gob.pe/legislacion/codigo/libro4/libro.htm", "Libro IV - Infracciones y Sanciones"),
        ("https://www.sunat.gob.pe/legislacion/codigo/libro1.htm", "Libro I"),
        ("https://www.sunat.gob.pe/legislacion/codigo/libro2.htm", "Libro II"),
        ("https://www.sunat.gob.pe/legislacion/codigo/libro3.htm", "Libro III"),
        ("https://www.sunat.gob.pe/legislacion/codigo/libro4.htm", "Libro IV"),
        ("https://www.sunat.gob.pe/legislacion/codigo/libro1/titulo1.htm", "Libro I Título I"),
        ("https://www.sunat.gob.pe/legislacion/codigo/libro1/titulo2.htm", "Libro I Título II"),
        ("https://www.sunat.gob.pe/legislacion/codigo/libro1/titulo3.htm", "Libro I Título III"),
        ("https://www.sunat.gob.pe/legislacion/codigo/libro2/titulo1.htm", "Libro II Título I"),
        ("https://www.sunat.gob.pe/legislacion/codigo/libro2/titulo2.htm", "Libro II Título II"),
        ("https://www.sunat.gob.pe/legislacion/codigo/libro2/titulo3.htm", "Libro II Título III"),
        ("https://www.sunat.gob.pe/legislacion/codigo/libro3/titulo1.htm", "Libro III Título I"),
        ("https://www.sunat.gob.pe/legislacion/codigo/libro3/titulo2.htm", "Libro III Título II"),
        ("https://www.sunat.gob.pe/legislacion/codigo/libro3/titulo3.htm", "Libro III Título III"),
        ("https://www.sunat.gob.pe/legislacion/codigo/libro4/titulo1.htm", "Libro IV Título I"),
        ("https://www.sunat.gob.pe/legislacion/codigo/libro4/titulo2.htm", "Libro IV Título II"),
    ],
    "Reglamento IGV (D.S. 029-94-EF)": [
        (f"https://www.sunat.gob.pe/legislacion/igv/regla/cap{i}.htm", f"Capítulo {i}") for i in range(1, 15)
    ] + [
        (f"https://www.sunat.gob.pe/legislacion/igv/regla/cap{i}.pdf", f"Capítulo {i}") for i in range(1, 15)
    ],
}


def discover_chapter_links(index_url: str, group_label: str = "") -> list[tuple[str, str]]:
    base_dir = index_url.rsplit("/", 1)[0] + "/"
    results: list[tuple[str, str]] = []
    seen: set[str] = set()
    to_visit = [index_url]
    visited: set[str] = set()
    try:
        with httpx.Client(timeout=20.0, follow_redirects=True, headers=HEADERS, verify=False) as http:
            while to_visit and len(visited) < 8:
                current = to_visit.pop(0)
                if current in visited:
                    continue
                visited.add(current)
                resp = http.get(current)
                if resp.status_code != 200:
                    continue
                html = resp.text
                for frame_match in re.finditer(r'(?:frame|iframe)[^>]+src=["\']([^"\'#]+)["\']', html, re.I):
                    f_url = urljoin(current, frame_match.group(1).strip())
                    if f_url.startswith(base_dir) and f_url not in visited:
                        to_visit.append(f_url)
                for match in re.finditer(r'href=["\']([^"\'#]+)["\'][^>]*>(.*?)</a>', html, re.I | re.S):
                    href = match.group(1).strip()
                    label = re.sub(r"<[^>]+>", " ", match.group(2))
                    label = re.sub(r"\s+", " ", label).strip()
                    if not href or href.lower().startswith(("javascript:", "mailto:")):
                        continue
                    full_url = urljoin(current, href)
                    low = full_url.lower()
                    if not full_url.startswith(base_dir):
                        continue
                    if not low.endswith((".pdf", ".htm", ".html")):
                        continue
                    if any(skip in low for skip in ("fdetalle", "indice", "menu", "frame", "sumilla", "index")):
                        if full_url not in visited and len(to_visit) < 6:
                            to_visit.append(full_url)
                        continue
                    if full_url not in seen:
                        seen.add(full_url)
                        results.append((full_url, label or Path(full_url).name))
    except Exception:
        pass
    if not results and group_label in FALLBACK_CHAPTERS:
        return FALLBACK_CHAPTERS[group_label]
    return results


def ingest_url(
    client: SupabaseRestClient,
    chunker: HierarchicalChunker,
    out_dir: Path,
    group_label: str,
    source_name: str,
    norm_number: str,
    url: str,
    chapter_label: str,
) -> tuple[bool, int, str]:
    try:
        artifact = fetch_url_as_artifact(source_name=source_name, url=url, output_dir=out_dir)
    except Exception:
        return False, 0, "skip_empty_or_failed"
    if artifact is None or len((artifact.raw_content or "").strip()) < 250:
        return False, 0, "skip_empty_or_failed"

    text = artifact.raw_content.strip()
    content_hash = hashlib.sha256(text.encode("utf-8")).hexdigest()
    existing = client.select(
        "normative_documents",
        params={"select": "id", "content_hash": f"eq.{content_hash}"},
    )
    if existing:
        return False, 0, "already_exists"

    safe_name = re.sub(r"[^a-zA-Z0-9_-]+", "_", f"{norm_number}_{chapter_label}")[:80]
    (out_dir / f"{safe_name}.txt").write_text(text, encoding="utf-8")

    doc_id = str(uuid.uuid4())
    title = f"{group_label} — {chapter_label}"[:240]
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
        return False, 0, "no_chunks"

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
    return True, len(rows), "inserted"


def main() -> None:
    load_dotenv(ROOT_DIR / ".env", override=True)
    client = SupabaseRestClient()
    chunker = HierarchicalChunker()
    out_dir = ROOT_DIR / "data" / "raw" / "tuos"
    out_dir.mkdir(parents=True, exist_ok=True)

    summary: dict[str, dict[str, int]] = {}
    total_docs = 0
    total_chunks = 0
    total_existing = 0
    total_failed = 0

    for group_label, source_name, norm_number, index_url in INDEX_SEEDS:
        chapters = discover_chapter_links(index_url, group_label)
        stats = {"chapters_found": len(chapters), "docs_inserted": 0, "chunks_inserted": 0, "already_existed": 0, "failed": 0}
        for ch_url, ch_label in chapters:
            ok, n_chunks, status = ingest_url(
                client, chunker, out_dir, group_label, source_name, norm_number, ch_url, ch_label
            )
            if ok:
                stats["docs_inserted"] += 1
                stats["chunks_inserted"] += n_chunks
                total_docs += 1
                total_chunks += n_chunks
            elif status == "already_exists":
                stats["already_existed"] += 1
                total_existing += 1
            else:
                stats["failed"] += 1
                total_failed += 1
        summary[group_label] = stats

    direct_stats = {"targets": len(DIRECT_NORMS), "docs_inserted": 0, "chunks_inserted": 0, "already_existed": 0, "failed": 0}
    for label, source_name, norm_number, url in DIRECT_NORMS:
        ok, n_chunks, status = ingest_url(
            client, chunker, out_dir, label, source_name, norm_number, url, label
        )
        if ok:
            direct_stats["docs_inserted"] += 1
            direct_stats["chunks_inserted"] += n_chunks
            total_docs += 1
            total_chunks += n_chunks
        elif status == "already_exists":
            direct_stats["already_existed"] += 1
            total_existing += 1
        else:
            direct_stats["failed"] += 1
            total_failed += 1
    summary["Decretos y Resoluciones Clave"] = direct_stats

    print(
        json.dumps(
            {
                "total_docs_inserted": total_docs,
                "total_chunks_inserted": total_chunks,
                "total_already_existed": total_existing,
                "total_failed_or_empty": total_failed,
                "by_group": summary,
            },
            indent=2,
            ensure_ascii=False,
        )
    )


if __name__ == "__main__":
    main()
