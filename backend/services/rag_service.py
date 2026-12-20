from datetime import date
import hashlib
import os
from pathlib import Path
import re
from typing import Optional, Protocol
import unicodedata
import uuid
import httpx
from pydantic import BaseModel, Field
from ai_model_core.config import GenerationRequest, GenerationResult, QuantizationConfig
from backend.core.config import get_settings
from backend.db.supabase_client import SupabaseRestClient
from backend.services.embedding_service import format_pgvector_literal, get_shared_embedder
from backend.services.reranker_service import get_shared_reranker
from data_pipeline.schemas import NormativeChunk, NormativeConflict, SourceHierarchyLevel
from data_pipeline.scrapers.live_search import search_official_portals_live


SPANISH_STOPWORDS = {
    "el", "la", "los", "las", "de", "del", "en", "y", "o", "a", "un", "una",
    "es", "son", "que", "cual", "como", "para", "por", "con", "se", "su",
    "al", "lo", "le", "sobre", "ante", "sin", "entre", "mas", "pero",
    "mi", "mis", "tu", "sus", "dame", "dime", "quiero", "saber", "cuales",
    "esta", "este", "estos", "estas", "ese", "esa", "exacta", "exacto",
    "empresa", "tengo", "puede", "puedo", "debo", "debe", "hay", "si", "no",
}

MAX_TOP_K = 2
INTERNAL_MODEL_TOP_K = 6
MAX_CHARS_PER_CHUNK = 1350
MAX_NEW_TOKENS_CHAT = 380
MAX_CACHE_ENTRIES = 128


class ConsultationRequest(BaseModel):
    question: str
    reference_date: Optional[date] = None
    top_k: int = 2


class ConsultationResponse(BaseModel):
    consultation_id: str
    answer: str
    adapter_version: str
    retrieved_chunks: list[NormativeChunk] = Field(default_factory=list)
    conflicts: list[NormativeConflict] = Field(default_factory=list)
    insufficient_evidence: bool = False


class TextGeneratorProtocol(Protocol):
    def generate(self, request: GenerationRequest) -> GenerationResult:
        ...


_SHARED_GENERATOR: Optional[TextGeneratorProtocol] = None
_RESPONSE_CACHE: dict[str, GenerationResult] = {}


class ModalRemoteGenerator:
    def __init__(self, app_name: str, adapter_version: str) -> None:
        self.app_name = app_name
        self.adapter_version = adapter_version

    def generate(self, request: GenerationRequest) -> GenerationResult:
        import modal

        worker_cls = modal.Cls.from_name(self.app_name, "TaxInferenceWorker")
        raw_result = worker_cls().generate.remote(request.model_dump(mode="json"))
        return GenerationResult.model_validate(raw_result)


def get_shared_generator() -> TextGeneratorProtocol:
    global _SHARED_GENERATOR
    if _SHARED_GENERATOR is None:
        settings = get_settings()
        if os.getenv("INFERENCE_BACKEND", "local").lower() == "modal":
            _SHARED_GENERATOR = ModalRemoteGenerator(
                app_name=os.getenv("MODAL_APP_NAME", "tax-con-fe"),
                adapter_version=settings.active_adapter_version,
            )
        else:
            import torch
            from ai_model_core.inference.generator import QuantizedGenerator

            _SHARED_GENERATOR = QuantizedGenerator(
                adapter_version=settings.active_adapter_version,
                weights_dir=Path(settings.base_weights_dir),
                adapters_root=Path(settings.adapters_dir),
                quant_config=QuantizationConfig(load_in_4bit=torch.cuda.is_available()),
            )
    return _SHARED_GENERATOR


SCHEDULE_TRIGGER_TERMS = {
    "cronograma", "vencimiento", "vencimientos", "digito", "ruc", "atraso",
    "enero", "febrero", "marzo", "abril", "mayo", "junio",
    "julio", "agosto", "setiembre", "septiembre", "octubre", "noviembre", "diciembre",
}

FX_TRIGGER_TERMS = {"cambio", "dolar", "dolares", "sbs", "ponderado"}

