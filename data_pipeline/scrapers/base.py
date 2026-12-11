from abc import ABC, abstractmethod
from datetime import date
from pathlib import Path
from typing import Literal, Optional
from pydantic import BaseModel
from data_pipeline.schemas import SourceHierarchyLevel


OfficialScraperSource = Literal[
    "sunat",
    "el_peruano",
    "congreso",
    "gob_pe_congreso",
    "tribunal_fiscal_gob",
    "tribunal_fiscal_mef",
    "sbs",
]


class ScrapedArtifact(BaseModel):
    source_name: OfficialScraperSource
    url: str
    content_type: Literal["html", "pdf"]
    norm_number: str
    title: str
    published_date: Optional[date] = None
    effective_from: Optional[date] = None
    hierarchy_level: SourceHierarchyLevel
    local_path: Optional[Path] = None
    raw_content: Optional[str] = None


class BaseNormativeScraper(ABC):
    base_url: str

    @abstractmethod
    def discover(self, since: Optional[date] = None) -> list[str]:
        raise NotImplementedError

    @abstractmethod
    def fetch(self, url: str, output_dir: Path) -> ScrapedArtifact:
        raise NotImplementedError
