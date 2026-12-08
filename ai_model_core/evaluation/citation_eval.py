from typing import Optional
from pydantic import BaseModel, Field
from ai_model_core.config import GenerationRequest
from ai_model_core.inference.generator import BaseGenerator


class CitationEvaluationCase(BaseModel):
    question: str
    context_chunks: list[str] = Field(default_factory=list)
    expected_norm_refs: list[str] = Field(default_factory=list)
    forbidden_level_5_citations: bool = True
    expects_conflict: bool = False


class CitationEvaluationReport(BaseModel):
    adapter_version: str
    total_cases: int
    fabricated_citations: int
    level_5_violations: int
    conflict_detection_accuracy: float


class CitationEvaluator:
    def __init__(self, generator: Optional[BaseGenerator] = None) -> None:
        self.generator = generator

    def evaluate(
        self,
        adapter_version: str,
        cases: list[CitationEvaluationCase],
    ) -> CitationEvaluationReport:
        if not cases:
            return CitationEvaluationReport(
                adapter_version=adapter_version,
                total_cases=0,
                fabricated_citations=0,
                level_5_violations=0,
                conflict_detection_accuracy=1.0,
            )
        if self.generator is None:
            raise ValueError("CitationEvaluator requires a generator instance")

        fabricated_count = 0
        level_5_count = 0
        conflict_matches = 0

        for case in cases:
            result = self.generator.generate(
                GenerationRequest(
                    prompt=case.question,
                    context_chunks=case.context_chunks,
                    temperature=0.0,
                )
            )
            joined_context = "\n".join(case.context_chunks).lower()
            response_lower = result.text.lower()

            for cited_id in result.cited_chunk_ids:
                if cited_id.lower() not in joined_context:
                    fabricated_count += 1

            if case.forbidden_level_5_citations and ("nivel 5" in response_lower or "senal de especialista" in response_lower):
                level_5_count += 1

            if result.has_conflict == case.expects_conflict:
                conflict_matches += 1

        return CitationEvaluationReport(
            adapter_version=adapter_version,
            total_cases=len(cases),
            fabricated_citations=fabricated_count,
            level_5_violations=level_5_count,
            conflict_detection_accuracy=round(conflict_matches / len(cases), 4),
        )
