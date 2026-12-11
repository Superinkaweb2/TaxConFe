import json
from pathlib import Path
from data_pipeline.schemas import NormativeChunk, NormativeDocument, TrainingSample


QUESTION_TEMPLATES = (
    "¿Qué establece {norm_number} ({article_ref}) respecto a {topic}?",
    "Según la normativa peruana vigente ({norm_number}), ¿cuál es el criterio aplicable en {article_ref}?",
    "Necesito el sustento legal exacto de {norm_number} ({article_ref}) para revisión de cierre mensual.",
)


def _extract_topic(text: str, fallback: str) -> str:
    first_line = next((ln.strip() for ln in text.splitlines() if len(ln.strip()) >= 20), fallback)
    cleaned = first_line[:95].rstrip(".,;:")
    return cleaned if cleaned else fallback


class JsonlDatasetBuilder:
    def write_jsonl(self, samples: list[TrainingSample], output_path: Path) -> Path:
        output_path.parent.mkdir(parents=True, exist_ok=True)
        with output_path.open("w", encoding="utf-8") as fh:
            for sample in samples:
                fh.write(json.dumps(sample.model_dump(), ensure_ascii=False) + "\n")
        return output_path

    def build_from_curation_records(self, records: list[dict], output_path: Path) -> Path:
        samples: list[TrainingSample] = []
        for row in records:
            instruction = str(row.get("question") or "").strip()
            response = str(row.get("corrected_answer") or row.get("model_answer") or "").strip()
            if not instruction or not response:
                continue
            cited = [str(c) for c in (row.get("cited_chunk_ids") or [])]
            context = str(row.get("legal_basis_note") or "").strip()
            samples.append(
                TrainingSample(
                    instruction=instruction,
                    context=context,
                    response=response,
                    cited_chunk_ids=cited,
                    hierarchy_levels=[1],
                )
            )
        return self.write_jsonl(samples, output_path)

    def build_from_documents(
        self,
        items: list[tuple[NormativeDocument, list[NormativeChunk]]],
        output_path: Path,
        max_chunks_per_doc: int = 12,
    ) -> list[TrainingSample]:
        samples: list[TrainingSample] = []
        for doc, chunks in items:
            if not doc.is_citable:
                continue
            for idx, chunk in enumerate(chunks[:max_chunks_per_doc]):
                body = chunk.content.strip()
                if len(body) < 160:
                    continue
                article_ref = (chunk.article_ref or f"Sección {idx + 1}").strip()
                topic = _extract_topic(body, doc.title)
                template = QUESTION_TEMPLATES[idx % len(QUESTION_TEMPLATES)]
                instruction = template.format(
                    norm_number=doc.norm_number,
                    article_ref=article_ref,
                    topic=topic,
                )
                context = (
                    f"[CHUNK:{chunk.chunk_id}] {doc.norm_number} | {doc.title} | "
                    f"{article_ref} | Nivel {int(doc.hierarchy_level)} | Fuente: {doc.source_name}\n"
                    f"{body}"
                )
                summary_excerpt = body[:750].strip()
                response = (
                    f"De acuerdo con {doc.norm_number} ({article_ref}, Nivel {int(doc.hierarchy_level)} - "
                    f"{doc.source_name}), se establece lo siguiente:\n\n"
                    f"{summary_excerpt}\n\n"
                    f"Base legal citada: [{chunk.chunk_id}] {doc.norm_number} ({article_ref})."
                )
                samples.append(
                    TrainingSample(
                        instruction=instruction,
                        context=context,
                        response=response,
                        cited_chunk_ids=[chunk.chunk_id],
                        hierarchy_levels=[int(doc.hierarchy_level)],
                    )
                )
        self.write_jsonl(samples, output_path)
        return samples

    def merge_jsonl_files(self, input_paths: list[Path], output_path: Path) -> int:
        output_path.parent.mkdir(parents=True, exist_ok=True)
        seen: set[tuple[str, str]] = set()
        merged_lines: list[str] = []

        for path in input_paths:
            if not path.exists():
                continue
            for raw_line in path.read_text(encoding="utf-8").splitlines():
                line = raw_line.strip()
                if not line:
                    continue
                try:
                    obj = json.loads(line)
                except Exception:
                    continue
                key = (str(obj.get("instruction", "")).strip(), str(obj.get("response", "")).strip()[:160])
                if not key[0] or key in seen:
                    continue
                seen.add(key)
                merged_lines.append(json.dumps(obj, ensure_ascii=False))

        output_path.write_text("\n".join(merged_lines) + ("\n" if merged_lines else ""), encoding="utf-8")
        return len(merged_lines)
