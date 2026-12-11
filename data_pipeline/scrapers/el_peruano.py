from datetime import date
from pathlib import Path
from typing import Optional
from data_pipeline.scrapers.base import BaseNormativeScraper, ScrapedArtifact
from data_pipeline.scrapers.http_utils import discover_links_from_seeds, fetch_url_as_artifact


class ElPeruanoScraper(BaseNormativeScraper):
    base_url = "https://elperuano.pe/"
    direct_urls = [
        "https://busquedas.elperuano.pe/dispositivo/NL/2076329-1",
    ]
    seed_urls = [
        "https://busquedas.elperuano.pe/",
        "https://elperuano.pe/normaslegales",
    ]

    def discover(self, since: Optional[date] = None, max_items: int = 6) -> list[str]:
        return discover_links_from_seeds(
            seed_urls=self.seed_urls,
            allowed_domains=("elperuano.pe",),
            max_links=max_items,
            direct_urls=self.direct_urls,
        )

    def fetch(self, url: str, output_dir: Path) -> ScrapedArtifact:
        return fetch_url_as_artifact(
            source_name="el_peruano",
            url=url,
            output_dir=output_dir / "el_peruano",
        )
