from abc import ABC, abstractmethod
import json
from pathlib import Path
from typing import Optional
from safetensors import safe_open
from safetensors.torch import load_file
import torch
from torch import nn
from ai_model_core.architecture.lora import inject_lora_adapters, load_lora_state_dict
from ai_model_core.architecture.transformer import TaxConFeTransformer
from ai_model_core.config import ModelArchitectureConfig, QuantizationConfig


QUANTIZABLE_LINEAR_NAMES = {
    "q_proj",
    "k_proj",
    "v_proj",
    "o_proj",
    "gate_proj",
    "up_proj",
    "down_proj",
}


class BaseWeightLoader(ABC):
    @abstractmethod
    def load_base_model(
        self,
        weights_dir: Path,
        arch_config: ModelArchitectureConfig,
        quant_config: QuantizationConfig,
    ) -> TaxConFeTransformer:
        raise NotImplementedError

    @abstractmethod
    def attach_adapter(
        self,
        model: TaxConFeTransformer,
        adapter_dir: Path,
    ) -> TaxConFeTransformer:
        raise NotImplementedError


def _resolve_compute_dtype(quant_config: QuantizationConfig, device: torch.device) -> torch.dtype:
    if device.type != "cuda":
        return torch.float32
    if quant_config.compute_dtype == "bfloat16" and torch.cuda.is_bf16_supported():
        return torch.bfloat16
    return torch.float16


def _collect_safetensor_files(weights_dir: Path) -> list[Path]:
    index_path = weights_dir / "model.safetensors.index.json"
    if index_path.exists():
        index_data = json.loads(index_path.read_text(encoding="utf-8"))
        weight_map = index_data.get("weight_map", {})
        shard_names = sorted(set(weight_map.values()))
        return [weights_dir / name for name in shard_names]
    single_file = weights_dir / "model.safetensors"
    if single_file.exists():
        return [single_file]
    candidates = sorted(weights_dir.glob("*.safetensors"))
    if not candidates:
        raise FileNotFoundError(f"No .safetensors files found in {weights_dir}")
    return candidates


def _normalize_weight_key(raw_key: str) -> str:
    if raw_key.startswith("model."):
        return raw_key[len("model.") :]
    return raw_key


def _set_nested_module(root: nn.Module, dotted_path: str, new_module: nn.Module) -> None:
    parts = dotted_path.split(".")
    parent = root
    for part in parts[:-1]:
        parent = getattr(parent, part)
    setattr(parent, parts[-1], new_module)


def _get_nested_module(root: nn.Module, dotted_path: str) -> nn.Module:
    current = root
    for part in dotted_path.split("."):
        current = getattr(current, part)
    return current


class QuantizedWeightLoader(BaseWeightLoader):
    def _can_use_bnb_4bit(self, quant_config: QuantizationConfig, device: torch.device) -> bool:
        if not quant_config.load_in_4bit or device.type != "cuda":
            return False
        try:
            import bitsandbytes as bnb
            return hasattr(bnb.nn, "Linear4bit")
        except ImportError:
            return False

    def load_base_model(
        self,
        weights_dir: Path,
        arch_config: Optional[ModelArchitectureConfig] = None,
        quant_config: Optional[QuantizationConfig] = None,
    ) -> TaxConFeTransformer:
        resolved_arch = arch_config or TaxConFeTransformer.config_from_checkpoint_dir(weights_dir)
        resolved_quant = quant_config or QuantizationConfig()
        device = torch.device("cuda" if torch.cuda.is_available() else "cpu")
        compute_dtype = _resolve_compute_dtype(resolved_quant, device)
        use_4bit = self._can_use_bnb_4bit(resolved_quant, device)

        with torch.device("meta"):
            model = TaxConFeTransformer(resolved_arch)

        shard_files = _collect_safetensor_files(weights_dir)
        bnb_module = None
        if use_4bit:
            import bitsandbytes as bnb
            bnb_module = bnb

        loaded_keys: set[str] = set()
        for shard_path in shard_files:
            with safe_open(str(shard_path), framework="pt", device="cpu") as handle:
                for raw_key in handle.keys():
                    norm_key = _normalize_weight_key(raw_key)
                    if not norm_key.endswith(".weight"):
                        continue
                    module_path = norm_key[: -len(".weight")]
                    leaf_name = module_path.split(".")[-1]
                    tensor = handle.get_tensor(raw_key)
                    if use_4bit and bnb_module is not None and leaf_name in QUANTIZABLE_LINEAR_NAMES:
                        old_linear = _get_nested_module(model, module_path)
                        linear_4bit = bnb_module.nn.Linear4bit(
                            old_linear.in_features,
                            old_linear.out_features,
                            bias=False,
                            compute_dtype=compute_dtype,
                            compress_statistics=resolved_quant.bnb_4bit_use_double_quant,
                            quant_type=resolved_quant.bnb_4bit_quant_type,
                        )
                        linear_4bit.weight = bnb_module.nn.Params4bit(
                            tensor.to(dtype=compute_dtype).contiguous(),
                            requires_grad=False,
                            compress_statistics=resolved_quant.bnb_4bit_use_double_quant,
                            quant_type=resolved_quant.bnb_4bit_quant_type,
                        )
                        linear_4bit = linear_4bit.to(device)
                        _set_nested_module(model, module_path, linear_4bit)
                        loaded_keys.add(norm_key)
                    else:
                        try:
                            target_module = _get_nested_module(model, module_path)
                        except AttributeError:
                            continue
                        param = nn.Parameter(tensor.to(device=device, dtype=compute_dtype), requires_grad=False)
                        target_module.weight = param
                        loaded_keys.add(norm_key)

        if resolved_arch.tie_word_embeddings and "lm_head.weight" not in loaded_keys:
            model.lm_head.weight = model.embed_tokens.weight

        model.rotary_emb = model.rotary_emb.to_empty(device=device)
        inv_freq = 1.0 / (
            resolved_arch.rope_theta
            ** (torch.arange(0, resolved_arch.head_dim, 2, dtype=torch.float32, device=device) / resolved_arch.head_dim)
        )
        model.rotary_emb.register_buffer("inv_freq", inv_freq, persistent=False)
        model.eval()
        return model

    def attach_adapter(
        self,
        model: TaxConFeTransformer,
        adapter_dir: Path,
    ) -> TaxConFeTransformer:
        config_path = adapter_dir / "adapter_config.json"
        weights_path = adapter_dir / "adapter_weights.safetensors"
        if not config_path.exists() or not weights_path.exists():
            raise FileNotFoundError(f"Incomplete adapter artifacts in {adapter_dir}")
        adapter_cfg = json.loads(config_path.read_text(encoding="utf-8"))
        inject_lora_adapters(
            model=model,
            target_modules=adapter_cfg["target_modules"],
            r=int(adapter_cfg["lora_r"]),
            lora_alpha=int(adapter_cfg["lora_alpha"]),
            lora_dropout=float(adapter_cfg.get("lora_dropout", 0.0)),
        )
        lora_state = load_file(str(weights_path))
        load_lora_state_dict(model, lora_state)
        model.eval()
        return model

    def verify_vram_budget(self, max_vram_gb: float = 6.0) -> Optional[float]:
        if not torch.cuda.is_available():
            return None
        allocated_gb = torch.cuda.memory_allocated() / (1024**3)
        if allocated_gb > max_vram_gb:
            raise RuntimeError(f"VRAM budget exceeded: {allocated_gb:.2f} GB > {max_vram_gb:.2f} GB")
        return round(allocated_gb, 3)
