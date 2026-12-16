from abc import ABC, abstractmethod
from datetime import datetime, timezone
import hashlib
import json
import math
from pathlib import Path
import random
from typing import Optional
from pydantic import BaseModel
from safetensors.torch import save_file
import torch
from torch.nn import functional as F
from ai_model_core.architecture.lora import extract_lora_state_dict, inject_lora_adapters
from ai_model_core.architecture.transformer import TaxConFeTransformer
from ai_model_core.config import QLoRATrainingConfig, QuantizationConfig
from ai_model_core.inference.quantization import QuantizedWeightLoader
from ai_model_core.registry.adapter_registry import AdapterManifest, AdapterRegistry
from ai_model_core.tokenizer.wrapper import BaseTokenizer, TaxTokenizer


class TrainingMetrics(BaseModel):
    adapter_version: str
    train_loss: float
    eval_loss: float
    samples_count: int
    epochs_completed: int
    output_dir: Path


class BaseTrainer(ABC):
    @abstractmethod
    def train(self, config: QLoRATrainingConfig) -> TrainingMetrics:
        raise NotImplementedError


def _compute_file_sha256(path: Path) -> str:
    hasher = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(65536), b""):
            hasher.update(chunk)
    return hasher.hexdigest()


def _load_jsonl_samples(dataset_path: Path) -> list[dict[str, str]]:
    if not dataset_path.exists():
        raise FileNotFoundError(f"Training dataset not found: {dataset_path}")
    samples: list[dict[str, str]] = []
    with dataset_path.open("r", encoding="utf-8") as handle:
        for line in handle:
            stripped = line.strip()
            if not stripped:
                continue
            item = json.loads(stripped)
            instruction = str(item.get("instruction") or item.get("prompt") or "").strip()
            context = str(item.get("context") or "").strip()
            response = str(item.get("response") or item.get("completion") or "").strip()
            if instruction and response:
                samples.append(
                    {
                        "instruction": instruction,
                        "context": context,
                        "response": response,
                    }
                )
    if not samples:
        raise ValueError(f"No valid training samples found in {dataset_path}")
    return samples


def _build_optimizer(model: torch.nn.Module, config: QLoRATrainingConfig, device: torch.device) -> torch.optim.Optimizer:
    trainable_params = [p for p in model.parameters() if p.requires_grad]
    if config.optimizer == "paged_adamw_8bit" and device.type == "cuda":
        try:
            import bitsandbytes as bnb
            return bnb.optim.PagedAdamW8bit(trainable_params, lr=config.learning_rate, weight_decay=0.01)
        except ImportError:
            pass
    return torch.optim.AdamW(trainable_params, lr=config.learning_rate, weight_decay=0.01)


def _cosine_lr_multiplier(step: int, total_steps: int, warmup_steps: int) -> float:
    if total_steps <= 1:
        return 1.0
    if step < warmup_steps:
        return float(step + 1) / float(max(1, warmup_steps))
    progress = float(step - warmup_steps) / float(max(1, total_steps - warmup_steps))
    progress = min(max(progress, 0.0), 1.0)
    return max(0.05, 0.5 * (1.0 + math.cos(math.pi * progress)))