SPECIFIC_TAX_ROOTS = (
    "percepcion",
    "retencion",
    "detraccion",
    "prorrata",
    "itan",
    "imputacion",
    "domiciliad",
    "sire",
    "rce",
    "rvie",
    "cdi",
    "convenio",
    "578",
    "ssco",
    "exportacion",
    "cronograma",
    "vencimiento",
    "atraso",
    "multa",
    "gradualidad",
    "rectificatoria",
    "1662",
    "1041",
    "303",
    "328",
    "173",
    "617",
    "restaurante",
    "hotel",
    "reintegro",
    "bancarizacion",
    "drawback",
    "saldo",
)


def _extract_required_concepts(question: str) -> set[str]:
    norm_q = _normalize_text(question)
    return {root for root in SPECIFIC_TAX_ROOTS if root in norm_q}


def _passes_concept_guard(text: str, required_concepts: set[str]) -> bool:
    if not required_concepts:
        return True
    norm_t = _normalize_text(text)
    matched = sum(1 for root in required_concepts if root in norm_t)
    needed = 1 if len(required_concepts) <= 2 else 2
    return matched >= needed

UUID_PATTERN = re.compile(r"[\[\(]?[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}[\]\)]?", re.I)
SHORT_UUID_PATTERN = re.compile(r"\[[0-9a-f]{6,8}-[0-9a-f]{4}-[0-9a-f-]{2,}\b\]?", re.I)


OFFICIAL_PORTALS_DIRECTORY = {
    "sunat": ("Portal Oficial de SUNAT", "https://www.sunat.gob.pe/", "sunat"),
    "peruano": ("Diario Oficial El Peruano — Normas Legales", "https://elperuano.pe/normaslegales", "el_peruano"),
    "congreso": ("Congreso de la República — Archivo Digital de Legislación", "https://www.congreso.gob.pe/", "congreso"),
    "tribunal": ("Portal del Tribunal Fiscal (MEF / Gob.pe)", "https://www.gob.pe/72915-ministerio-de-economia-y-finanzas-portal-del-tribunal-fiscal", "tribunal_fiscal_gob"),
    "mef": ("Tribunal Fiscal — Ministerio de Economía y Finanzas (MEF)", "https://www.mef.gob.pe/es/?option=com_content&view=category&id=665&Itemid=100145&lang=es", "tribunal_fiscal_mef"),
    "sbs": ("Superintendencia de Banca, Seguros y AFP (SBS)", "https://www.sbs.gob.pe/", "sbs"),
    "gob": ("Congreso de la República en Gob.pe", "https://www.gob.pe/congreso-de-la-republica", "gob_pe_congreso"),
}

MONTH_MAP_ES = {
    "enero": 1, "febrero": 2, "marzo": 3, "abril": 4, "mayo": 5, "junio": 6,
    "julio": 7, "agosto": 8, "setiembre": 9, "septiembre": 9, "octubre": 10,
    "noviembre": 11, "diciembre": 12,
}


def _extract_date_from_question(question: str) -> Optional[date]:
    norm = _normalize_text(question)
    iso = re.search(r"\b(20\d{2})-(\d{1,2})-(\d{1,2})\b", norm)
    if iso:
        try:
            return date(int(iso.group(1)), int(iso.group(2)), int(iso.group(3)))
        except ValueError:
            return None
    dmy = re.search(r"\b(\d{1,2})/(\d{1,2})/(20\d{2})\b", norm)
    if dmy:
        try:
            return date(int(dmy.group(3)), int(dmy.group(2)), int(dmy.group(1)))
        except ValueError:
            return None
    es = re.search(r"\b(\d{1,2})\s+de\s+([a-z]+)(?:\s+de(?:l)?\s+(20\d{2}))?\b", norm)
    if es:
        day_num = int(es.group(1))
        month_num = MONTH_MAP_ES.get(es.group(2))
        year_num = int(es.group(3)) if es.group(3) else date.today().year
        if month_num:
            try:
                return date(year_num, month_num, day_num)
            except ValueError:
                return None
    return None


