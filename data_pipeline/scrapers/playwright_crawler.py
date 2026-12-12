from dataclasses import dataclass
import hashlib
from pathlib import Path
import re
from typing import Optional
from bs4 import BeautifulSoup
from data_pipeline.extractors.html_extractor import HtmlTextExtractor
from data_pipeline.processing.metadata_classifier import classify_normative_metadata
from data_pipeline.scrapers.base import OfficialScraperSource, ScrapedArtifact
from data_pipeline.scrapers.http_utils import is_substantive_legal_document


@dataclass
class DynamicTarget:
    source_name: OfficialScraperSource
    url: str
    title_hint: str
    wait_selector: Optional[str] = None


DYNAMIC_PORTAL_TARGETS: tuple[DynamicTarget, ...] = (
    DynamicTarget(
        source_name="sunat",
        url="https://www.sunat.gob.pe/",
        title_hint="Portal SUNAT - Cronograma de Vencimientos Mensuales y Registros Electrónicos",
        wait_selector="table",
    ),
    DynamicTarget(
        source_name="sunat",
        url="https://emprender.sunat.gob.pe/principales-impuestos/imp-general-las-ventas-igv/reduccion-igv-para-restaurantes-hoteles",
        title_hint="SUNAT Emprender - Reducción IGV Restaurantes y Hoteles (Ley 31556)",
    ),
    DynamicTarget(
        source_name="sunat",
        url="https://emprender.sunat.gob.pe/principales-impuestos/renta/suspension-modificacion-pagos-cuenta",
        title_hint="SUNAT Emprender - Suspensión y Modificación de Pagos a Cuenta de Renta",
    ),
    DynamicTarget(
        source_name="sunat",
        url="https://emprender.sunat.gob.pe/ruc/otros/sujeto-sin-capacidad-operativa-ssco",
        title_hint="SUNAT Emprender - Sujeto Sin Capacidad Operativa (SSCO)",
    ),
    DynamicTarget(
        source_name="el_peruano",
        url="https://elperuano.pe/normaslegales",
        title_hint="Diario Oficial El Peruano - Normas Legales Vigentes",
    ),
    DynamicTarget(
        source_name="gob_pe_congreso",
        url="https://www.gob.pe/institucion/congreso-de-la-republica/normas-legales",
        title_hint="Gob.pe - Normas Legales del Congreso de la República",
    ),
    DynamicTarget(
        source_name="tribunal_fiscal_gob",
        url="https://www.gob.pe/72915-ministerio-de-economia-y-finanzas-portal-del-tribunal-fiscal",
        title_hint="Gob.pe - Portal del Tribunal Fiscal del MEF",
    ),
    DynamicTarget(
        source_name="tribunal_fiscal_mef",
        url="https://www.mef.gob.pe/es/?option=com_content&view=category&id=665&Itemid=100145&lang=es",
        title_hint="MEF - Jurisprudencia y Resoluciones del Tribunal Fiscal",
    ),
    DynamicTarget(
        source_name="sbs",
        url="https://www.sbs.gob.pe/app/pp/SISTIP_PORTAL/Paginas/Publicacion/TipoCambioPromedio.aspx",
        title_hint="SBS - Tipo de Cambio Promedio Ponderado Diario Oficial",
        wait_selector="table",
    ),
)


def _extract_tables_as_text(soup: BeautifulSoup) -> str:
    blocks: list[str] = []
    for table in soup.find_all("table"):
        rows_text: list[str] = []
        for tr in table.find_all("tr"):
            cells = [re.sub(r"\s+", " ", td.get_text(" ", strip=True)) for td in tr.find_all(["th", "td"])]
            cells = [c for c in cells if c]
            if len(cells) >= 2:
                rows_text.append(" | ".join(cells))
        if len(rows_text) >= 2:
            blocks.append("\n".join(rows_text))
    return "\n\n".join(blocks).strip()


def _launch_browser(playwright_obj):
    try:
        return playwright_obj.chromium.launch(headless=True, channel="chrome")
    except Exception:
        return playwright_obj.chromium.launch(headless=True)


class PlaywrightDynamicCrawler:
    def __init__(self, timeout_ms: int = 25000) -> None:
        self.timeout_ms = timeout_ms
        self._html_extractor = HtmlTextExtractor()

    def fetch_rendered_artifact(
        self,
        source_name: OfficialScraperSource,
        url: str,
        output_dir: Path,
        title_hint: str = "",
        wait_selector: Optional[str] = None,
    ) -> Optional[ScrapedArtifact]:
        from playwright.sync_api import sync_playwright

        html = ""
        page_title = ""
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
                page = context.new_page()
                page.goto(url, wait_until="domcontentloaded", timeout=self.timeout_ms)
                try:
                    page.wait_for_load_state("networkidle", timeout=8000)
                except Exception:
                    pass
                if wait_selector:
                    try:
                        page.wait_for_selector(wait_selector, timeout=6000)
                    except Exception:
                        pass
                page.wait_for_timeout(1500)
                page_title = (page.title() or "").strip()
                html = page.content()
            finally:
                browser.close()

        if not html:
            return None

        soup = BeautifulSoup(html, "lxml")
        tables_text = _extract_tables_as_text(soup)
        body_text = self._html_extractor.extract(html)
        parts = [p for p in (title_hint, page_title, tables_text, body_text) if p]
        raw_text = "\n\n".join(parts).strip()

        if not is_substantive_legal_document(raw_text) and len(tables_text) < 120:
            return None

        output_dir.mkdir(parents=True, exist_ok=True)
        digest = hashlib.sha256(raw_text.encode("utf-8")).hexdigest()[:10]
        safe_name = re.sub(r"[^a-zA-Z0-9_-]+", "_", title_hint or source_name)[:50].strip("_")
        local_path = output_dir / f"{safe_name}_{digest}.txt"
        local_path.write_text(
            f"FUENTE: {source_name}\nURL: {url}\nTITULO: {title_hint or page_title}\n\n{raw_text}\n",
            encoding="utf-8",
        )

        detected = classify_normative_metadata(
            text=f"{title_hint}\n{page_title}\n{raw_text}",
            filename=local_path.name,
            url=url,
            fallback_source=source_name,
        )
        return ScrapedArtifact(
            source_name=source_name,
            url=url,
            content_type="html",
            norm_number=detected.norm_number,
            title=title_hint or page_title or detected.title,
            effective_from=detected.effective_from,
            hierarchy_level=detected.hierarchy_level,
            local_path=local_path,
            raw_content=raw_text,
        )

    def crawl_all_dynamic_portals(
        self,
        output_root: Path = Path("data/raw/playwright"),
        sources: Optional[list[str]] = None,
    ) -> list[ScrapedArtifact]:
        artifacts: list[ScrapedArtifact] = []
        allowed = set(sources) if sources else None
        for target in DYNAMIC_PORTAL_TARGETS:
            if allowed and target.source_name not in allowed:
                continue
            try:
                art = self.fetch_rendered_artifact(
                    source_name=target.source_name,
                    url=target.url,
                    output_dir=output_root / target.source_name,
                    title_hint=target.title_hint,
                    wait_selector=target.wait_selector,
                )
                if art is not None:
                    artifacts.append(art)
            except Exception:
                continue
        return artifacts