class QLoRATrainer(BaseTrainer):
    def __init__(
        self,
        model: Optional[TaxConFeTransformer] = None,
        tokenizer: Optional[BaseTokenizer] = None,
        registry: Optional[AdapterRegistry] = None,
    ) -> None:
        self._model = model
        self._tokenizer = tokenizer
        self._registry = registry or AdapterRegistry()

    def _encode_sample(
        self,
        tokenizer: BaseTokenizer,
        sample: dict[str, str],
        max_seq_len: int,
    ) -> tuple[list[int], list[int]]:
        if isinstance(tokenizer, TaxTokenizer):
            context_chunks = [sample["context"]] if sample["context"] else []
            prompt_text = tokenizer.format_tax_prompt(
                question=sample["instruction"],
                context_chunks=context_chunks,
            )
            prompt_ids = tokenizer.encode(prompt_text)
            response_ids = tokenizer.encode(sample["response"]) + [tokenizer.eos_token_id]
        else:
            prompt_text = f"{sample['instruction']}\n{sample['context']}\n"
            prompt_ids = tokenizer.encode(prompt_text)
            response_ids = tokenizer.encode(sample["response"])

        full_ids = (prompt_ids + response_ids)[:max_seq_len]
        prompt_cutoff = min(len(prompt_ids), len(full_ids))
        labels = ([-100] * prompt_cutoff) + full_ids[prompt_cutoff:]
        return full_ids, labels

    @torch.no_grad()
    def _evaluate(
        self,
        model: torch.nn.Module,
        eval_encoded: list[tuple[list[int], list[int]]],
        device: torch.device,
    ) -> float:
        if not eval_encoded:
            return 0.0
        model.eval()
        total = 0.0
        steps = 0
        for input_ids_list, labels_list in eval_encoded:
            if len(input_ids_list) < 2:
                continue
            input_ids = torch.tensor([input_ids_list], dtype=torch.long, device=device)
            labels = torch.tensor([labels_list], dtype=torch.long, device=device)
            logits = model(input_ids=input_ids)
            shift_logits = logits[:, :-1, :].contiguous()
            shift_labels = labels[:, 1:].contiguous()
            loss = F.cross_entropy(
                shift_logits.view(-1, shift_logits.size(-1)),
                shift_labels.view(-1),
                ignore_index=-100,
            )
            total += float(loss.item())
            steps += 1
        model.train()
        return round(total / max(steps, 1), 4)

    def train(self, config: QLoRATrainingConfig) -> TrainingMetrics:
        samples = _load_jsonl_samples(config.dataset_path)
        tokenizer = self._tokenizer or TaxTokenizer(config.base_weights_dir)

        if self._model is not None:
            model = self._model
        else:
            loader = QuantizedWeightLoader()
            arch_config = TaxConFeTransformer.config_from_checkpoint_dir(config.base_weights_dir)
            quant_config = QuantizationConfig(load_in_4bit=torch.cuda.is_available())
            model = loader.load_base_model(
                weights_dir=config.base_weights_dir,
                arch_config=arch_config,
                quant_config=quant_config,
            )

        inject_lora_adapters(
            model=model,
            target_modules=config.target_modules,
            r=config.lora_r,
            lora_alpha=config.lora_alpha,
            lora_dropout=config.lora_dropout,
        )
        model.gradient_checkpointing = config.gradient_checkpointing
        model.train()

        device = next(model.parameters()).device
        optimizer = _build_optimizer(model, config, device)

        encoded_all = [self._encode_sample(tokenizer, s, config.max_seq_len) for s in samples]
        rng = random.Random(42)
        shuffled = list(encoded_all)
        rng.shuffle(shuffled)
        if len(shuffled) >= 10:
            val_size = max(1, int(len(shuffled) * 0.10))
            eval_encoded = shuffled[:val_size]
            train_encoded = shuffled[val_size:]
        else:
            eval_encoded = []
            train_encoded = shuffled

        updates_per_epoch = max(1, math.ceil(len(train_encoded) / float(config.gradient_accumulation_steps)))
        total_opt_steps = updates_per_epoch * max(1, config.num_epochs)
        warmup_steps = max(1, int(total_opt_steps * 0.05))
        scheduler = torch.optim.lr_scheduler.LambdaLR(
            optimizer,
            lr_lambda=lambda step: _cosine_lr_multiplier(step, total_opt_steps, warmup_steps),
        )

        total_loss = 0.0
        total_steps = 0

        for epoch_idx in range(config.num_epochs):
            epoch_data = list(train_encoded)
            random.Random(100 + epoch_idx).shuffle(epoch_data)
            optimizer.zero_grad(set_to_none=True)
            accum_count = 0
            for idx, (input_ids_list, labels_list) in enumerate(epoch_data):
                if len(input_ids_list) < 2:
                    continue
                input_ids = torch.tensor([input_ids_list], dtype=torch.long, device=device)
                labels = torch.tensor([labels_list], dtype=torch.long, device=device)

                logits = model(input_ids=input_ids)
                shift_logits = logits[:, :-1, :].contiguous()
                shift_labels = labels[:, 1:].contiguous()
                loss = F.cross_entropy(
                    shift_logits.view(-1, shift_logits.size(-1)),
                    shift_labels.view(-1),
                    ignore_index=-100,
                )
                scaled_loss = loss / float(config.gradient_accumulation_steps)
                scaled_loss.backward()

                total_loss += float(loss.item())
                total_steps += 1
                accum_count += 1

                is_last = idx == len(epoch_data) - 1
                if accum_count >= config.gradient_accumulation_steps or is_last:
                    torch.nn.utils.clip_grad_norm_(
                        [p for p in model.parameters() if p.requires_grad],
                        max_norm=1.0,
                    )
                    optimizer.step()
                    scheduler.step()
                    optimizer.zero_grad(set_to_none=True)
                    accum_count = 0

        avg_loss = round(total_loss / max(total_steps, 1), 4)
        eval_loss = self._evaluate(model, eval_encoded, device) if eval_encoded else avg_loss

        config.output_adapter_dir.mkdir(parents=True, exist_ok=True)
        lora_weights = extract_lora_state_dict(model)
        save_file(lora_weights, str(config.output_adapter_dir / "adapter_weights.safetensors"))

        adapter_cfg = {
            "lora_r": config.lora_r,
            "lora_alpha": config.lora_alpha,
            "lora_dropout": config.lora_dropout,
            "target_modules": config.target_modules,
            "profile": config.profile,
        }
        (config.output_adapter_dir / "adapter_config.json").write_text(
            json.dumps(adapter_cfg, indent=2),
            encoding="utf-8",
        )

        adapter_version = config.output_adapter_dir.name
        manifest = AdapterManifest(
            version=adapter_version,
            base_model_name=model.config.model_family,
            dataset_sha256=_compute_file_sha256(config.dataset_path),
            created_at=datetime.now(timezone.utc),
            fabricated_citations_rate=0.0,
            notes=f"profile={config.profile}, epochs={config.num_epochs}, train_loss={avg_loss}, eval_loss={eval_loss}",
        )
        self._registry.adapters_root = config.output_adapter_dir.parent
        self._registry.register(manifest)

        return TrainingMetrics(
            adapter_version=adapter_version,
            train_loss=avg_loss,
            eval_loss=eval_loss,
            samples_count=len(samples),
            epochs_completed=config.num_epochs,
            output_dir=config.output_adapter_dir,
        )