def _try_direct_portal_link_answer(question: str) -> Optional[tuple[str, NormativeChunk]]:
    norm = _normalize_text(question)
    is_link_intent = any(k in norm for k in ("link", "enlace", "url", "pagina", "portal", "web"))
    if not is_link_intent or len(norm) > 110:
        return None
    if any(k in norm for k in ("igv", "renta", "621", "617", "percepcion", "retencion", "detraccion", "prorrata", "cambio", "cronograma")):
        return None
    for key, (label, url, src) in OFFICIAL_PORTALS_DIRECTORY.items():
        if key in norm:
            answer = f"El enlace oficial de {label} es:\n{url}"
            chunk = NormativeChunk(
                chunk_id=str(uuid.uuid4()),
                document_id=f"portal-{src}",
                chunk_index=0,
                article_ref="Portal oficial",
                content=f"{label}: {url}",
                source_name=src,
                source_url=url,
                norm_number=label,
                hierarchy_level=SourceHierarchyLevel.NORMA_VIGENTE,
                is_citable=True,
            )
            return answer, chunk
    return None


def _try_live_fx_answer(question: str) -> Optional[tuple[str, NormativeChunk]]:
    norm = _normalize_text(question)
    if "tipo de cambio" not in norm and not ("cambio" in norm and ("dolar" in norm or "sbs" in norm or "sunat" in norm)):
        return None
    normative_markers = (
        "se utiliza", "se usa", "se aplica", "para efectos", "reglamento", "norma",
        "articulo", "factura", "facturas", "comprobante", "credito fiscal", "igv",
        "renta", "diferencia de cambio", "registro de compras", "registro de ventas",
        "convertir", "conversion", "criterio", "regla", "que tipo de cambio",
        "valorizar", "activos", "pasivos", "cierre del ejercicio", "al 31 de diciembre",
    )
    if any(marker in norm for marker in normative_markers):
        return None
    other_currencies = (
        ("euro", "Euro (EUR)"),
        ("eur", "Euro (EUR)"),
        ("libra", "Libra Esterlina (GBP)"),
        ("gbp", "Libra Esterlina (GBP)"),
        ("yen", "Yen Japonés (JPY)"),
        ("jpy", "Yen Japonés (JPY)"),
        ("franco", "Franco Suizo (CHF)"),
        ("yuan", "Yuan Chino (CNY)"),
        ("peso", "otra moneda extranjera"),
        ("real", "Real Brasileño (BRL)"),
    )
    for token, curr_label in other_currencies:
        if re.search(rf"\b{token}s?\b", norm):
            sbs_url = "https://www.sbs.gob.pe/app/pp/SISTIP_PORTAL/Paginas/Publicacion/TipoCambioPromedio.aspx"
            answer = (
                f"SUNAT publica diariamente únicamente el Tipo de Cambio Oficial del Dólar estadounidense (USD) "
                f"y no publica la cotización de {curr_label}.\n\n"
                f"Para convertir operaciones en {curr_label} a soles con valor oficial, consulta la publicación diaria "
                f"de la SBS en:\n{sbs_url}"
            )
            chunk = NormativeChunk(
                chunk_id=str(uuid.uuid4()),
                document_id="live-fx-sbs-other-currency",
                chunk_index=0,
                article_ref=f"Consulta oficial SBS ({curr_label})",
                content=answer,
                source_name="sbs",
                source_url=sbs_url,
                norm_number="Tipo de Cambio Oficial SBS — Otras Monedas",
                hierarchy_level=SourceHierarchyLevel.NORMA_VIGENTE,
                is_citable=True,
            )
            return answer, chunk
    explicit_date = _extract_date_from_question(question)
    live_quote_markers = (
        "hoy", "ayer", "actual", "vigente", "cuanto esta", "cuanto es", "cotizacion",
        "valor del dolar", "precio del dolar", "cual es el tipo de cambio",
        "cual fue el tipo de cambio", "publicado para", "del dia",
    )
    if explicit_date is None and not any(marker in norm for marker in live_quote_markers):
        return None
    target_date = explicit_date or date.today()
    iso_str = target_date.isoformat()

    try:
        with httpx.Client(timeout=8.0) as http:
            resp = http.get("https://api.apis.net.pe/v1/tipo-cambio-sunat", params={"fecha": iso_str})
            if resp.status_code == 200:
                data = resp.json()
                compra = data.get("compra")
                venta = data.get("venta")
                fecha_pub = data.get("fecha") or iso_str
                if compra and venta:
                    url = "https://e-consulta.sunat.gob.pe/cl-at-ittipcam/tcS01Alias"
                    answer = (
                        f"Según el Tipo de Cambio Oficial SUNAT/SBS del Dólar (USD) para el {fecha_pub}:\n"
                        f"- Compra: S/ {compra}\n"
                        f"- Venta: S/ {venta}\n\n"
                        f"Consulta oficial: {url}"
                    )
                    chunk = NormativeChunk(
                        chunk_id=str(uuid.uuid4()),
                        document_id="live-fx-sunat",
                        chunk_index=0,
                        article_ref=f"Fecha {fecha_pub}",
                        content=f"Tipo de Cambio Oficial SUNAT/SBS ({fecha_pub}): Compra S/ {compra} | Venta S/ {venta}. Fuente: {url}",
                        source_name="sbs",
                        source_url=url,
                        norm_number="Tipo de Cambio Oficial SUNAT / SBS",
                        hierarchy_level=SourceHierarchyLevel.NORMA_VIGENTE,
                        is_citable=True,
                    )
                    return answer, chunk
    except Exception:
        pass

    try:
        with httpx.Client(timeout=8.0) as http:
            resp = http.get("https://www.sunat.gob.pe/a/txt/tipoCambio.txt")
            if resp.status_code == 200 and "|" in resp.text:
                parts = [p.strip() for p in resp.text.strip().split("|") if p.strip()]
                if len(parts) >= 3:
                    fecha_txt, compra, venta = parts[0], parts[1], parts[2]
                    url = "https://e-consulta.sunat.gob.pe/cl-at-ittipcam/tcS01Alias"
                    answer = (
                        f"Tipo de Cambio Oficial vigente publicado por SUNAT/SBS (fecha {fecha_txt}):\n"
                        f"- Compra: S/ {compra}\n"
                        f"- Venta: S/ {venta}\n\n"
                        f"Consulta oficial: {url}"
                    )
                    chunk = NormativeChunk(
                        chunk_id=str(uuid.uuid4()),
                        document_id="live-fx-sunat-txt",
                        chunk_index=0,
                        article_ref=f"Fecha {fecha_txt}",
                        content=f"Tipo de Cambio Oficial SUNAT/SBS ({fecha_txt}): Compra S/ {compra} | Venta S/ {venta}.",
                        source_name="sbs",
                        source_url=url,
                        norm_number="Tipo de Cambio Oficial SUNAT / SBS",
                        hierarchy_level=SourceHierarchyLevel.NORMA_VIGENTE,
                        is_citable=True,
                    )
                    return answer, chunk
    except Exception:
        pass
    return None


