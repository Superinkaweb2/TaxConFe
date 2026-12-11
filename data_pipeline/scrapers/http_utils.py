from pathlib import Path
from typing import Iterable
from urllib.parse import urljoin, urlparse
from bs4 import BeautifulSoup
import requests
from data_pipeline.extractors.html_extractor import HtmlTextExtractor
from data_pipeline.extractors.pdf_extractor import PdfTextExtractor
from data_pipeline.processing.metadata_classifier import classify_normative_metadata
from data_pipeline.scrapers.base import OfficialScraperSource, ScrapedArtifact


DEFAULT_HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/126.0.0.0 Safari/537.36"
    ),
    "Accept-Language": "es-PE,es;q=0.9,en;q=0.5",
}

TAX_KEYWORDS = (
    "igv",
    "renta",
    "sunat",
    "tribut",
    "impuesto",
    "detracc",
    "retenc",
    "percepc",
    "sire",
    "comprobante",
    "621",
    "617",
    "codigo tributario",
    "código tributario",
    "no domiciliado",
    "tuo",
    "informe",
    "oficio",
    "capitul",
    "titul",
    "decreto",
    "ley",
    "resolucion",
    "resolución",
    "tribunal fiscal",
    "rtf",
    "jurisprudencia",
    "observancia obligatoria",
    "tipo de cambio",
    "sbs",
    "superintendencia",
    "dispositivo",
    "cdi",
    "convenio",
)

IGNORED_URL_PATTERNS = (
    "/noticia/",
    "guia-usuario",
    "guia1.pdf",
    "login.html",
    "inicio.aspx",
    "constituciones.aspx",
    "facebook.com",
    "twitter.com",
    "youtube.com",
)

LEGAL_PROSE_MARKERS = (
    "artículo",
    "articulo",
    "art.",
    "decreta",
    "resuelve",
    "considerando",
    "capítulo",
    "capitulo",
    "disposición",
    "disposicion",
    "impuesto general a las ventas",
    "impuesto a la renta",
    "crédito fiscal",
    "credito fiscal",
    "contribuyente",
    "retención",
    "retencion",
    "convenio",
    "tribunal fiscal",
    "tipo de cambio",
    "superintendencia de banca",
)

SPA_SHELL_MARKERS = (
    "cargando normas",
    "título de la ventana modal",
    "titulo de la ventana modal",
    "suscríbete al diario",
    "publica en el diario oficial",
    "habilite javascript",
    "enable javascript",
)


def is_tax_relevant(text: str, url: str) -> bool:
    lower_url = url.lower()
    if any(bad in lower_url for bad in IGNORED_URL_PATTERNS):
        return False
    combined = f"{text} {url}".lower()
    return any(kw in combined for kw in TAX_KEYWORDS)


def is_substantive_legal_document(text: str) -> bool:
    cleaned = text.strip()
    if len(cleaned) < 220:
        return False
    lower = cleaned.lower()
    if any(marker in lower for marker in SPA_SHELL_MARKERS):
        return False
    if "tipo de cambio" in lower and ("compra" in lower or "venta" in lower or "sbs" in lower):
        return True
    if len(cleaned) < 420:
        return False
    lines = [ln.strip() for ln in cleaned.splitlines() if ln.strip()]
    if not lines:
        return False
    prose_lines = [ln for ln in lines if len(ln) >= 50]
    if len(prose_lines) < 2:
        return False
    if not any(marker in lower for marker in LEGAL_PROSE_MARKERS):
        return False
    return True


