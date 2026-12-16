from datetime import date
import hashlib
from pathlib import Path
from typing import Literal, Optional
import uuid
from fastapi import APIRouter, File, Form, HTTPException, UploadFile
import httpx
from pydantic import BaseModel, Field
from backend.db.supabase_client import SupabaseRestClient
from data_pipeline.extractors.pdf_extractor import PdfTextExtractor
from data_pipeline.processing.hierarchical_chunker import HierarchicalChunker
from data_pipeline.processing.metadata_classifier import classify_normative_metadata
from data_pipeline.schemas import NormativeDocument, SourceHierarchyLevel, SourceNameLiteral
from data_pipeline.scrapers.http_utils import fetch_url_as_artifact
from data_pipeline.scrapers.sync_runner import (
    OfficialSyncReport,
    sync_official_sources_to_supabase,
)

router = APIRouter(prefix="/documents", tags=["documents"])


class DocumentUploadResponse(BaseModel):
    document_id: str
    norm_number: str
    title: str
    source_name: str
    hierarchy_level: SourceHierarchyLevel
    effective_from: Optional[date] = None
    chunks_indexed: int
    auto_classified: bool = True


class DocumentListItem(BaseModel):
    id: str
    source_name: str
    norm_number: str
    title: str
    hierarchy_level: int
    is_citable: bool
    effective_from: Optional[str] = None
    source_url: Optional[str] = None
    created_at: Optional[str] = None


class OfficialSyncRequest(BaseModel):
    sources: list[str] = Field(
        default_factory=lambda: [
            "sunat",
            "el_peruano",
            "congreso",
            "gob_pe_congreso",
            "tribunal_fiscal_gob",
            "tribunal_fiscal_mef",
            "sbs",
        ]
    )
    max_per_source: int = 4


class ImportUrlRequest(BaseModel):
    url: str
    hierarchy_level: Optional[SourceHierarchyLevel] = None
    norm_number: Optional[str] = None


@router.get("", response_model=list[DocumentListItem])
async def list_normative_documents() -> list[DocumentListItem]:
    try:
        client = SupabaseRestClient()
        rows = client.select(
            "normative_documents",
            params={
                "select": "id,source_name,norm_number,title,hierarchy_level,is_citable,effective_from,source_url,created_at",
                "order": "created_at.desc",
                "limit": "500",
            },
        )
        items: list[DocumentListItem] = []
        for row in rows:
            items.append(
                DocumentListItem(
                    id=str(row.get("id", "")),
                    source_name=str(row.get("source_name") or "sunat"),
                    norm_number=str(row.get("norm_number") or "Sin número"),
                    title=str(row.get("title") or "Documento normativo"),
                    hierarchy_level=int(row.get("hierarchy_level") or 1),
                    is_citable=bool(row.get("is_citable", True)),
                    effective_from=row.get("effective_from"),
                    source_url=row.get("source_url"),
                    created_at=row.get("created_at"),
                )
            )
        return items
    except httpx.HTTPStatusError as exc:
        raise HTTPException(status_code=502, detail=f"Supabase error: {exc.response.text}") from exc
    except Exception as exc:
        raise HTTPException(status_code=500, detail=str(exc)) from exc


@router.post("/sync-official", response_model=OfficialSyncReport)
async def sync_official_normative_sources(
    payload: Optional[OfficialSyncRequest] = None,
) -> OfficialSyncReport:
    req = payload or OfficialSyncRequest()
    try:
        return sync_official_sources_to_supabase(
            sources=req.sources,
            max_per_source=req.max_per_source,
        )
    except httpx.HTTPStatusError as exc:
        raise HTTPException(status_code=502, detail=f"Supabase error: {exc.response.text}") from exc
    except Exception as exc:
        raise HTTPException(status_code=500, detail=str(exc)) from exc


