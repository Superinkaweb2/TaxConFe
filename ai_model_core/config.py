from pathlib import Path
from typing import Literal
from pydantic import BaseModel, Field


class ModelArchitectureConfig(BaseModel):
    model_family: Literal["qwen3-1.7b", "qwen3-4b"] = "qwen3-1.7b"
    vocab_size: int = 151936
    hidden_size: int = 2048
    intermediate_size: int = 6144
    num_hidden_layers: int = 28
    num_attention_heads: int = 16
    num_key_value_heads: int = 8
    head_dim: int = 128
    max_position_embeddings: int = 32768
    rms_norm_eps: float = 1e-6
    rope_theta: float = 1000000.0
    tie_word_embeddings: bool = True


class QuantizationConfig(BaseModel):
    load_in_4bit: bool = True
    bnb_4bit_quant_type: Literal["nf4", "fp4"] = "nf4"
    bnb_4bit_use_double_quant: bool = True
    compute_dtype: Literal["float16", "bfloat16"] = "float16"


class QLoRATrainingConfig(BaseModel):
    profile: Literal["local_6gb", "colab_t4"] = "local_6gb"
    base_weights_dir: Path = Path("artifacts/base_weights")
    output_adapter_dir: Path = Path("artifacts/adapters/v0.1")
    dataset_path: Path = Path("data/datasets/train_v0.1.jsonl")
    lora_r: int = 8
    lora_alpha: int = 16
    lora_dropout: float = 0.05
    target_modules: list[str] = Field(
        default_factory=lambda: [
            "q_proj",
            "k_proj",
            "v_proj",
            "o_proj",
            "gate_proj",
            "up_proj",
            "down_proj",
        ]
    )
    max_seq_len: int = 1024
    per_device_batch_size: int = 1
    gradient_accumulation_steps: int = 8
    learning_rate: float = 2e-4
    num_epochs: int = 3
    gradient_checkpointing: bool = True
    optimizer: str = "paged_adamw_8bit"


class GenerationRequest(BaseModel):
    prompt: str
    context_chunks: list[str] = Field(default_factory=list)
    max_new_tokens: int = 512
    temperature: float = 0.1
    top_p: float = 0.9


class GenerationResult(BaseModel):
    text: str
    cited_chunk_ids: list[str] = Field(default_factory=list)
    has_conflict: bool = False
    insufficient_evidence: bool = False
    adapter_version: str = "v0.1"
