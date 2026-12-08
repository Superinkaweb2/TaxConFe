from datetime import date
from pathlib import Path
from typing import Optional
from data_pipeline.scrapers.base import BaseNormativeScraper, ScrapedArtifact
from data_pipeline.scrapers.http_utils import discover_links_from_seeds, fetch_url_as_artifact


class GobPeCongresoScraper(BaseNormativeScraper):
    base_url = "https://www.gob.pe/congreso-de-la-republica"
    seed_urls = [
        "https://www.gob.pe/institucion/congreso-de-la-republica/normas-legales",
        "https://www.gob.pe/congreso-de-la-republica",
    ]

    def discover(self, since: Optional[date] = None, max_items: int = 6) -> list[str]:
        return discover_links_from_seeds(
            seed_urls=self.seed_urls,
            allowed_domains=("gob.pe",),
            max_links=max_items,
        )

    def fetch(self, url: str, output_dir: Path) -> ScrapedArtifact:
        return fetch_url_as_artifact(
            source_name="gob_pe_congreso",
            url=url,
            output_dir=output_dir / "gob_pe_congreso",
        )
