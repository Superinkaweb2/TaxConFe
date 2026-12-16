import argparse
import json
from pathlib import Path
import random
import sys
from dotenv import load_dotenv

ROOT_DIR = Path(__file__).resolve().parents[1]
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from backend.db.supabase_client import SupabaseRestClient


ABSTENTION_ANSWER = (
    "Insuficiencia de evidencia normativa: los extractos oficiales disponibles en el contexto "
    "no responden directamente esta consulta. Para evitar imprecisiones, carga la norma específica "
    "o consulta el portal oficial correspondiente."
)


def main() -> None:
    load_dotenv(ROOT_DIR / ".env", override=True)
    parser = argparse.ArgumentParser(prog="build_abstention_dataset")
    parser.add_argument("--base-jsonl", type=Path, default=Path("data/datasets/bateria_ff_621_617.jsonl"))
    parser.add_argument("--output-jsonl", type=Path, default=Path("data/datasets/train_balanced_v0.4.jsonl"))
    parser.add_argument("--negative-ratio", type=float, default=0.20)
    args = parser.parse_args()

    positives: list[dict] = []
    seen_q: set[str] = set()

    if args.base_jsonl.exists():
        for line in args.base_jsonl.read_text(encoding="utf-8").splitlines():
            line = line.strip()
            if not line:
                continue
            item = json.loads(line)
            q = str(item.get("instruction") or "").strip()
            r = str(item.get("response") or "").strip()
            if q and r and q.lower() not in seen_q:
                seen_q.add(q.lower())
                positives.append(
                    {
                        "instruction": q,
                        "context": str(item.get("context") or "").strip(),
                        "response": r,
                    }
                )

    try:
        client = SupabaseRestClient()
        approved = client.select(
            "dataset_entrenamiento",
            params={"select": "question,curated_response,model_response,verified_legal_basis", "status": "eq.approved", "limit": "500"},
        )
        for row in approved:
            q = str(row.get("question") or "").strip()
            r = str(row.get("curated_response") or row.get("model_response") or "").strip()
            basis = " | ".join(row.get("verified_legal_basis") or [])
            if q and r and q.lower() not in seen_q:
                seen_q.add(q.lower())
                positives.append({"instruction": q, "context": basis, "response": r})
    except Exception:
        pass

    rng = random.Random(42)
    negatives: list[dict] = []
    target_neg = max(4, int(len(positives) * args.negative_ratio))
    contexts_pool = [p["context"] for p in positives if len(p["context"]) > 40]

    if len(positives) >= 4 and len(contexts_pool) >= 4:
        sample_indices = list(range(len(positives)))
        rng.shuffle(sample_indices)
        for idx in sample_indices[:target_neg]:
            q = positives[idx]["instruction"]
            wrong_idx = (idx + len(positives) // 2) % len(positives)
            wrong_ctx = positives[wrong_idx]["context"]
            if wrong_ctx and wrong_ctx != positives[idx]["context"]:
                negatives.append(
                    {
                        "instruction": q,
                        "context": wrong_ctx,
                        "response": ABSTENTION_ANSWER,
                    }
                )

    combined = positives + negatives
    rng.shuffle(combined)
    args.output_jsonl.parent.mkdir(parents=True, exist_ok=True)
    with args.output_jsonl.open("w", encoding="utf-8") as fh:
        for item in combined:
            fh.write(json.dumps(item, ensure_ascii=False) + "\n")

    print(
        json.dumps(
            {
                "positives": len(positives),
                "abstention_negatives": len(negatives),
                "total_samples": len(combined),
                "output_jsonl": str(args.output_jsonl),
            },
            indent=2,
        )
    )


if __name__ == "__main__":
    main()
