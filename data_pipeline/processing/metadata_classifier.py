from datetime import date
from pathlib import Path
import re
from typing import Literal, Optional
from pydantic import BaseModel
from data_pipeline.schemas import SourceHierarchyLevel, SourceNameLiteral


SourceLiteral = SourceNameLiteral

SPANISH_MONTHS = {
    "enero": 1,
    "febrero": 2,
    "marzo": 3,
    "abril": 4,
    "mayo": 5,
    "junio": 6,
    "julio": 7,
    "agosto": 8,
    "septiembre": 9,
    "setiembre": 9,
    "octubre": 10,
    "noviembre": 11,
    "diciembre": 12,
}

NORM_PATTERNS = [
    re.compile(r"(INFORME\s+N[°º\.\s]*[\d\-A-Za-z/]+)", re.IGNORECASE),
    re.compile(r"(OFICIO\s+N[°º\.\s]*[\d\-A-Za-z/]+)", re.IGNORECASE),
    re.compile(r"(CARTA\s+N[°º\.\s]*[\d\-A-Za-z/]+)", re.IGNORECASE),
    re.compile(r"(RTF\s+N[°º\.\s]*[\d\-A-Za-z]+)", re.IGNORECASE),
    re.compile(r"(RESOLUCI[OÓ]N\s+DEL\s+TRIBUNAL\s+FISCAL\s+N[°º\.\s]*[\d\-A-Za-z]+)", re.IGNORECASE),
    re.compile(r"(CASACI[OÓ]N\s+N[°º\.\s]*[\d\-A-Za-z]+)", re.IGNORECASE),
    re.compile(r"(RESOLUCI[OÓ]N\s+DE\s+SUPERINTENDENCIA\s+N[°º\.\s]*[\d\-A-Za-z/]+)", re.IGNORECASE),
    re.compile(r"(DECRETO\s+SUPREMO\s+N[°º\.\s]*[\d\-A-Za-z]+)", re.IGNORECASE),
    re.compile(r"(D\.S\.\s*N?[°º\.\s]*[\d\-A-Za-z]+)", re.IGNORECASE),
    re.compile(r"(DECRETO\s+LEGISLATIVO\s+N[°º\.\s]*[\d\-A-Za-z]+)", re.IGNORECASE),
    re.compile(r"(D\.L\.\s*N?[°º\.\s]*[\d\-A-Za-z]+)", re.IGNORECASE),
    re.compile(r"(LEY\s+N[°º\.\s]*\d{4,6})", re.IGNORECASE),
]

DATE_TEXT_PATTERN = re.compile(
    r"(\d{1,2})\s+de\s+(enero|febrero|marzo|abril|mayo|junio|julio|agosto|septiembre|setiembre|octubre|noviembre|diciembre)\s+de\s+(\d{4})",
    re.IGNORECASE,
)
DATE_SLASH_PATTERN = re.compile(r"\b(\d{2})[/-](\d{2})[/-](\d{4})\b")
DATE_ISO_PATTERN = re.compile(r"\b(\d{4})-(\d{2})-(\d{2})\b")


class DetectedNormativeMetadata(BaseModel):
    source_name: SourceLiteral
    norm_number: str
    title: str
    hierarchy_level: SourceHierarchyLevel
    effective_from: Optional[date] = None
    is_citable: bool = True


def _detect_source(text_head: str, url: Optional[str], fallback: SourceLiteral) -> SourceLiteral:
    url_lower = (url or "").lower()
    if "sunat.gob.pe" in url_lower:
        return "sunat"
    if "elperuano.pe" in url_lower:
        return "el_peruano"
    if "mef.gob.pe" in url_lower:
        return "tribunal_fiscal_mef"
    if "tribunal-fiscal" in url_lower:
        return "tribunal_fiscal_gob"
    if "sbs.gob.pe" in url_lower:
        return "sbs"
    if "gob.pe/congreso" in url_lower or "gob.pe/institucion/congreso" in url_lower:
        return "gob_pe_congreso"
    if "congreso.gob.pe" in url_lower:
        return "congreso"

    head_lower = text_head.lower()
    if "superintendencia nacional de aduanas" in head_lower or "sunat" in head_lower:
        return "sunat"
    if "diario oficial el peruano" in head_lower or "normas legales" in head_lower:
        return "el_peruano"
    if "congreso de la rep" in head_lower:
        return "congreso"
    return fallback


