from datetime import date
from pathlib import Path
from typing import Optional
from data_pipeline.scrapers.base import BaseNormativeScraper, ScrapedArtifact
from data_pipeline.scrapers.http_utils import discover_links_from_seeds, fetch_url_as_artifact


class TribunalFiscalMefScraper(BaseNormativeScraper):
    base_url = "https://www.mef.gob.pe/es/?option=com_content&view=category&id=665&Itemid=100145&lang=es"
    direct_urls = [
        "https://www.mef.gob.pe/contenidos/tributos/cv_dbl_imp/CNMF_CDI_Mexico_2022.pdf",
        "https://www.mef.gob.pe/contenidos/tributos/cv_dbl_imp/CNMF_CDI_Suiza_2022.pdf",
        "https://www.mef.gob.pe/contenidos/tributos/cv_dbl_imp/CNMF_CDI_Portugal_2022.pdf",
    ]
    seed_urls = [
        "https://www.mef.gob.pe/es/?option=com_content&view=category&id=665&Itemid=100145&lang=es",
    ]

    def discover(self, since: Optional[date] = None, max_items: int = 6) -> list[str]:
        return discover_links_from_seeds(
            seed_urls=self.seed_urls,
            allowed_domains=("mef.gob.pe",),
            max_links=max_items,
            direct_urls=self.direct_urls,
        )

    def fetch(self, url: str, output_dir: Path) -> ScrapedArtifact:
        return fetch_url_as_artifact(
            source_name="tribunal_fiscal_mef",
            url=url,
            output_dir=output_dir / "tribunal_fiscal_mef",
        )
