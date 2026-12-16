import hashlib
from pathlib import Path
import re
import unicodedata
from urllib.parse import parse_qs, unquote, urlparse
import uuid
from bs4 import BeautifulSoup
import requests
from data_pipeline.processing.hierarchical_chunker import HierarchicalChunker
from data_pipeline.schemas import NormativeChunk, NormativeDocument, SourceHierarchyLevel
from data_pipeline.scrapers.http_utils import DEFAULT_HEADERS, fetch_url_as_artifact


OFFICIAL_LIVE_DOMAINS = (
    "sunat.gob.pe",
    "elperuano.pe",
    "mef.gob.pe",
    "gob.pe",
    "sbs.gob.pe",
    "congreso.gob.pe",
)


def _norm(text: str) -> str:
    decomposed = unicodedata.normalize("NFKD", text.lower())
    return "".join(ch for ch in decomposed if not unicodedata.combining(ch))


def _extract_ddg_url(href: str) -> str:
    if "uddg=" in href:
        parsed = urlparse(href)
        qs = parse_qs(parsed.query)
        target = qs.get("uddg", [""])[0]
        return unquote(target)
    return href


def _classify_live_source(url: str) -> str:
    host = urlparse(url).netloc.lower()
    if "sunat.gob.pe" in host:
        return "sunat"
    if "elperuano.pe" in host:
        return "el_peruano"
    if "mef.gob.pe" in host:
        return "tribunal_fiscal_mef"
    if "sbs.gob.pe" in host:
        return "sbs"
    if "congreso.gob.pe" in host:
        return "congreso"
    return "gob_pe_congreso"


def search_official_portals_live(
    question: str,
    required_terms: set[str],
    max_results: int = 2,
    timeout: int = 10,
) -> list[NormativeChunk]:
    clean_q = re.sub(r"[¿?¡!\"']", " ", question).strip()
    site_filter = "site:sunat.gob.pe OR site:mef.gob.pe OR site:elperuano.pe OR site:gob.pe OR site:sbs.gob.pe"
    search_query = f"({site_filter}) {clean_q[:160]}"

    try:
        resp = requests.post(
            "https://html.duckduckgo.com/html/",
            data={"q": search_query, "kl": "pe-es"},
            headers=DEFAULT_HEADERS,
            timeout=timeout,
        )
        resp.raise_for_status()
    except Exception:
        return []

    soup = BeautifulSoup(resp.text, "lxml")
    candidate_urls: list[str] = []
    seen: set[str] = set()
    for a in soup.select("a.result__a"):
        raw_href = a.get("href") or ""
        real_url = _extract_ddg_url(raw_href)
        parsed = urlparse(real_url)
        if parsed.scheme not in ("http", "https"):
            continue
        host = parsed.netloc.lower()
        if not any(dom in host for dom in OFFICIAL_LIVE_DOMAINS):
            continue
        if real_url not in seen:
            seen.add(real_url)
            candidate_urls.append(real_url)
        if len(candidate_urls) >= 5:
            break

    if not candidate_urls:
        return []

    chunker = HierarchicalChunker()
    best_chunks: list[tuple[int, NormativeChunk]] = []
    out_dir = Path("data/raw/live_fallback")

    for url in candidate_urls:
        try:
            source_name = _classify_live_source(url)
            artifact = fetch_url_as_artifact(
                source_name=source_name,
                url=url,
                output_dir=out_dir / source_name,
                timeout=timeout,
            )
            raw_text = (artifact.raw_content or "").strip()
            if len(raw_text) < 200:
                continue
            doc_id = str(uuid.uuid4())
            content_hash = hashlib.sha256(raw_text.encode("utf-8")).hexdigest()
            level = artifact.hierarchy_level
            if level == SourceHierarchyLevel.SENAL_ESPECIALISTA_NO_CITABLE:
                level = SourceHierarchyLevel.INFORME_OFICIO_SUNAT
            document = NormativeDocument(
                document_id=doc_id,
                source_name=source_name,
                source_url=url,
                norm_number=artifact.norm_number,
                title=artifact.title,
                effective_from=artifact.effective_from,
                hierarchy_level=level,
                is_citable=True,
                content_hash=content_hash,
                raw_text=raw_text,
            )
            chunks = chunker.chunk(document)
            for ch in chunks:
                norm_body = _norm(f"{ch.norm_number} {ch.article_ref or ''} {ch.content}")
                hits = sum(1 for term in required_terms if term in norm_body)
                if required_terms and hits == 0:
                    continue
                best_chunks.append((hits, ch))
        except Exception:
            continue

    if not best_chunks:
        return []
    best_chunks.sort(key=lambda item: item[0], reverse=True)
    return [ch for _, ch in best_chunks[:max_results]]