def _clean_model_answer(text: str) -> str:
    cleaned = text.strip()
    cleaned = re.sub(r"(?im)^\s*base legal citada\s*:.*$", "", cleaned)
    cleaned = re.sub(r"(?im)^\s*fuente\s*:.*$", "", cleaned)
    cleaned = re.sub(r"(?is)^de acuerdo con [^:]{3,120},?\s*se establece lo siguiente\s*:\s*", "", cleaned)
    cleaned = re.sub(r"(?is)^de acuerdo con [^:]{3,80}:\s*caso\s*\([^)]+\)\s*:[^?\n]+\?\s*", "", cleaned)
    cleaned = re.sub(r"(?im)^\s*caso\s*\([^)]+\)\s*:[^?\n]+\?\s*", "", cleaned)
    cleaned = re.sub(r"(?im)^\s*criterio oficial\s*:\s*", "", cleaned)
    cleaned = UUID_PATTERN.sub("", cleaned)
    cleaned = SHORT_UUID_PATTERN.sub("", cleaned)
    cleaned = re.sub(r"\s*\[(?:Fuente\s*\d+|F\d+|FV\s*\d+)\]\s*$", "", cleaned, flags=re.I)
    cleaned = re.sub(r"^\[\d+\]\s*N\d+\s*\|\s*", "", cleaned, flags=re.I)
    cleaned = re.sub(r"\(\s*\)", "", cleaned)
    cleaned = re.sub(r"\n{3,}", "\n\n", cleaned)
    return cleaned.strip()


def _normalize_text(text: str) -> str:
    decomposed = unicodedata.normalize("NFKD", text.lower())
    return "".join(ch for ch in decomposed if not unicodedata.combining(ch))


def _tokenize_terms(text: str) -> set[str]:
    normalized = _normalize_text(text)
    tokens = re.findall(r"[a-z0-9]+", normalized)
    return {
        tok
        for tok in tokens
        if (len(tok) > 1 or tok.isdigit()) and tok not in SPANISH_STOPWORDS
    }


