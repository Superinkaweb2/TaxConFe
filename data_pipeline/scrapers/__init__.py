from data_pipeline.scrapers.base import BaseNormativeScraper, ScrapedArtifact
from data_pipeline.scrapers.congreso import CongresoScraper
from data_pipeline.scrapers.el_peruano import ElPeruanoScraper
from data_pipeline.scrapers.gob_pe_congreso import GobPeCongresoScraper
from data_pipeline.scrapers.sunat import SunatScraper

__all__ = [
    "ScrapedArtifact",
    "BaseNormativeScraper",
    "SunatScraper",
    "ElPeruanoScraper",
    "CongresoScraper",
    "GobPeCongresoScraper",
]
