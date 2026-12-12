import argparse
import hashlib
import json
from pathlib import Path
import re
import sys
import uuid
from dotenv import load_dotenv
import openpyxl

ROOT_DIR = Path(__file__).resolve().parent.parent
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from backend.db.supabase_client import SupabaseRestClient
from data_pipeline.schemas import SourceHierarchyLevel


def _clean_text(value: object) -> str:
    if value is None:
        return ""
    text = str(value).strip()
    text = re.sub(r"\bCHULLPI\b", "tax_con_fe", text, flags=re.IGNORECASE)
    return re.sub(r"[ \t]+", " ", text).strip()


def _map_hierarchy(verification_level: str, norm_base: str) -> SourceHierarchyLevel:
    ver_lower = verification_level.lower()
    norm_lower = norm_base.lower()
    if "observancia obligatoria" in ver_lower or "observancia obligatoria" in norm_lower:
        return SourceHierarchyLevel.RTF_OBSERVANCIA_OBLIGATORIA
    if "rtf" in norm_lower or "tribunal fiscal" in ver_lower or "casacion" in norm_lower:
        return SourceHierarchyLevel.OTRAS_RTF_CASACIONES
    if "texto de la norma" in ver_lower:
        return SourceHierarchyLevel.NORMA_VIGENTE
    if "informe" in ver_lower or "orientación" in ver_lower or "orientacion" in ver_lower or "sunat" in ver_lower:
        return SourceHierarchyLevel.INFORME_OFICIO_SUNAT
    return SourceHierarchyLevel.NORMA_VIGENTE


def parse_bateria_excel(excel_path: Path) -> tuple[list[dict], list[dict]]:
    wb = openpyxl.load_workbook(str(excel_path), data_only=True)
    ws = wb["Batería"]
    verified_rows: list[dict] = []
    pending_rows: list[dict] = []

    for row in ws.iter_rows(min_row=2, values_only=True):
        number = row[0]
        form_code = _clean_text(row[1])
        block = _clean_text(row[2])
        casilla = _clean_text(row[3])
        question = _clean_text(row[4])
        answer = _clean_text(row[5])
        validation_rule = _clean_text(row[6])
        norm_base = _clean_text(row[7])
        verification_level = _clean_text(row[8])
        source_consulted = _clean_text(row[9])
        status_text = _clean_text(row[10])
        source_url = _clean_text(row[11])

        if not question or not answer:
            continue

        item = {
            "number": number,
            "form_code": form_code,
            "block": block,
            "casilla": casilla,
            "question": question,
            "answer": answer,
            "validation_rule": validation_rule,
            "norm_base": norm_base,
            "verification_level": verification_level,
            "source_consulted": source_consulted,
            "status_text": status_text,
            "source_url": source_url or None,
        }

        if status_text and "verificada" in status_text.lower() and norm_base:
            verified_rows.append(item)
        else:
            pending_rows.append(item)

    return verified_rows, pending_rows


def export_jsonl(verified_rows: list[dict], output_jsonl: Path) -> int:
    output_jsonl.parent.mkdir(parents=True, exist_ok=True)
    lines: list[str] = []
    for item in verified_rows:
        level = int(_map_hierarchy(item["verification_level"], item["norm_base"]))
        chunk_tag = f"BAT-{item['form_code']}-{item['number']}"
        context_text = (
            f"[CHUNK:{chunk_tag}] Nivel {level} | {item['norm_base']} | "
            f"Formulario/Casilla: {item['casilla']} | Bloque: {item['block']}. "
            f"Fuente: {item['source_consulted']}. "
            f"Criterio y validación: {item['answer']} {item['validation_rule']}"
        ).strip()
        sample = {
            "instruction": item["question"],
            "context": context_text,
            "response": f"{item['answer']} [CHUNK:{chunk_tag}]",
            "legal_citations": [item["norm_base"]],
            "hierarchy_levels": [level],
            "source_origin": "official_normative",
        }
        lines.append(json.dumps(sample, ensure_ascii=False))

    output_jsonl.write_text("\n".join(lines) + ("\n" if lines else ""), encoding="utf-8")
    return len(lines)


