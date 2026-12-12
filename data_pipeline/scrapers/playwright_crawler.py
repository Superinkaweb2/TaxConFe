from collections import deque
from dataclasses import dataclass
import hashlib
import json
from pathlib import Path
import re
from typing import Optional
from urllib.parse import urljoin, urlparse
from bs4 import BeautifulSoup
from data_pipeline.extractors.html_extractor import HtmlTextExtractor
from data_pipeline.processing.metadata_classifier import classify_normative_metadata
from data_pipeline.scrapers.base import OfficialScraperSource, ScrapedArtifact
from data_pipeline.scrapers.http_utils import (
    IGNORED_URL_PATTERNS,
    format_sunat_vencimientos_txt,
    is_substantive_legal_document,
    is_tax_relevant,
)


@dataclass
class DynamicSeed:
    source_name: OfficialScraperSource
    url: str
    allowed_domains: tuple[str, ...]
    title_hint: str
    wait_selector: Optional[str] = None


DYNAMIC_PORTAL_SEEDS: tuple[DynamicSeed, ...] = (
    DynamicSeed(
        source_name="sunat",
        url="https://www.sunat.gob.pe/",
        allowed_domains=("sunat.gob.pe",),
        title_hint="Portal SUNAT - Cronogramas y Normativa",
        wait_selector="table",
    ),
    DynamicSeed(
        source_name="sunat",
        url="https://www.sunat.gob.pe/orientacion/cronogramas/2026/cObligacionMensual2026.html",
        allowed_domains=("sunat.gob.pe",),
        title_hint="SUNAT - Cronogramas Oficiales 2026",
        wait_selector="table",
    ),
    DynamicSeed(
        source_name="el_peruano",
        url="https://elperuano.pe/normaslegales",
        allowed_domains=("elperuano.pe",),
        title_hint="Diario Oficial El Peruano - Normas Legales",
    ),
    DynamicSeed(
        source_name="congreso",
        url="https://www.congreso.gob.pe/",
        allowed_domains=("congreso.gob.pe",),
        title_hint="Congreso de la República - Legislación",
    ),
    DynamicSeed(
        source_name="gob_pe_congreso",
        url="https://www.gob.pe/institucion/congreso-de-la-republica/normas-legales",
        allowed_domains=("gob.pe",),
        title_hint="Gob.pe - Normas Legales Congreso",
    ),
    DynamicSeed(
        source_name="tribunal_fiscal_gob",
        url="https://www.gob.pe/72915-ministerio-de-economia-y-finanzas-portal-del-tribunal-fiscal",
        allowed_domains=("gob.pe", "mef.gob.pe"),
        title_hint="Gob.pe - Portal Tribunal Fiscal",
    ),
    DynamicSeed(
        source_name="tribunal_fiscal_mef",
        url="https://www.mef.gob.pe/es/?option=com_content&view=category&id=665&Itemid=100145&lang=es",
        allowed_domains=("mef.gob.pe",),
        title_hint="MEF - Jurisprudencia Tribunal Fiscal",
    ),
    DynamicSeed(
        source_name="sbs",
        url="https://www.sbs.gob.pe/app/pp/SISTIP_PORTAL/Paginas/Publicacion/TipoCambioPromedio.aspx",
        allowed_domains=("sbs.gob.pe",),
        title_hint="SBS - Tipo de Cambio y Normativa",
        wait_selector="table",
    ),
)

CRAWL_EXTRA_KEYWORDS = (
    "cronograma",
    "vencimiento",
    "atraso",
    "registro",
    "obligacion",
    "norma",
    "legislacion",
    "tribut",
    "igv",
    "renta",
    "sire",
    "621",
    "617",
    "informe",
    "oficio",
    "rtf",
    "tribunal",
    "convenio",
    "cdi",
    "tipo-de-cambio",
    "tipocambio",
    "resolucion",
    "decreto",
    "ley",
)


