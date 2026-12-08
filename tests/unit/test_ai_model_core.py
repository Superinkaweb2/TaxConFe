import json
from pathlib import Path
import torch
from ai_model_core.architecture.lora import (
    extract_lora_state_dict,
    inject_lora_adapters,
    load_lora_state_dict,
)
from ai_model_core.architecture.transformer import TaxConFeTransformer
from ai_model_core.config import (
    GenerationRequest,
    ModelArchitectureConfig,
    QLoRATrainingConfig,
)
from ai_model_core.evaluation.citation_eval import CitationEvaluationCase, CitationEvaluator
from ai_model_core.inference.generator import QuantizedGenerator
from ai_model_core.registry.adapter_registry import AdapterRegistry
from ai_model_core.tokenizer.wrapper import BaseTokenizer
from ai_model_core.training.qlora_trainer import QLoRATrainer


class TinyWhitespaceTokenizer(BaseTokenizer):
    def encode(self, text: str) -> list[int]:
        tokens = [((ord(ch) % 60) + 1) for ch in text[:32]]
        return tokens or [1]

    def decode(self, token_ids: list[int]) -> str:
        return " ".join(str(t) for t in token_ids)


def _tiny_config() -> ModelArchitectureConfig:
    return ModelArchitectureConfig(
        vocab_size=64,
        hidden_size=32,
        intermediate_size=64,
        num_hidden_layers=2,
        num_attention_heads=4,
        num_key_value_heads=2,
        head_dim=8,
        max_position_embeddings=64,
    )


def test_default_model_architecture_config() -> None:
    config = ModelArchitectureConfig()
    assert config.model_family == "qwen3-1.7b"
    assert config.num_hidden_layers > 0


def test_default_qlora_training_config() -> None:
    config = QLoRATrainingConfig()
    assert config.profile == "local_6gb"
    assert config.gradient_checkpointing is True


def test_transformer_forward_and_kv_cache() -> None:
    torch.manual_seed(42)
    model = TaxConFeTransformer(_tiny_config())
    model.eval()
    input_ids = torch.randint(0, 64, (1, 6))
    full_logits = model(input_ids=input_ids)
    assert full_logits.shape == (1, 6, 64)

    prefix_logits, cache = model(input_ids=input_ids[:, :5], use_cache=True)
    step_logits, _ = model(input_ids=input_ids[:, 5:], past_key_values=cache, use_cache=True)
    assert prefix_logits.shape == (1, 5, 64)
    assert step_logits.shape == (1, 1, 64)
    assert torch.allclose(full_logits[:, -1, :], step_logits[:, -1, :], atol=1e-4)


def test_lora_injection_and_checkpoint_roundtrip() -> None:
    model = TaxConFeTransformer(_tiny_config())
    inject_lora_adapters(model, target_modules=["q_proj", "v_proj"], r=4, lora_alpha=8)
    trainable = [n for n, p in model.named_parameters() if p.requires_grad]
    assert len(trainable) > 0
    assert all("lora_a" in n or "lora_b" in n for n in trainable)

    saved = extract_lora_state_dict(model)
    assert len(saved) == len(trainable)
    load_lora_state_dict(model, saved)


def test_generator_and_qlora_trainer_end_to_end(tmp_path: Path) -> None:
    torch.manual_seed(7)
    dataset_path = tmp_path / "mini.jsonl"
    sample = {
        "instruction": "Tasa IGV Peru",
        "context": "[CHUNK:IGV-17] Tasa 18%",
        "response": "18% [CHUNK:IGV-17]",
    }
    dataset_path.write_text(json.dumps(sample) + "\n", encoding="utf-8")

    model = TaxConFeTransformer(_tiny_config())
    tokenizer = TinyWhitespaceTokenizer()
    registry = AdapterRegistry(adapters_root=tmp_path / "adapters")
    trainer = QLoRATrainer(model=model, tokenizer=tokenizer, registry=registry)
    train_cfg = QLoRATrainingConfig(
        dataset_path=dataset_path,
        output_adapter_dir=tmp_path / "adapters" / "v0.1",
        lora_r=4,
        lora_alpha=8,
        max_seq_len=32,
        num_epochs=1,
        gradient_checkpointing=False,
        optimizer="adamw",
    )
    metrics = trainer.train(train_cfg)
    assert metrics.adapter_version == "v0.1"
    assert (train_cfg.output_adapter_dir / "adapter_weights.safetensors").exists()
    assert (train_cfg.output_adapter_dir / "adapter_config.json").exists()
    assert len(registry.list_versions()) == 1

    generator = QuantizedGenerator(adapter_version="v0.1", model=model, tokenizer=tokenizer)
    result = generator.generate(
        GenerationRequest(prompt="Tasa IGV", context_chunks=["[CHUNK:IGV-17]"], max_new_tokens=4, temperature=0.0)
    )
    assert len(result.text) > 0

    evaluator = CitationEvaluator(generator=generator)
    report = evaluator.evaluate(
        adapter_version="v0.1",
        cases=[CitationEvaluationCase(question="Tasa IGV", context_chunks=["[CHUNK:IGV-17]"])],
    )
    assert report.total_cases == 1
    assert report.fabricated_citations == 0
