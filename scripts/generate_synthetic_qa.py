import argparse
import json
from pathlib import Path
import re
import sys
import uuid
from dotenv import load_dotenv
import torch

ROOT_DIR = Path(__file__).resolve().parents[1]
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from ai_model_core.config import GenerationRequest, QuantizationConfig
from ai_model_core.inference.generator import QuantizedGenerator
from backend.core.config import get_settings
from backend.db.supabase_client import SupabaseRestClient


BANNED_PHRASES = (
    "se establece lo siguiente",
    "base legal citada",
    "caso (",
    "tacna tumbes",
    "black friday",
    "chatea con nosotros",
    "seleccionar sede",
)


def _normalize(text: str) -> str:
    return re.sub(r"\s+", " ", text.strip().lower())


def _is_verbatim_copy(answer: str, source_chunk: str) -> bool:
    ans_words = re.findall(r"[a-z0-9áéíóúñ]+", answer.lower())
    if len(ans_words) < 12:
        return False
    src_norm = " ".join(re.findall(r"[a-z0-9áéíóúñ]+", source_chunk.lower()))
    window = 10
    hits = 0
    total = max(1, len(ans_words) - window + 1)
    for i in range(total):
        gram = " ".join(ans_words[i : i + window])
        if gram in src_norm:
            hits += 1
    return (hits / total) > 0.65


def passes_quality_gate(question: str, answer: str, source_chunk: str) -> bool:
    q = question.strip()
    a = answer.strip()
    if len(q) < 18 or len(q) > 260 or "?" not in q:
        return False
    if len(a) < 45 or len(a) > 950:
        return False
    lower_all = f"{q} {a}".lower()
    if any(bad in lower_all for bad in BANNED_PHRASES):
        return False
    if _is_verbatim_copy(a, source_chunk):
        return False
    return True


def _parse_qa_json(raw_text: str) -> tuple[str, str] | None:
    match = re.search(r"\{[\s\S]*\}", raw_text)
    if not match:
        return None
    try:
        data = json.loads(match.group(0))
    except Exception:
        return None
    question = str(data.get("question") or data.get("pregunta") or "").strip()
    answer = str(data.get("answer") or data.get("respuesta") or "").strip()
    if not question or not answer:
        return None
    return question, answer


def main() -> None:
    load_dotenv(ROOT_DIR / ".env", override=True)
    parser = argparse.ArgumentParser(prog="generate_synthetic_qa")
    parser.add_argument("--limit", type=int, default=20)
    parser.add_argument("--output-jsonl", type=Path, default=Path("data/datasets/synthetic_supervisor_queue.jsonl"))
    parser.add_argument("--skip-supabase", action="store_true")
    args = parser.parse_args()

    settings = get_settings()
    client = SupabaseRestClient()

    doc_rows = client.select(
        "normative_documents",
        params={"select": "id,source_name,source_url,norm_number,title", "limit": "500"},
    )
    docs_by_id = {str(r["id"]): r for r in doc_rows}

    chunk_rows = client.select(
        "normative_chunks",
        params={
            "select": "id,document_id,article_ref,content,hierarchy_level",
            "is_citable": "eq.true",
            "hierarchy_level": "lte.4",
            "limit": "400",
        },
    )

    existing_rows = client.select(
        "dataset_entrenamiento",
        params={"select": "question", "limit": "500"},
    )
    existing_questions = {_normalize(str(r.get("question") or "")) for r in existing_rows}

    generator = QuantizedGenerator(
        adapter_version="__base_clean__",
        weights_dir=Path(settings.base_weights_dir),
        adapters_root=Path(settings.adapters_dir),
        quant_config=QuantizationConfig(load_in_4bit=torch.cuda.is_available()),
    )

    generated_samples: list[dict] = []
    inserted_count = 0
    rejected_quality = 0

    for row in chunk_rows:
        if len(generated_samples) >= args.limit:
            break
        content = str(row.get("content") or "").strip()
        if len(content) < 220:
            continue
        if any(bad in content.lower() for bad in BANNED_PHRASES):
            continue

        doc = docs_by_id.get(str(row["document_id"]), {})
        norm_number = str(doc.get("norm_number") or "Norma SUNAT")
        source_url = str(doc.get("source_url") or "")
        article_ref = str(row.get("article_ref") or "general")

        teacher_prompt = (
            "A partir exclusivamente del siguiente extracto tributario peruano, crea UNA pregunta practica "
            "que haria un contador y su respuesta directa, clara y concisa en espanol. "
            "NO copies el texto literal, NO repitas la pregunta en la respuesta y NO inventes datos. "
            "Responde SOLO un objeto JSON valido con las claves 'question' y 'answer'."
        )
        context_block = (
            f"Norma: {norm_number} ({article_ref})"
            f"{f' | URL: {source_url}' if source_url else ''}\n"
            f"Extracto:\n{content[:900]}"
        )

        result = generator.generate(
            GenerationRequest(
                prompt=teacher_prompt,
                context_chunks=[context_block],
                max_new_tokens=260,
                temperature=0.25,
            )
        )
        parsed = _parse_qa_json(result.text)
        if not parsed:
            rejected_quality += 1
            continue

        question, answer = parsed
        norm_q = _normalize(question)
        if norm_q in existing_questions or not passes_quality_gate(question, answer, content):
            rejected_quality += 1
            continue

        existing_questions.add(norm_q)
        legal_basis = [norm_number] + ([source_url] if source_url else [])
        sample = {
            "instruction": question,
            "context": context_block,
            "response": answer,
            "legal_citations": legal_basis,
            "source_origin": "synthetic_pending_supervisor",
        }
        generated_samples.append(sample)

        if not args.skip_supabase:
            try:
                client.insert(
                    "dataset_entrenamiento",
                    {
                        "id": str(uuid.uuid4()),
                        "question": question,
                        "retrieved_chunk_ids": [str(row["id"])],
                        "model_response": answer,
                        "curated_response": answer,
                        "verified_legal_basis": legal_basis,
                        "status": "pending_supervisor",
                        "reviewer_user_id": "generador_ia_local",
                    },
                )
                inserted_count += 1
            except Exception:
                continue

    args.output_jsonl.parent.mkdir(parents=True, exist_ok=True)
    with args.output_jsonl.open("w", encoding="utf-8") as fh:
        for item in generated_samples:
            fh.write(json.dumps(item, ensure_ascii=False) + "\n")

    print(
        json.dumps(
            {
                "generated_valid": len(generated_samples),
                "rejected_by_quality_gate": rejected_quality,
                "inserted_to_supervisor_queue": inserted_count,
                "output_jsonl": str(args.output_jsonl),
            },
            ensure_ascii=False,
            indent=2,
        )
    )


if __name__ == "__main__":
    main()