def _detect_norm_number(text_head: str, filename: str) -> str:
    for pattern in NORM_PATTERNS:
        match = pattern.search(text_head)
        if match:
            return re.sub(r"\s+", " ", match.group(1)).strip()[:120]
    stem = Path(filename).stem if filename else "DOC-NORMATIVO"
    cleaned = re.sub(r"[_\-]+", " ", stem).strip()
    return (cleaned or "DOC-NORMATIVO")[:120]


def _detect_hierarchy(text_head: str, source_name: SourceLiteral) -> SourceHierarchyLevel:
    lower = text_head.lower()
    if ("rtf" in lower or "tribunal fiscal" in lower) and (
        "observancia obligatoria" in lower
        or "precedente vinculante" in lower
        or "precedente de observancia" in lower
        or "joo" in lower
    ):
        return SourceHierarchyLevel.RTF_OBSERVANCIA_OBLIGATORIA

    if "rtf" in lower or "tribunal fiscal" in lower or "casación" in lower or "casacion" in lower:
        return SourceHierarchyLevel.OTRAS_RTF_CASACIONES

    if ("informe n" in lower or "oficio n" in lower or "carta n" in lower) and "sunat" in lower:
        return SourceHierarchyLevel.INFORME_OFICIO_SUNAT

    normative_markers = (
        "ley n",
        "decreto supremo",
        "d.s.",
        "decreto legislativo",
        "d.l.",
        "resolución de superintendencia",
        "resolucion de superintendencia",
        "texto único ordenado",
        "texto unico ordenado",
        "tuo",
        "código tributario",
        "codigo tributario",
        "reglamento de la ley",
        "diario oficial el peruano",
    )
    if any(marker in lower for marker in normative_markers):
        return SourceHierarchyLevel.NORMA_VIGENTE

    if source_name in ("tribunal_fiscal_gob", "tribunal_fiscal_mef"):
        return SourceHierarchyLevel.OTRAS_RTF_CASACIONES

    if source_name in ("sunat", "el_peruano", "congreso", "gob_pe_congreso", "sbs"):
        return SourceHierarchyLevel.NORMA_VIGENTE

    return SourceHierarchyLevel.SENAL_ESPECIALISTA_NO_CITABLE


def _detect_date(text_head: str) -> Optional[date]:
    match = DATE_TEXT_PATTERN.search(text_head)
    if match:
        day = int(match.group(1))
        month = SPANISH_MONTHS.get(match.group(2).lower(), 1)
        year = int(match.group(3))
        try:
            return date(year, month, day)
        except ValueError:
            pass

    iso_match = DATE_ISO_PATTERN.search(text_head)
    if iso_match:
        try:
            return date(int(iso_match.group(1)), int(iso_match.group(2)), int(iso_match.group(3)))
        except ValueError:
            pass

    slash_match = DATE_SLASH_PATTERN.search(text_head)
    if slash_match:
        try:
            return date(int(slash_match.group(3)), int(slash_match.group(2)), int(slash_match.group(1)))
        except ValueError:
            pass

    return None


def _detect_title(text: str, filename: str, norm_number: str) -> str:
    lines = [re.sub(r"\s+", " ", ln).strip() for ln in text.splitlines()]
    for line in lines[:20]:
        if 14 <= len(line) <= 180 and not line.lower().startswith("http"):
            return line
    stem = Path(filename).stem if filename else norm_number
    cleaned = re.sub(r"[_\-]+", " ", stem).strip()
    return (cleaned or norm_number)[:180]


def classify_normative_metadata(
    text: str,
    filename: str = "",
    url: Optional[str] = None,
    fallback_source: SourceLiteral = "accountant_upload",
) -> DetectedNormativeMetadata:
    head = f"{filename}\n{text[:3000]}"
    source_name = _detect_source(head, url, fallback_source)
    norm_number = _detect_norm_number(head, filename)
    hierarchy_level = _detect_hierarchy(head, source_name)
    effective_from = _detect_date(head)
    title = _detect_title(text, filename, norm_number)
    is_citable = hierarchy_level != SourceHierarchyLevel.SENAL_ESPECIALISTA_NO_CITABLE

    return DetectedNormativeMetadata(
        source_name=source_name,
        norm_number=norm_number,
        title=title,
        hierarchy_level=hierarchy_level,
        effective_from=effective_from,
        is_citable=is_citable,
    )