def _build_cache_key(question: str, chunk_ids: list[str], adapter_version: str) -> str:
    normalized = re.sub(r"\s+", " ", question.strip().lower())
    raw = f"{adapter_version}|{normalized}|{','.join(chunk_ids)}"
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()


class RagConsultationService:
    def __init__(
        self,
        supabase_client: Optional[SupabaseRestClient] = None,
        generator: Optional[TextGeneratorProtocol] = None,
    ) -> None:
        self._client = supabase_client
        self._generator = generator

    def _get_client(self) -> SupabaseRestClient:
        if self._client is None:
            self._client = SupabaseRestClient()
        return self._client

    def _get_generator(self) -> TextGeneratorProtocol:
        if self._generator is None:
            self._generator = get_shared_generator()
        return self._generator

    def _build_chunk(self, row: dict, docs_by_id: dict[str, dict]) -> NormativeChunk:
        doc = docs_by_id.get(row["document_id"], {})
        hierarchy = int(row["hierarchy_level"])
        return NormativeChunk(
            chunk_id=str(row["id"]),
            document_id=str(row["document_id"]),
            chunk_index=int(row["chunk_index"]),
            article_ref=row.get("article_ref"),
            content=row["content"],
            source_name=doc.get("source_name", "unknown"),
            source_url=doc.get("source_url"),
            norm_number=doc.get("norm_number", "SIN-NUMERO"),
            effective_from=row.get("effective_from"),
            effective_to=row.get("effective_to"),
            hierarchy_level=SourceHierarchyLevel(hierarchy),
            is_citable=bool(row["is_citable"]),
        )

    def _semantic_search_rows(self, question: str, match_count: int) -> list[dict]:
        try:
            embedder = get_shared_embedder()
            query_vec = embedder.embed_query(question)
            if not query_vec:
                return []
            client = self._get_client()
            vec_literal = format_pgvector_literal(query_vec)
            try:
                rows = client.rpc(
                    "hybrid_match_normative_chunks",
                    {
                        "query_text": question,
                        "query_embedding": vec_literal,
                        "match_count": match_count,
                        "min_similarity": 0.28,
                    },
                )
                if rows:
                    return rows
            except Exception:
                pass
            return client.rpc(
                "match_normative_chunks",
                {
                    "query_embedding": vec_literal,
                    "match_count": match_count,
                    "min_similarity": 0.35,
                },
            )
        except Exception:
            return []

    def _fetch_targeted_portal_chunks(
        self,
        query_terms: set[str],
        docs_by_id: dict[str, dict],
    ) -> list[NormativeChunk]:
        is_schedule = bool(query_terms & SCHEDULE_TRIGGER_TERMS) and (
            "ruc" in query_terms or "digito" in query_terms or "cronograma" in query_terms or "vencimiento" in query_terms or "declarar" in query_terms
        )
        is_fx = bool(query_terms & FX_TRIGGER_TERMS) and ("cambio" in query_terms or "sbs" in query_terms)
        if not is_schedule and not is_fx:
            return []

        target_doc_ids: list[str] = []
        for doc_id, doc in docs_by_id.items():
            haystack = _normalize_text(f"{doc.get('norm_number', '')} {doc.get('title', '')} {doc.get('source_url', '')}")
            if is_schedule and any(k in haystack for k in ("vencimiento", "cronograma", "cobligacionmensual", "catrasoregistros")):
                target_doc_ids.append(doc_id)
            elif is_fx and any(k in haystack for k in ("tipocambio", "tipo de cambio", "sbs")):
                target_doc_ids.append(doc_id)

        if not target_doc_ids:
            return []

        client = self._get_client()
        in_list = ",".join(target_doc_ids[:20])
        try:
            rows = client.select(
                "normative_chunks",
                params={
                    "select": "id,document_id,chunk_index,article_ref,content,hierarchy_level,is_citable,effective_from,effective_to",
                    "document_id": f"in.({in_list})",
                    "is_citable": "eq.true",
                    "limit": "40",
                },
            )
        except Exception:
            return []

        scored: list[tuple[float, NormativeChunk]] = []
        for row in rows:
            chunk = self._build_chunk(row, docs_by_id)
            norm_body = _normalize_text(chunk.content)
            hits = len(query_terms & _tokenize_terms(norm_body))
            month_bonus = 2.0 if any(m in norm_body for m in ("noviembre", "nov-2026", "diciembre", "dic")) and (
                "noviembre" in query_terms or "diciembre" in query_terms
            ) else 0.0
            digit_bonus = 1.5 if any(d in query_terms and d in norm_body for d in ("0", "1", "2", "3", "4", "5", "6", "7", "8", "9")) else 0.0
            scored.append((float(hits) + month_bonus + digit_bonus, chunk))

        scored.sort(key=lambda item: item[0], reverse=True)
        return [chunk for _, chunk in scored[:2]]

    def _retrieve_ranked_chunks(self, question: str, top_k: int) -> list[NormativeChunk]:
        bounded_k = min(max(top_k, 1), INTERNAL_MODEL_TOP_K)
        client = self._get_client()

        doc_rows = client.select(
            "normative_documents",
            params={"select": "id,source_name,source_url,norm_number,title", "limit": "500"},
        )
        docs_by_id = {str(row["id"]): row for row in doc_rows}
        query_terms = _tokenize_terms(question)
        required_concepts = _extract_required_concepts(question)

        targeted_chunks = self._fetch_targeted_portal_chunks(query_terms, docs_by_id)
        if targeted_chunks:
            return targeted_chunks[:bounded_k]

        semantic_rows = self._semantic_search_rows(question, match_count=25)

        if semantic_rows:
            scored_semantic: list[tuple[float, NormativeChunk]] = []
            for row in semantic_rows:
                chunk = self._build_chunk(row, docs_by_id)
                sim = float(row.get("similarity") or 0.0)
                doc = docs_by_id.get(chunk.document_id, {})
                combined = f"{doc.get('norm_number', '')} {doc.get('title', '')} {chunk.article_ref or ''} {chunk.content}"
                if not _passes_concept_guard(combined, required_concepts):
                    continue
                term_hits = len(query_terms & _tokenize_terms(combined))
                lexical_boost = min(term_hits, 6) * 0.04
                hierarchy_boost = (5 - int(chunk.hierarchy_level)) * 0.02
                scored_semantic.append((sim + lexical_boost + hierarchy_boost, chunk))
            if scored_semantic:
                scored_semantic.sort(key=lambda item: (item[0], -int(item[1].hierarchy_level)), reverse=True)
                best_raw_sim = max(float(row.get("similarity") or 0.0) for row in semantic_rows)
                norm_q_live = _normalize_text(question)
                wants_live_doc = any(
                    k in norm_q_live
                    for k in (
                        "convocatoria",
                        "publicacion de sunat",
                        "buscar el documento",
                        "busca el documento",
                        "necesito este documento",
                        "examen auxiliar",
                        "guia de los archivos",
                    )
                )
                if (wants_live_doc or best_raw_sim < 0.30) and os.getenv("ENABLE_LIVE_WEB_FALLBACK", "true").strip().lower() in ("1", "true", "yes", "on"):
                    live_first = search_official_portals_live(
                        question=question,
                        required_terms=required_concepts or query_terms,
                        max_results=MAX_TOP_K,
                    )
                    if live_first:
                        return live_first[:bounded_k]
                candidates = [chunk for _, chunk in scored_semantic[:25]]
                reranked = get_shared_reranker().rerank(question, candidates, top_k=bounded_k)
                if reranked:
                    return reranked

        chunk_rows: list[dict] = []
        offset = 0
        page_size = 1000
        while offset < 4000:
            page = client.select(
                "normative_chunks",
                params={
                    "select": "id,document_id,chunk_index,article_ref,content,hierarchy_level,is_citable,effective_from,effective_to",
                    "is_citable": "eq.true",
                    "hierarchy_level": "lte.4",
                    "limit": str(page_size),
                    "offset": str(offset),
                },
            )
            chunk_rows.extend(page)
            if len(page) < page_size:
                break
            offset += page_size

        lexical_scored: list[tuple[float, int, NormativeChunk]] = []
        if query_terms and chunk_rows:
            min_overlap = 2 if len(query_terms) >= 3 else 1
            for row in chunk_rows:
                doc = docs_by_id.get(str(row["document_id"]), {})
                header_text = f"{doc.get('norm_number', '')} {doc.get('title', '')} {row.get('article_ref') or ''}"
                body_text = row["content"]
                if not _passes_concept_guard(f"{header_text} {body_text}", required_concepts):
                    continue
                header_terms = _tokenize_terms(header_text)
                body_terms = _tokenize_terms(body_text)
                overlap_terms = query_terms & (header_terms | body_terms)
                overlap = len(overlap_terms)
                if overlap < min_overlap:
                    continue
                header_hits = len(query_terms & header_terms)
                coverage = overlap / max(len(query_terms), 1)
                hierarchy = int(row["hierarchy_level"])
                hierarchy_bonus = (5 - hierarchy) * 0.12
                lex_score = float(overlap) + (header_hits * 0.75) + (coverage * 2.0) + hierarchy_bonus
                chunk = self._build_chunk(row, docs_by_id)
                lexical_scored.append((lex_score, overlap, chunk))

        if lexical_scored:
            lexical_scored.sort(key=lambda item: (item[0], item[1], -int(item[2].hierarchy_level)), reverse=True)
            return [chunk for _, _, chunk in lexical_scored[:bounded_k]]

        if os.getenv("ENABLE_LIVE_WEB_FALLBACK", "true").strip().lower() in ("1", "true", "yes", "on"):
            live_chunks = search_official_portals_live(
                question=question,
                required_terms=required_concepts or query_terms,
                max_results=bounded_k,
            )
            if live_chunks:
                return live_chunks[:bounded_k]
        return []

    def answer_question(self, request: ConsultationRequest) -> ConsultationResponse:
        consultation_id = str(uuid.uuid4())
        settings = get_settings()

        direct_portal = _try_direct_portal_link_answer(request.question)
        if direct_portal is not None:
            direct_answer, direct_chunk = direct_portal
            saved_id = self._save_pending_curation(
                consultation_id=consultation_id,
                question=request.question,
                chunk_ids=[],
                model_response=direct_answer,
            )
            return ConsultationResponse(
                consultation_id=saved_id,
                answer=direct_answer,
                adapter_version=settings.active_adapter_version,
                retrieved_chunks=[direct_chunk],
                conflicts=[],
                insufficient_evidence=False,
            )

        live_fx = _try_live_fx_answer(request.question)
        if live_fx is not None:
            fx_answer, fx_chunk = live_fx
            saved_id = self._save_pending_curation(
                consultation_id=consultation_id,
                question=request.question,
                chunk_ids=[],
                model_response=fx_answer,
            )
            return ConsultationResponse(
                consultation_id=saved_id,
                answer=fx_answer,
                adapter_version=settings.active_adapter_version,
                retrieved_chunks=[fx_chunk],
                conflicts=[],
                insufficient_evidence=False,
            )

        retrieved = self._retrieve_ranked_chunks(request.question, INTERNAL_MODEL_TOP_K)

        if not retrieved:
            answer_text = (
                "Insuficiencia de evidencia normativa: no existen documentos citables (niveles 1 a 4) "
                "registrados en la biblioteca normativa para sustentar esta consulta. Sube primero la norma correspondiente."
            )
            saved_id = self._save_pending_curation(
                consultation_id=consultation_id,
                question=request.question,
                chunk_ids=[],
                model_response=answer_text,
            )
            return ConsultationResponse(
                consultation_id=saved_id,
                answer=answer_text,
                adapter_version=settings.active_adapter_version,
                retrieved_chunks=[],
                conflicts=[],
                insufficient_evidence=True,
            )

        context_strings = [
            (
                f"[Fuente {idx}] N{int(chunk.hierarchy_level)} | "
                f"{chunk.norm_number} ({chunk.article_ref or 'gral'})"
                f"{f' | URL: {chunk.source_url}' if chunk.source_url else ''}: "
                f"{chunk.content[:MAX_CHARS_PER_CHUNK]}"
            )
            for idx, chunk in enumerate(retrieved, start=1)
        ]

        chunk_ids = [chunk.chunk_id for chunk in retrieved if chunk.chunk_id]
        cache_key = _build_cache_key(request.question, chunk_ids, settings.active_adapter_version)
        cached = _RESPONSE_CACHE.get(cache_key)

        if cached is not None:
            gen_result = cached
        else:
            generator = self._get_generator()
            gen_result = generator.generate(
                GenerationRequest(
                    prompt=request.question,
                    context_chunks=context_strings,
                    max_new_tokens=MAX_NEW_TOKENS_CHAT,
                    temperature=0.1,
                )
            )
            if len(_RESPONSE_CACHE) >= MAX_CACHE_ENTRIES:
                _RESPONSE_CACHE.clear()
            _RESPONSE_CACHE[cache_key] = gen_result

        cleaned_answer = _clean_model_answer(gen_result.text) or gen_result.text
        norm_ans = _normalize_text(cleaned_answer)
        is_insufficient = gen_result.insufficient_evidence or any(
            phrase in norm_ans
            for phrase in (
                "insuficiencia de evidencia normativa",
                "la informacion proporcionada no menciona",
                "los extractos oficiales disponibles en el contexto no responden",
                "no contiene informacion suficiente",
                "no se detalla la alicuota",
                "no se encontro informacion",
                "en las fuentes proporcionadas",
                "no hay informacion sobre",
                "no se menciona en las fuentes",
                "no se encuentra informacion",
            )
        )

        if is_insufficient and os.getenv("ENABLE_LIVE_WEB_FALLBACK", "true").strip().lower() in ("1", "true", "yes", "on"):
            required_concepts = _extract_required_concepts(request.question)
            query_terms = _tokenize_terms(request.question)
            live_chunks = search_official_portals_live(
                question=request.question,
                required_terms=required_concepts or query_terms,
                max_results=MAX_TOP_K,
            )
            if live_chunks:
                live_context = [
                    (
                        f"[Fuente {idx}] N{int(chunk.hierarchy_level)} | "
                        f"{chunk.norm_number} ({chunk.article_ref or 'gral'})"
                        f"{f' | URL: {chunk.source_url}' if chunk.source_url else ''}: "
                        f"{chunk.content[:MAX_CHARS_PER_CHUNK]}"
                    )
                    for idx, chunk in enumerate(live_chunks, start=1)
                ]
                generator = self._get_generator()
                live_gen = generator.generate(
                    GenerationRequest(
                        prompt=request.question,
                        context_chunks=live_context,
                        max_new_tokens=MAX_NEW_TOKENS_CHAT,
                        temperature=0.1,
                    )
                )
                live_cleaned = _clean_model_answer(live_gen.text) or live_gen.text
                live_insuf = live_gen.insufficient_evidence or (
                    "insuficiencia de evidencia normativa" in _normalize_text(live_cleaned)
                )
                if not live_insuf:
                    cleaned_answer = live_cleaned
                    retrieved = live_chunks
                    chunk_ids = [chunk.chunk_id for chunk in retrieved if chunk.chunk_id]
                    is_insufficient = False
                    gen_result = live_gen

        saved_id = self._save_pending_curation(
            consultation_id=consultation_id,
            question=request.question,
            chunk_ids=chunk_ids,
            model_response=cleaned_answer,
        )

        return ConsultationResponse(
            consultation_id=saved_id,
            answer=cleaned_answer,
            adapter_version=gen_result.adapter_version,
            retrieved_chunks=retrieved[:MAX_TOP_K],
            conflicts=[],
            insufficient_evidence=is_insufficient,
        )

    def _save_pending_curation(
        self,
        consultation_id: str,
        question: str,
        chunk_ids: list[str],
        model_response: str,
    ) -> str:
        client = self._get_client()
        normalized_q = re.sub(r"\s+", " ", _normalize_text(question)).strip()
        try:
            existing_rows = client.select(
                "dataset_entrenamiento",
                params={"select": "id,question", "status": "eq.pending", "limit": "100"},
            )
            for row in existing_rows:
                row_q = re.sub(r"\s+", " ", _normalize_text(str(row.get("question") or ""))).strip()
                if row_q == normalized_q:
                    existing_id = str(row["id"])
                    client.update(
                        "dataset_entrenamiento",
                        match_params={"id": f"eq.{existing_id}"},
                        payload={
                            "retrieved_chunk_ids": chunk_ids,
                            "model_response": model_response,
                        },
                    )
                    return existing_id
        except Exception:
            pass

        client.insert(
            "dataset_entrenamiento",
            {
                "id": consultation_id,
                "question": question,
                "retrieved_chunk_ids": chunk_ids,
                "model_response": model_response,
                "status": "pending",
            },
        )
        return consultation_id
