from datetime import date
import hashlib
import os
from pathlib import Path
import re
from typing import Optional, Protocol
import unicodedata
import uuid
from pydantic import BaseModel, Field
from ai_model_core.config import GenerationRequest, GenerationResult, QuantizationConfig
from backend.core.config import get_settings
from backend.db.supabase_client import SupabaseRestClient
from backend.services.embedding_service import format_pgvector_literal, get_shared_embedder
from data_pipeline.schemas import NormativeChunk, NormativeConflict, SourceHierarchyLevel


SPANISH_STOPWORDS = {
    "el", "la", "los", "las", "de", "del", "en", "y", "o", "a", "un", "una",
    "es", "son", "que", "cual", "como", "para", "por", "con", "se", "su",
    "al", "lo", "le", "sobre", "ante", "sin", "entre", "mas", "pero",
    "mi", "mis", "tu", "sus", "dame", "dime", "quiero", "saber", "cuales",
    "esta", "este", "estos", "estas", "ese", "esa", "exacta", "exacto",
    "empresa", "tengo", "puede", "puedo", "debo", "debe", "hay", "si", "no",
}

MAX_TOP_K = 2
MAX_CHARS_PER_CHUNK = 750
MAX_NEW_TOKENS_CHAT = 220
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

UUID_PATTERN = re.compile(r"[\[\(]?[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}[\]\)]?", re.I)
SHORT_UUID_PATTERN = re.compile(r"\[[0-9a-f]{6,8}-[0-9a-f]{4}-[0-9a-f-]{2,}\b\]?", re.I)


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
            return client.rpc(
                "match_normative_chunks",
                {
                    "query_embedding": format_pgvector_literal(query_vec),
                    "match_count": match_count,
                    "min_similarity": 0.40,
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
        bounded_k = min(max(top_k, 1), MAX_TOP_K)
        client = self._get_client()

        doc_rows = client.select(
            "normative_documents",
            params={"select": "id,source_name,source_url,norm_number,title", "limit": "500"},
        )
        docs_by_id = {str(row["id"]): row for row in doc_rows}
        query_terms = _tokenize_terms(question)

        targeted_chunks = self._fetch_targeted_portal_chunks(query_terms, docs_by_id)
        if targeted_chunks:
            return targeted_chunks[:bounded_k]

        semantic_rows = self._semantic_search_rows(question, match_count=12)

        if semantic_rows:
            scored_semantic: list[tuple[float, NormativeChunk]] = []
            for row in semantic_rows:
                chunk = self._build_chunk(row, docs_by_id)
                sim = float(row.get("similarity") or 0.0)
                doc = docs_by_id.get(chunk.document_id, {})
                combined = f"{doc.get('norm_number', '')} {doc.get('title', '')} {chunk.article_ref or ''} {chunk.content}"
                term_hits = len(query_terms & _tokenize_terms(combined))
                lexical_boost = min(term_hits, 6) * 0.04
                hierarchy_boost = (5 - int(chunk.hierarchy_level)) * 0.02
                scored_semantic.append((sim + lexical_boost + hierarchy_boost, chunk))
            scored_semantic.sort(key=lambda item: (item[0], -int(item[1].hierarchy_level)), reverse=True)
            return [chunk for _, chunk in scored_semantic[:bounded_k]]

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

        if not lexical_scored:
            return []
        lexical_scored.sort(key=lambda item: (item[0], item[1], -int(item[2].hierarchy_level)), reverse=True)
        return [chunk for _, _, chunk in lexical_scored[:bounded_k]]

    def answer_question(self, request: ConsultationRequest) -> ConsultationResponse:
        retrieved = self._retrieve_ranked_chunks(request.question, request.top_k)
        consultation_id = str(uuid.uuid4())
        settings = get_settings()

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
            retrieved_chunks=retrieved,
            conflicts=[],
            insufficient_evidence=gen_result.insufficient_evidence,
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
