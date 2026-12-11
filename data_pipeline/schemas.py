from datetime import date, datetime
from enum import IntEnum
from typing import Literal, Optional
from pydantic import BaseModel, Field


SourceNameLiteral = Literal[
    "sunat",
    "el_peruano",
    "congreso",
    "gob_pe_congreso",
    "tribunal_fiscal_gob",
    "tribunal_fiscal_mef",
    "sbs",
    "bateria_ff",
    "accountant_upload",
]


class SourceHierarchyLevel(IntEnum):
    NORMA_VIGENTE = 1
    INFORME_OFICIO_SUNAT = 2
    RTF_OBSERVANCIA_OBLIGATORIA = 3
    OTRAS_RTF_CASACIONES = 4
    SENAL_ESPECIALISTA_NO_CITABLE = 5


class NormativeDocument(BaseModel):
    document_id: Optional[str] = None
    source_name: SourceNameLiteral
    source_url: Optional[str] = None
    norm_number: str
    title: str
    published_date: Optional[date] = None
    effective_from: Optional[date] = None
    effective_to: Optional[date] = None
    hierarchy_level: SourceHierarchyLevel
    is_citable: bool = True
    content_hash: str
    raw_text: str
    ingested_at: datetime = Field(default_factory=datetime.utcnow)


class NormativeChunk(BaseModel):
    chunk_id: Optional[str] = None
    document_id: str
    chunk_index: int
    article_ref: Optional[str] = None
    content: str
    source_name: str
    source_url: Optional[str] = None
    norm_number: str
    effective_from: Optional[date] = None
    effective_to: Optional[date] = None
    hierarchy_level: SourceHierarchyLevel
    is_citable: bool = True
    embedding: Optional[list[float]] = None


class NormativeConflict(BaseModel):
    topic: str
    primary_chunk_id: str
    primary_level: SourceHierarchyLevel
    conflicting_chunk_id: str
    conflicting_level: SourceHierarchyLevel
    sunat_position_summary: str
    alternative_position_summary: str


class TrainingSample(BaseModel):
    instruction: str
    context: str
    response: str
    legal_citations: list[str] = Field(default_factory=list)
    hierarchy_levels: list[SourceHierarchyLevel] = Field(default_factory=list)
    source_origin: Literal["official_normative", "hitl_curated"] = "official_normative"
