from datetime import date
from pathlib import Path
from typing import Optional
from data_pipeline.scrapers.base import BaseNormativeScraper, ScrapedArtifact
from data_pipeline.scrapers.http_utils import discover_links_from_seeds, fetch_url_as_artifact


class SunatScraper(BaseNormativeScraper):
    base_url = "https://www.sunat.gob.pe/"
    direct_urls = [
        "https://www.sunat.gob.pe/a/txt/vencimientos.txt",
        "https://www.sunat.gob.pe/legislacion/igv/ley/capitul6.htm",
        "https://www.sunat.gob.pe/legislacion/igv/ley/capitul1.htm",
        "https://www.sunat.gob.pe/legislacion/oficios/2024/informe-oficios/i000037-2024-7T0000.pdf",
        "https://www.sunat.gob.pe/legislacion/oficios/2018/informe-oficios/i052-2018-7T0000.pdf",
    ]
    seed_urls = [
        "https://www.sunat.gob.pe/legislacion/igv/ley/index.html",
        "https://www.sunat.gob.pe/legislacion/renta/ley/index.html",
        "https://www.sunat.gob.pe/legislacion/oficios/index.html",
        "https://www.sunat.gob.pe/legislacion/superin/index.html",
    ]

    def discover(self, since: Optional[date] = None, max_items: int = 6) -> list[str]:
        return discover_links_from_seeds(
            seed_urls=self.seed_urls,
            allowed_domains=("sunat.gob.pe",),
            max_links=max_items,
            direct_urls=self.direct_urls,
        )

    def fetch(self, url: str, output_dir: Path) -> ScrapedArtifact:
        return fetch_url_as_artifact(
            source_name="sunat",
            url=url,
            output_dir=output_dir / "sunat",
        )
