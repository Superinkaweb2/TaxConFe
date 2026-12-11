from datetime import date
from pathlib import Path
from typing import Optional
from data_pipeline.scrapers.base import BaseNormativeScraper, ScrapedArtifact
from data_pipeline.scrapers.http_utils import discover_links_from_seeds, fetch_url_as_artifact


class TribunalFiscalGobScraper(BaseNormativeScraper):
    base_url = "https://www.gob.pe/72915-ministerio-de-economia-y-finanzas-portal-del-tribunal-fiscal"
    seed_urls = [
        "https://www.gob.pe/72915-ministerio-de-economia-y-finanzas-portal-del-tribunal-fiscal",
    ]

    def discover(self, since: Optional[date] = None, max_items: int = 6) -> list[str]:
        return discover_links_from_seeds(
            seed_urls=self.seed_urls,
            allowed_domains=("gob.pe", "mef.gob.pe"),
            max_links=max_items,
            include_seeds=True,
        )

    def fetch(self, url: str, output_dir: Path) -> ScrapedArtifact:
        return fetch_url_as_artifact(
            source_name="tribunal_fiscal_gob",
            url=url,
            output_dir=output_dir / "tribunal_fiscal_gob",
        )