def _extract_tables_as_text(soup: BeautifulSoup) -> str:
    blocks: list[str] = []
    for table in soup.find_all("table"):
        raw_rows: list[list[str]] = []
        for tr in table.find_all("tr"):
            cells = [re.sub(r"\s+", " ", td.get_text(" ", strip=True)) for td in tr.find_all(["th", "td"])]
            cells = [c for c in cells if c]
            if len(cells) >= 2:
                raw_rows.append(cells)
        if len(raw_rows) < 2:
            continue
        header_row = raw_rows[0]
        if len(raw_rows) >= 3 and len(raw_rows[1]) > len(header_row):
            header_row = [header_row[0]] + raw_rows[1]
            data_rows = raw_rows[2:]
        else:
            data_rows = raw_rows[1:]
        formatted_lines: list[str] = []
        for row in data_rows:
            if len(row) == len(header_row):
                pairs = [f"{header_row[i]}: {row[i]}" for i in range(len(row))]
                formatted_lines.append(" | ".join(pairs))
            else:
                formatted_lines.append(" | ".join(row))
        if formatted_lines:
            blocks.append("\n".join(formatted_lines))
    return "\n\n".join(blocks).strip()


def _extract_relevant_links(
    soup: BeautifulSoup,
    base_url: str,
    allowed_domains: tuple[str, ...],
) -> list[str]:
    links: list[str] = []
    seen: set[str] = set()
    for anchor in soup.find_all("a", href=True):
        href = anchor["href"].strip()
        if not href or href.startswith(("#", "javascript:", "mailto:", "tel:")):
            continue
        full_url = urljoin(base_url, href).split("#")[0]
        parsed = urlparse(full_url)
        if parsed.scheme not in ("http", "https"):
            continue
        lower_url = full_url.lower()
        if any(bad in lower_url for bad in IGNORED_URL_PATTERNS):
            continue
        if lower_url.endswith((".jpg", ".jpeg", ".png", ".gif", ".svg", ".css", ".js", ".zip", ".mp4")):
            continue
        host = parsed.netloc.lower()
        if not any(dom in host for dom in allowed_domains):
            continue
        label = anchor.get_text(" ", strip=True)
        combined = f"{label} {full_url}".lower()
        if is_tax_relevant(label, full_url) or any(k in combined for k in CRAWL_EXTRA_KEYWORDS):
            if full_url not in seen:
                seen.add(full_url)
                links.append(full_url)
    return links


def _format_api_payload(url: str, content_type: str, text: str) -> str:
    body = text.strip()
    if not body or len(body) < 20:
        return ""
    if "vencimientos" in url.lower() and "|" in body:
        return format_sunat_vencimientos_txt(body)
    if "json" in content_type.lower():
        try:
            parsed = json.loads(body)
            compact = json.dumps(parsed, ensure_ascii=False)
            return f"API JSON ({url}): {compact[:3000]}"
        except Exception:
            return ""
    if "text/plain" in content_type.lower():
        return f"API TXT ({url}):\n{body[:2500]}"
    return ""


def _launch_browser(playwright_obj):
    try:
        return playwright_obj.chromium.launch(headless=True, channel="chrome")
    except Exception:
        return playwright_obj.chromium.launch(headless=True)


