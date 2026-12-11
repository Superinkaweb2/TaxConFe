from datetime import date
from pathlib import Path
from typing import Optional
from data_pipeline.scrapers.base import BaseNormativeScraper, ScrapedArtifact
from data_pipeline.scrapers.http_utils import discover_links_from_seeds, fetch_url_as_artifact


class SbsScraper(BaseNormativeScraper):
    base_url = "https://www.sbs.gob.pe/"
    direct_urls = [
        "https://www.sunat.gob.pe/a/txt/tipoCambio.txt",
    ]
    seed_urls = [
        "https://www.sbs.gob.pe/",
        "https://www.sbs.gob.pe/app/pp/SISTIP_PORTAL/Paginas/Publicacion/TipoCambioPromedio.aspx",
    ]

    def discover(self, since: Optional[date] = None, max_items: int = 6) -> list[str]:
        return discover_links_from_seeds(
            seed_urls=self.seed_urls,
            allowed_domains=("sbs.gob.pe", "sunat.gob.pe"),
            max_links=max_items,
            direct_urls=self.direct_urls,
        )

    def fetch(self, url: str, output_dir: Path) -> ScrapedArtifact:
        return fetch_url_as_artifact(
            source_name="sbs",
            url=url,
            output_dir=output_dir / "sbs",
        )
