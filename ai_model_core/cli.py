import argparse
import json
from pathlib import Path
import torch
from ai_model_core.architecture.lora import inject_lora_adapters
from ai_model_core.architecture.transformer import TaxConFeTransformer
from ai_model_core.config import (
    GenerationRequest,
    ModelArchitectureConfig,
    QLoRATrainingConfig,
    QuantizationConfig,
)
from ai_model_core.inference.generator import QuantizedGenerator
from ai_model_core.training.qlora_trainer import QLoRATrainer


def _cmd_verify() -> None:
    cuda_available = torch.cuda.is_available()
    device = torch.device("cuda" if cuda_available else "cpu")
    gpu_info = {}
    if cuda_available:
        props = torch.cuda.get_device_properties(0)
        gpu_info = {
            "gpu_name": props.name,
            "total_vram_gb": round(props.total_memory / (1024**3), 2),
        }

    tiny_cfg = ModelArchitectureConfig(
        vocab_size=256,
        hidden_size=64,
        intermediate_size=128,
        num_hidden_layers=2,
        num_attention_heads=4,
        num_key_value_heads=2,
        head_dim=16,
        max_position_embeddings=128,
    )
    model = TaxConFeTransformer(tiny_cfg).to(device)
    inject_lora_adapters(model, target_modules=["q_proj", "v_proj"], r=4, lora_alpha=8)
    sample_ids = torch.randint(0, tiny_cfg.vocab_size, (1, 8), device=device)
    logits, cache = model(sample_ids, use_cache=True)
    next_logits, _ = model(sample_ids[:, -1:], past_key_values=cache, use_cache=True)

    report = {
        "status": "ok",
        "device": str(device),
        "cuda_available": cuda_available,
        "gpu": gpu_info,
        "logits_shape": list(logits.shape),
        "cached_step_shape": list(next_logits.shape),
        "trainable_params": sum(p.numel() for p in model.parameters() if p.requires_grad),
        "total_params": sum(p.numel() for p in model.parameters()),
    }
    print(json.dumps(report, indent=2, ensure_ascii=False))


def _cmd_download_base(repo_id: str, output_dir: Path) -> None:
    from huggingface_hub import snapshot_download

    output_dir.mkdir(parents=True, exist_ok=True)
    local_path = snapshot_download(
        repo_id=repo_id,
        local_dir=str(output_dir),
        allow_patterns=[
            "config.json",
            "tokenizer.json",
            "tokenizer_config.json",
            "vocab.json",
            "merges.txt",
            "*.safetensors",
            "model.safetensors.index.json",
            "LICENSE",
        ],
    )
    print(json.dumps({"status": "downloaded", "repo_id": repo_id, "local_dir": local_path}, indent=2))


def _cmd_chat(
    prompt: str,
    weights_dir: Path,
    adapter_version: str,
    context_chunks: list[str],
    max_new_tokens: int,
    temperature: float,
) -> None:
    generator = QuantizedGenerator(
        adapter_version=adapter_version,
        weights_dir=weights_dir,
        quant_config=QuantizationConfig(load_in_4bit=torch.cuda.is_available()),
    )
    result = generator.generate(
        GenerationRequest(
            prompt=prompt,
            context_chunks=context_chunks,
            max_new_tokens=max_new_tokens,
            temperature=temperature,
        )
    )
    print(result.model_dump_json(indent=2))


def _cmd_train(
    dataset_path: Path,
    weights_dir: Path,
    adapter_version: str,
    profile: str,
    epochs: int,
) -> None:
    config = QLoRATrainingConfig(
        profile="colab_t4" if profile == "colab_t4" else "local_6gb",
        base_weights_dir=weights_dir,
        output_adapter_dir=Path("artifacts/adapters") / adapter_version,
        dataset_path=dataset_path,
        lora_r=16 if profile == "colab_t4" else 8,
        lora_alpha=32 if profile == "colab_t4" else 16,
        max_seq_len=2048 if profile == "colab_t4" else 1024,
        per_device_batch_size=2 if profile == "colab_t4" else 1,
        num_epochs=epochs,
    )
    trainer = QLoRATrainer()
    metrics = trainer.train(config)
    print(metrics.model_dump_json(indent=2))


def main() -> None:
    parser = argparse.ArgumentParser(prog="tax_con_fe.ai_model_core")
    subparsers = parser.add_subparsers(dest="command", required=True)

    subparsers.add_parser("verify")

    dl_parser = subparsers.add_parser("download-base")
    dl_parser.add_argument("--repo", default="Qwen/Qwen3-1.7B")
    dl_parser.add_argument("--output-dir", type=Path, default=Path("artifacts/base_weights"))

    chat_parser = subparsers.add_parser("chat")
    chat_parser.add_argument("--prompt", required=True)
    chat_parser.add_argument("--weights-dir", type=Path, default=Path("artifacts/base_weights"))
    chat_parser.add_argument("--adapter", default="v0.1")
    chat_parser.add_argument("--context", action="append", default=[])
    chat_parser.add_argument("--max-new-tokens", type=int, default=256)
    chat_parser.add_argument("--temperature", type=float, default=0.1)

    train_parser = subparsers.add_parser("train")
    train_parser.add_argument("--dataset", type=Path, default=Path("data/datasets/sample_peru_tax.jsonl"))
    train_parser.add_argument("--weights-dir", type=Path, default=Path("artifacts/base_weights"))
    train_parser.add_argument("--version", default="v0.1")
    train_parser.add_argument("--profile", choices=["local_6gb", "colab_t4"], default="local_6gb")
    train_parser.add_argument("--epochs", type=int, default=1)

    args = parser.parse_args()
    if args.command == "verify":
        _cmd_verify()
    elif args.command == "download-base":
        _cmd_download_base(repo_id=args.repo, output_dir=args.output_dir)
    elif args.command == "chat":
        _cmd_chat(
            prompt=args.prompt,
            weights_dir=args.weights_dir,
            adapter_version=args.adapter,
            context_chunks=args.context,
            max_new_tokens=args.max_new_tokens,
            temperature=args.temperature,
        )
    elif args.command == "train":
        _cmd_train(
            dataset_path=args.dataset,
            weights_dir=args.weights_dir,
            adapter_version=args.version,
            profile=args.profile,
            epochs=args.epochs,
        )


if __name__ == "__main__":
    main()