@router.post("/upload", response_model=DocumentUploadResponse)
async def upload_normative_document(
    file: UploadFile = File(...),
    source_name: Optional[SourceNameLiteral] = Form(None),
    norm_number: Optional[str] = Form(None),
    title: Optional[str] = Form(None),
    hierarchy_level: Optional[SourceHierarchyLevel] = Form(None),
    effective_from: Optional[date] = Form(None),
    source_url: Optional[str] = Form(None),
) -> DocumentUploadResponse:
    raw_bytes = await file.read()
    if not raw_bytes:
        raise HTTPException(status_code=400, detail="El archivo subido esta vacio")

    filename = file.filename or "document.txt"
    extractor = PdfTextExtractor()
    text = extractor.extract_bytes(raw_bytes, filename)
    if not text:
        raise HTTPException(status_code=400, detail="No se pudo extraer texto del archivo")

    detected = classify_normative_metadata(
        text=text,
        filename=filename,
        url=source_url,
        fallback_source="accountant_upload",
    )

    resolved_source = source_name or detected.source_name
    resolved_norm = (norm_number or "").strip() or detected.norm_number
    resolved_title = (title or "").strip() or detected.title
    resolved_level = hierarchy_level or detected.hierarchy_level
    resolved_effective = effective_from or detected.effective_from
    auto_classified = not any([source_name, norm_number, title, hierarchy_level, effective_from])

    content_hash = hashlib.sha256(text.encode("utf-8")).hexdigest()
    doc_id = str(uuid.uuid4())
    is_citable = resolved_level != SourceHierarchyLevel.SENAL_ESPECIALISTA_NO_CITABLE

    document = NormativeDocument(
        document_id=doc_id,
        source_name=resolved_source,
        source_url=source_url,
        norm_number=resolved_norm,
        title=resolved_title,
        effective_from=resolved_effective,
        hierarchy_level=resolved_level,
        is_citable=is_citable,
        content_hash=content_hash,
        raw_text=text,
    )
    chunks = HierarchicalChunker().chunk(document)

    try:
        client = SupabaseRestClient()
        existing = client.select(
            "normative_documents",
            params={"select": "id,norm_number,title,source_name,hierarchy_level,effective_from", "content_hash": f"eq.{content_hash}"},
        )
        if existing:
            row = existing[0]
            existing_chunks = client.select(
                "normative_chunks",
                params={"select": "id", "document_id": f"eq.{row['id']}"},
            )
            return DocumentUploadResponse(
                document_id=row["id"],
                norm_number=row["norm_number"],
                title=row["title"],
                source_name=row["source_name"],
                hierarchy_level=SourceHierarchyLevel(row["hierarchy_level"]),
                effective_from=row.get("effective_from"),
                chunks_indexed=len(existing_chunks),
                auto_classified=auto_classified,
            )

        client.insert(
            "normative_documents",
            {
                "id": doc_id,
                "source_name": resolved_source,
                "source_url": source_url,
                "norm_number": resolved_norm,
                "title": resolved_title,
                "effective_from": resolved_effective.isoformat() if resolved_effective else None,
                "hierarchy_level": int(resolved_level),
                "is_citable": is_citable,
                "content_hash": content_hash,
            },
        )
        if chunks:
            chunk_rows = [
                {
                    "id": chunk.chunk_id,
                    "document_id": doc_id,
                    "chunk_index": chunk.chunk_index,
                    "article_ref": chunk.article_ref,
                    "content": chunk.content,
                    "hierarchy_level": int(chunk.hierarchy_level),
                    "is_citable": chunk.is_citable,
                    "effective_from": chunk.effective_from.isoformat() if chunk.effective_from else None,
                }
                for chunk in chunks
            ]
            client.insert("normative_chunks", chunk_rows)
    except httpx.HTTPStatusError as exc:
        raise HTTPException(status_code=502, detail=f"Supabase error: {exc.response.text}") from exc
    except Exception as exc:
        raise HTTPException(status_code=500, detail=str(exc)) from exc

    return DocumentUploadResponse(
        document_id=doc_id,
        norm_number=resolved_norm,
        title=resolved_title,
        source_name=resolved_source,
        hierarchy_level=resolved_level,
        effective_from=resolved_effective,
        chunks_indexed=len(chunks),
        auto_classified=auto_classified,
    )


