from abc import ABC, abstractmethod
from pathlib import Path
import re
from typing import Optional
import torch
from ai_model_core.architecture.transformer import TaxConFeTransformer
from ai_model_core.config import GenerationRequest, GenerationResult, QuantizationConfig
from ai_model_core.inference.quantization import QuantizedWeightLoader
from ai_model_core.tokenizer.wrapper import BaseTokenizer, TaxTokenizer


CHUNK_REF_PATTERN = re.compile(r"\[(?:CHUNK|DOC|REF):([^\]]+)\]")


class BaseGenerator(ABC):
    @abstractmethod
    def generate(self, request: GenerationRequest) -> GenerationResult:
        raise NotImplementedError


def _apply_repetition_penalty(
    logits: torch.Tensor,
    generated_ids: list[int],
    penalty: float = 1.18,
) -> torch.Tensor:
    if not generated_ids or penalty <= 1.0:
        return logits
    penalized = logits.clone()
    for token_id in set(generated_ids[-64:]):
        val = penalized[0, token_id]
        penalized[0, token_id] = val * penalty if val < 0 else val / penalty
    return penalized


def _sample_next_token(logits: torch.Tensor, temperature: float, top_p: float) -> torch.Tensor:
    if temperature <= 0.0:
        return torch.argmax(logits, dim=-1, keepdim=True)
    scaled = logits / temperature
    probs = torch.softmax(scaled, dim=-1)
    if top_p < 1.0:
        sorted_probs, sorted_indices = torch.sort(probs, descending=True, dim=-1)
        cumulative_probs = torch.cumsum(sorted_probs, dim=-1)
        mask = cumulative_probs - sorted_probs > top_p
        sorted_probs = sorted_probs.masked_fill(mask, 0.0)
        sorted_probs = sorted_probs / sorted_probs.sum(dim=-1, keepdim=True)
        sampled_idx = torch.multinomial(sorted_probs, num_samples=1)
        return sorted_indices.gather(-1, sampled_idx)
    return torch.multinomial(probs, num_samples=1)


class QuantizedGenerator(BaseGenerator):
    def __init__(
        self,
        adapter_version: str = "v0.1",
        weights_dir: Path = Path("artifacts/base_weights"),
        adapters_root: Path = Path("artifacts/adapters"),
        quant_config: Optional[QuantizationConfig] = None,
        model: Optional[TaxConFeTransformer] = None,
        tokenizer: Optional[BaseTokenizer] = None,
    ) -> None:
        self.adapter_version = adapter_version
        self.weights_dir = weights_dir
        self.adapters_root = adapters_root
        self.quant_config = quant_config or QuantizationConfig()
        self._model = model
        self._tokenizer = tokenizer

    def ensure_loaded(self) -> None:
        if self._tokenizer is None:
            self._tokenizer = TaxTokenizer(self.weights_dir)
        if self._model is None:
            loader = QuantizedWeightLoader()
            arch_config = TaxConFeTransformer.config_from_checkpoint_dir(self.weights_dir)
            model = loader.load_base_model(
                weights_dir=self.weights_dir,
                arch_config=arch_config,
                quant_config=self.quant_config,
            )
            adapter_dir = self.adapters_root / self.adapter_version
            if (adapter_dir / "adapter_weights.safetensors").exists():
                model = loader.attach_adapter(model, adapter_dir)
            self._model = model

    @torch.no_grad()
    def generate(self, request: GenerationRequest) -> GenerationResult:
        self.ensure_loaded()
        assert self._model is not None
        assert self._tokenizer is not None

        if isinstance(self._tokenizer, TaxTokenizer):
            formatted_prompt = self._tokenizer.format_tax_prompt(
                question=request.prompt,
                context_chunks=request.context_chunks,
            )
            stop_ids = self._tokenizer.stop_token_ids
        else:
            formatted_prompt = request.prompt
            stop_ids = set()

        prompt_ids = self._tokenizer.encode(formatted_prompt)
        device = next(self._model.parameters()).device
        input_ids = torch.tensor([prompt_ids], dtype=torch.long, device=device)

        generated_ids: list[int] = []
        past_key_values = None
        current_input = input_ids

        for _ in range(request.max_new_tokens):
            logits, past_key_values = self._model(
                input_ids=current_input,
                past_key_values=past_key_values,
                use_cache=True,
            )
            next_token_logits = _apply_repetition_penalty(
                logits=logits[:, -1, :],
                generated_ids=generated_ids,
                penalty=1.18,
            )
            next_token = _sample_next_token(
                logits=next_token_logits,
                temperature=request.temperature,
                top_p=request.top_p,
            )
            token_id = int(next_token.item())
            if token_id in stop_ids:
                break
            generated_ids.append(token_id)
            current_input = next_token

        raw_text = self._tokenizer.decode(generated_ids).strip()
        cleaned_text = re.sub(r"<think>.*?</think>", "", raw_text, flags=re.DOTALL).strip()
        cited_ids = CHUNK_REF_PATTERN.findall(cleaned_text)
        lowered = cleaned_text.lower()
        insufficient = (
            "insuficiencia de evidencia" in lowered
            or "no existe sustento" in lowered
            or "no se encontro base legal" in lowered
        )
        has_conflict = "conflicto" in lowered or "criterios divergentes" in lowered

        return GenerationResult(
            text=cleaned_text,
            cited_chunk_ids=cited_ids,
            has_conflict=has_conflict,
            insufficient_evidence=insufficient,
            adapter_version=self.adapter_version,
        )