def ingest_into_supabase(
    verified_rows: list[dict],
    pending_rows: list[dict],
    skip_supabase: bool = False,
) -> dict:
    if skip_supabase:
        return {"skipped_supabase": True}

    client = SupabaseRestClient()
    existing_docs = client.select("normative_documents", params={"select": "id,content_hash", "limit": "2000"})
    existing_doc_by_hash = {row["content_hash"]: row["id"] for row in existing_docs}

    existing_train = client.select("dataset_entrenamiento", params={"select": "id,question", "limit": "2000"})
    existing_questions = {re.sub(r"\s+", " ", row["question"].strip().lower()) for row in existing_train}

    docs_inserted = 0
    chunks_inserted = 0
    approved_train_inserted = 0
    pending_train_inserted = 0

    grouped: dict[str, list[dict]] = {}
    for item in verified_rows:
        group_key = f"{item['form_code']}|{item['block']}|{item['norm_base']}"
        grouped.setdefault(group_key, []).append(item)

    for group_key, items in grouped.items():
        first = items[0]
        level = _map_hierarchy(first["verification_level"], first["norm_base"])
        doc_signature = f"bateria_ff::{group_key}"
        content_hash = hashlib.sha256(doc_signature.encode("utf-8")).hexdigest()

        if content_hash in existing_doc_by_hash:
            doc_id = existing_doc_by_hash[content_hash]
        else:
            doc_id = str(uuid.uuid4())
            title = f"FV {first['form_code']} - {first['block']}: {first['norm_base']}"[:180]
            client.insert(
                "normative_documents",
                {
                    "id": doc_id,
                    "source_name": "bateria_ff",
                    "source_url": first["source_url"],
                    "norm_number": first["norm_base"][:120],
                    "title": title,
                    "hierarchy_level": int(level),
                    "is_citable": True,
                    "content_hash": content_hash,
                },
            )
            existing_doc_by_hash[content_hash] = doc_id
            docs_inserted += 1

            chunk_rows = []
            for idx, item in enumerate(items):
                chunk_id = str(uuid.uuid4())
                chunk_content = (
                    f"Caso ({item['casilla']}): {item['question']}\n"
                    f"Criterio oficial: {item['answer']}\n"
                    f"Validación operativa: {item['validation_rule']}\n"
                    f"Fuente: {item['source_consulted']}"
                ).strip()
                chunk_rows.append(
                    {
                        "id": chunk_id,
                        "document_id": doc_id,
                        "chunk_index": idx,
                        "article_ref": item["casilla"][:120] if item["casilla"] else None,
                        "content": chunk_content,
                        "hierarchy_level": int(level),
                        "is_citable": True,
                    }
                )
            if chunk_rows:
                client.insert("normative_chunks", chunk_rows)
                chunks_inserted += len(chunk_rows)

    approved_batch = []
    for item in verified_rows:
        norm_q = re.sub(r"\s+", " ", item["question"].strip().lower())
        if norm_q in existing_questions:
            continue
        existing_questions.add(norm_q)
        legal_basis = [x for x in [item["norm_base"], item["source_consulted"]] if x]
        approved_batch.append(
            {
                "id": str(uuid.uuid4()),
                "question": item["question"],
                "retrieved_chunk_ids": [],
                "model_response": item["answer"],
                "curated_response": item["answer"],
                "verified_legal_basis": legal_basis,
                "status": "approved",
                "reviewer_user_id": "ff_asesoria_fiscal",
                "exported_batch_version": "bateria_ff_v1",
            }
        )

    for idx in range(0, len(approved_batch), 30):
        client.insert("dataset_entrenamiento", approved_batch[idx : idx + 30])
        approved_train_inserted += len(approved_batch[idx : idx + 30])

    pending_batch = []
    for item in pending_rows:
        norm_q = re.sub(r"\s+", " ", item["question"].strip().lower())
        if norm_q in existing_questions:
            continue
        existing_questions.add(norm_q)
        pending_batch.append(
            {
                "id": str(uuid.uuid4()),
                "question": item["question"],
                "retrieved_chunk_ids": [],
                "model_response": item["answer"],
                "curated_response": None,
                "verified_legal_basis": [],
                "status": "pending",
                "reviewer_user_id": None,
            }
        )

    for idx in range(0, len(pending_batch), 30):
        client.insert("dataset_entrenamiento", pending_batch[idx : idx + 30])
        pending_train_inserted += len(pending_batch[idx : idx + 30])

    return {
        "supabase_url": client.base_url,
        "docs_inserted": docs_inserted,
        "chunks_inserted": chunks_inserted,
        "approved_train_inserted": approved_train_inserted,
        "pending_train_inserted": pending_train_inserted,
    }


def main() -> None:
    load_dotenv(ROOT_DIR / ".env", override=True)
    parser = argparse.ArgumentParser(prog="ingest_bateria_ff")
    parser.add_argument(
        "--excel",
        type=Path,
        default=Path("documentos/Bateria de consultas 621 y 617 FF.xlsx"),
    )
    parser.add_argument(
        "--output-jsonl",
        type=Path,
        default=Path("data/datasets/bateria_ff_621_617.jsonl"),
    )
    parser.add_argument("--skip-supabase", action="store_true")
    args = parser.parse_args()

    verified_rows, pending_rows = parse_bateria_excel(args.excel)
    jsonl_count = export_jsonl(verified_rows, args.output_jsonl)
    db_result = ingest_into_supabase(verified_rows, pending_rows, skip_supabase=args.skip_supabase)
    print(
        json.dumps(
            {
                "verified_parsed": len(verified_rows),
                "pending_parsed": len(pending_rows),
                "jsonl_path": str(args.output_jsonl),
                "jsonl_samples": jsonl_count,
                "supabase": db_result,
            },
            indent=2,
            ensure_ascii=False,
        )
    )


if __name__ == "__main__":
    main()