@router.post("/import-url", response_model=DocumentUploadResponse)
async def import_normative_from_url(payload: ImportUrlRequest) -> DocumentUploadResponse:
    target_url = payload.url.strip()
    if not target_url.startswith(("http://", "https://")):
        raise HTTPException(status_code=400, detail="Ingresa una URL oficial válida que comience con https://")

    try:
        artifact = fetch_url_as_artifact(
            source_name="sunat",
            url=target_url,
            output_dir=Path("data/raw/url_imports"),
        )
    except Exception as exc:
        raise HTTPException(status_code=400, detail=f"No se pudo leer la página o PDF: {exc}") from exc

    raw_text = (artifact.raw_content or "").strip()
    if len(raw_text) < 120:
        raise HTTPException(
            status_code=400,
            detail="La página requiere JavaScript o no expone texto directo. Si puedes imprimirla a PDF desde el navegador, súbela arriba.",
        )

    detected = classify_normative_metadata(
        text=f"{artifact.title}\n{raw_text}",
        filename=target_url.split("/")[-1] or "norma.html",
        url=target_url,
        fallback_source="accountant_upload",
    )
    resolved_norm = (payload.norm_number or "").strip() or detected.norm_number
    resolved_level = payload.hierarchy_level or detected.hierarchy_level
    resolved_source = detected.source_name
    resolved_title = artifact.title or detected.title
    content_hash = hashlib.sha256(raw_text.encode("utf-8")).hexdigest()
    doc_id = str(uuid.uuid4())
    is_citable = resolved_level != SourceHierarchyLevel.SENAL_ESPECIALISTA_NO_CITABLE

    document = NormativeDocument(
        document_id=doc_id,
        source_name=resolved_source,
        source_url=target_url,
        norm_number=resolved_norm,
        title=resolved_title,
        effective_from=detected.effective_from,
        hierarchy_level=resolved_level,
        is_citable=is_citable,
        content_hash=content_hash,
        raw_text=raw_text,
    )
    chunks = HierarchicalChunker().chunk(document)

    try:
        client = SupabaseRestClient()
        existing = client.select(
            "normative_documents",
            params={"select": "id,norm_number,title,source_name,hierarchy_level,effective_from", "content_hash": f"eq.{content_hash}"},
        )
        if existing:
            row = existing[0]
            existing_chunks = client.select(
                "normative_chunks",
                params={"select": "id", "document_id": f"eq.{row['id']}"},
            )
            return DocumentUploadResponse(
                document_id=row["id"],
                norm_number=row["norm_number"],
                title=row["title"],
                source_name=row["source_name"],
                hierarchy_level=SourceHierarchyLevel(row["hierarchy_level"]),
                effective_from=row.get("effective_from"),
                chunks_indexed=len(existing_chunks),
                auto_classified=True,
            )

        client.insert(
            "normative_documents",
            {
                "id": doc_id,
                "source_name": resolved_source,
                "source_url": target_url,
                "norm_number": resolved_norm,
                "title": resolved_title,
                "effective_from": detected.effective_from.isoformat() if detected.effective_from else None,
                "hierarchy_level": int(resolved_level),
                "is_citable": is_citable,
                "content_hash": content_hash,
            },
        )
        if chunks:
            client.insert(
                "normative_chunks",
                [
                    {
                        "id": chunk.chunk_id,
                        "document_id": doc_id,
                        "chunk_index": chunk.chunk_index,
                        "article_ref": chunk.article_ref,
                        "content": chunk.content,
                        "hierarchy_level": int(chunk.hierarchy_level),
                        "is_citable": chunk.is_citable,
                        "effective_from": chunk.effective_from.isoformat() if chunk.effective_from else None,
                    }
                    for chunk in chunks
                ],
            )
    except httpx.HTTPStatusError as exc:
        raise HTTPException(status_code=502, detail=f"Supabase error: {exc.response.text}") from exc
    except Exception as exc:
        raise HTTPException(status_code=500, detail=str(exc)) from exc

    return DocumentUploadResponse(
        document_id=doc_id,
        norm_number=resolved_norm,
        title=resolved_title,
        source_name=resolved_source,
        hierarchy_level=resolved_level,
        effective_from=detected.effective_from,
        chunks_indexed=len(chunks),
        auto_classified=True,
    )