def discover_links_from_seeds(
    seed_urls: Iterable[str],
    allowed_domains: tuple[str, ...],
    max_links: int = 8,
    timeout: int = 15,
    include_seeds: bool = False,
    direct_urls: Iterable[str] = (),
) -> list[str]:
    discovered: list[str] = []
    seen: set[str] = set()

    for direct in direct_urls:
        if len(discovered) >= max_links:
            return discovered[:max_links]
        if direct not in seen:
            seen.add(direct)
            discovered.append(direct)

    for seed in seed_urls:
        if len(discovered) >= max_links:
            break
        try:
            resp = requests.get(seed, headers=DEFAULT_HEADERS, timeout=timeout)
            resp.raise_for_status()
        except Exception:
            continue

        if include_seeds and seed not in seen:
            seen.add(seed)
            discovered.append(seed)

        if "html" not in resp.headers.get("Content-Type", "").lower():
            continue

        soup = BeautifulSoup(resp.text, "lxml")
        candidates: list[tuple[str, str]] = []
        for frame in soup.find_all(["frame", "iframe"], src=True):
            candidates.append((frame["src"].strip(), frame.get("name", "")))
        for anchor in soup.find_all("a", href=True):
            candidates.append((anchor["href"].strip(), anchor.get_text(" ", strip=True)))

        for href, label in candidates:
            if len(discovered) >= max_links:
                break
            if not href or href.startswith("#") or href.startswith("javascript:") or href.startswith("mailto:"):
                continue
            full_url = urljoin(seed, href)
            parsed = urlparse(full_url)
            if parsed.scheme not in ("http", "https"):
                continue
            if parsed.path in ("", "/", "/normaslegales"):
                continue
            host = parsed.netloc.lower()
            if not any(domain in host for domain in allowed_domains):
                continue
            if full_url not in seen and is_tax_relevant(label, full_url):
                seen.add(full_url)
                discovered.append(full_url)

    return discovered[:max_links]


def fetch_url_as_artifact(
    source_name: OfficialScraperSource,
    url: str,
    output_dir: Path,
    timeout: int = 20,
) -> ScrapedArtifact:
    resp = requests.get(url, headers=DEFAULT_HEADERS, timeout=timeout)
    resp.raise_for_status()

    content_type_header = resp.headers.get("Content-Type", "").lower()
    is_pdf = "application/pdf" in content_type_header or url.lower().endswith(".pdf")
    is_plain = "text/plain" in content_type_header or url.lower().endswith(".txt")

    output_dir.mkdir(parents=True, exist_ok=True)
    safe_name = urlparse(url).path.strip("/").replace("/", "_") or f"{source_name}_doc"
    safe_name = safe_name[-80:]

    if is_pdf:
        pdf_extractor = PdfTextExtractor()
        raw_text = pdf_extractor.extract_bytes(resp.content, f"{safe_name}.pdf")
        local_path = output_dir / f"{safe_name}.pdf"
        local_path.write_bytes(resp.content)
        detected = classify_normative_metadata(
            text=raw_text,
            filename=f"{safe_name}.pdf",
            url=url,
            fallback_source=source_name,
        )
        return ScrapedArtifact(
            source_name=source_name,
            url=url,
            content_type="pdf",
            norm_number=detected.norm_number,
            title=detected.title,
            effective_from=detected.effective_from,
            hierarchy_level=detected.hierarchy_level,
            local_path=local_path,
            raw_content=raw_text,
        )

    if is_plain:
        raw_text = resp.text.strip()
        if "tipocambio" in url.lower():
            raw_text = (
                "Tipo de Cambio Oficial SBS publicado por SUNAT (compra y venta diaria aplicable a IGV y Renta):\n"
                + raw_text
            )
        local_path = output_dir / f"{safe_name}.txt"
        local_path.write_text(raw_text, encoding="utf-8")
        detected = classify_normative_metadata(
            text=raw_text,
            filename=f"{safe_name}.txt",
            url=url,
            fallback_source=source_name,
        )
        return ScrapedArtifact(
            source_name=source_name,
            url=url,
            content_type="html",
            norm_number=detected.norm_number,
            title=detected.title,
            effective_from=detected.effective_from,
            hierarchy_level=detected.hierarchy_level,
            local_path=local_path,
            raw_content=raw_text,
        )

    html_extractor = HtmlTextExtractor()
    html_text = resp.text
    raw_text = html_extractor.extract(html_text)
    html_title = html_extractor.extract_title(html_text)
    local_path = output_dir / f"{safe_name}.txt"
    if is_substantive_legal_document(raw_text):
        local_path.write_text(raw_text, encoding="utf-8")

    detected = classify_normative_metadata(
        text=f"{html_title}\n{raw_text}",
        filename=safe_name,
        url=url,
        fallback_source=source_name,
    )
    return ScrapedArtifact(
        source_name=source_name,
        url=url,
        content_type="html",
        norm_number=detected.norm_number,
        title=html_title or detected.title,
        effective_from=detected.effective_from,
        hierarchy_level=detected.hierarchy_level,
        local_path=local_path,
        raw_content=raw_text,
    )