class PlaywrightDynamicCrawler:
    def __init__(self, timeout_ms: int = 24000) -> None:
        self.timeout_ms = timeout_ms
        self._html_extractor = HtmlTextExtractor()

    def _crawl_single_page(
        self,
        context,
        source_name: OfficialScraperSource,
        url: str,
        allowed_domains: tuple[str, ...],
        output_dir: Path,
        title_hint: str = "",
        wait_selector: Optional[str] = None,
    ) -> tuple[Optional[ScrapedArtifact], list[str]]:
        captured_apis: list[str] = []
        page = context.new_page()

        def _on_response(response) -> None:
            try:
                if response.status < 200 or response.status >= 300:
                    return
                ctype = (response.headers.get("content-type") or "").lower()
                r_url = response.url
                if not any(dom in urlparse(r_url).netloc.lower() for dom in allowed_domains):
                    return
                if "application/json" in ctype or "text/plain" in ctype:
                    formatted = _format_api_payload(r_url, ctype, response.text())
                    if formatted and len(captured_apis) < 5:
                        captured_apis.append(formatted)
            except Exception:
                return

        page.on("response", _on_response)
        html = ""
        page_title = ""
        try:
            page.goto(url, wait_until="domcontentloaded", timeout=self.timeout_ms)
            try:
                page.wait_for_load_state("networkidle", timeout=7000)
            except Exception:
                pass
            if wait_selector:
                try:
                    page.wait_for_selector(wait_selector, timeout=5000)
                except Exception:
                    pass
            page.wait_for_timeout(1200)
            page_title = (page.title() or "").strip()
            html = page.content()
        finally:
            page.close()

        if not html:
            return None, []

        soup = BeautifulSoup(html, "lxml")
        discovered_links = _extract_relevant_links(soup, url, allowed_domains)
        tables_text = _extract_tables_as_text(soup)
        body_text = self._html_extractor.extract(html)
        api_text = "\n\n".join(captured_apis).strip()
        parts = [p for p in (title_hint, page_title, api_text, tables_text, body_text) if p]
        raw_text = "\n\n".join(parts).strip()

        if not is_substantive_legal_document(raw_text) and len(tables_text) < 120 and len(api_text) < 120:
            return None, discovered_links

        output_dir.mkdir(parents=True, exist_ok=True)
        digest = hashlib.sha256(raw_text.encode("utf-8")).hexdigest()[:10]
        safe_name = re.sub(r"[^a-zA-Z0-9_-]+", "_", page_title or title_hint or source_name)[:50].strip("_")
        local_path = output_dir / f"{safe_name}_{digest}.txt"
        local_path.write_text(
            f"FUENTE: {source_name}\nURL: {url}\nTITULO: {page_title or title_hint}\n\n{raw_text}\n",
            encoding="utf-8",
        )

        detected = classify_normative_metadata(
            text=f"{title_hint}\n{page_title}\n{raw_text}",
            filename=local_path.name,
            url=url,
            fallback_source=source_name,
        )
        artifact = ScrapedArtifact(
            source_name=source_name,
            url=url,
            content_type="html",
            norm_number=detected.norm_number,
            title=page_title or title_hint or detected.title,
            effective_from=detected.effective_from,
            hierarchy_level=detected.hierarchy_level,
            local_path=local_path,
            raw_content=raw_text,
        )
        return artifact, discovered_links

    def crawl_all_dynamic_portals(
        self,
        output_root: Path = Path("data/raw/playwright"),
        sources: Optional[list[str]] = None,
        max_depth: int = 2,
        max_pages_per_source: int = 12,
    ) -> list[ScrapedArtifact]:
        from playwright.sync_api import sync_playwright

        artifacts: list[ScrapedArtifact] = []
        allowed = set(sources) if sources else None
        per_source_count: dict[str, int] = {}
        visited: set[str] = set()

        with sync_playwright() as p:
            browser = _launch_browser(p)
            try:
                context = browser.new_context(
                    locale="es-PE",
                    user_agent=(
                        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
                        "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/126.0.0.0 Safari/537.36"
                    ),
                )
                queue: deque[tuple[DynamicSeed, str, int]] = deque()
                for seed in DYNAMIC_PORTAL_SEEDS:
                    if allowed and seed.source_name not in allowed:
                        continue
                    queue.append((seed, seed.url, 0))

                while queue:
                    seed, current_url, depth = queue.popleft()
                    if current_url in visited:
                        continue
                    count = per_source_count.get(seed.source_name, 0)
                    if count >= max_pages_per_source:
                        continue
                    visited.add(current_url)

                    try:
                        art, child_links = self._crawl_single_page(
                            context=context,
                            source_name=seed.source_name,
                            url=current_url,
                            allowed_domains=seed.allowed_domains,
                            output_dir=output_root / seed.source_name,
                            title_hint=seed.title_hint if depth == 0 else "",
                            wait_selector=seed.wait_selector if depth == 0 else None,
                        )
                    except Exception:
                        continue

                    if art is not None:
                        artifacts.append(art)
                        per_source_count[seed.source_name] = count + 1

                    if depth + 1 < max_depth:
                        for link in child_links:
                            if link not in visited and per_source_count.get(seed.source_name, 0) < max_pages_per_source:
                                queue.append((seed, link, depth + 1))
            finally:
                browser.close()

        return artifacts
