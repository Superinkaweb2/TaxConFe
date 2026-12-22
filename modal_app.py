import os
from pathlib import Path
import sys
import modal


APP_NAME = "tax-con-fe"
ARTIFACTS_MOUNT = "/vol/artifacts"

artifacts_volume = modal.Volume.from_name("tax-con-fe-artifacts", create_if_missing=True)


def _load_env_secret() -> modal.Secret:
    values: dict[str, str] = {}
    if modal.is_local():
        env_path = Path(__file__).resolve().parent / ".env"
        if env_path.exists():
            allowed_keys = {
                "SUPABASE_REST_URL",
                "SUPABASE_API_KEY",
                "ACTIVE_ADAPTER_VERSION",
                "JWT_SECRET_KEY",
            }
            for raw_line in env_path.read_text(encoding="utf-8").splitlines():
                line = raw_line.strip()
                if not line or "=" not in line:
                    continue
                key, val = line.split("=", 1)
                key = key.strip()
                val = val.strip()
                if key in allowed_keys and val:
                    values[key] = val
    return modal.Secret.from_dict(values)


env_secrets = [_load_env_secret()]

cpu_image = (
    modal.Image.debian_slim(python_version="3.12")
    .pip_install(
        "fastapi>=0.115.0",
        "uvicorn[standard]>=0.32.0",
        "pydantic>=2.10.0",
        "pydantic-settings>=2.7.0",
        "python-multipart>=0.0.19",
        "pyjwt>=2.10.0",
        "passlib[bcrypt]>=1.7.4",
        "pyotp>=2.9.0",
        "requests>=2.32.3",
        "beautifulsoup4>=4.12.3",
        "lxml>=5.3.0",
        "pypdf>=5.1.0",
        "openpyxl>=3.1.5",
        "python-dotenv>=1.0.1",
        "httpx>=0.28.0",
        "fastembed>=0.4.2",
    )
    .env(
        {
            "INFERENCE_BACKEND": "modal",
            "MODAL_APP_NAME": APP_NAME,
            "DATA_DATASETS_DIR": f"{ARTIFACTS_MOUNT}/datasets",
            "CORS_ORIGINS": "*",
            "ENABLE_VECTOR_EMBEDDINGS": "true",
        }
    )
    .add_local_dir("ai_model_core", remote_path="/root/ai_model_core")
    .add_local_dir("data_pipeline", remote_path="/root/data_pipeline")
    .add_local_dir("backend", remote_path="/root/backend")
    .add_local_dir("tax_engine", remote_path="/root/tax_engine")
)

gpu_image = (
    modal.Image.debian_slim(python_version="3.12")
    .pip_install(
        "torch>=2.4.0",
        extra_index_url="https://download.pytorch.org/whl/cu124",
    )
    .pip_install(
        "bitsandbytes>=0.45.0",
        "safetensors>=0.4.5",
        "huggingface-hub>=0.27.0",
        "tokenizers>=0.21.0",
        "pydantic>=2.10.0",
        "pydantic-settings>=2.7.0",
        "httpx>=0.28.0",
    )
    .env(
        {
            "BASE_WEIGHTS_DIR": f"{ARTIFACTS_MOUNT}/base_weights",
            "ADAPTERS_DIR": f"{ARTIFACTS_MOUNT}/adapters",
            "DATA_DATASETS_DIR": f"{ARTIFACTS_MOUNT}/datasets",
        }
    )
    .add_local_dir("ai_model_core", remote_path="/root/ai_model_core")
    .add_local_dir("data_pipeline", remote_path="/root/data_pipeline")
    .add_local_dir("backend", remote_path="/root/backend")
)

app = modal.App(name=APP_NAME)


@app.function(
    image=gpu_image,
    volumes={ARTIFACTS_MOUNT: artifacts_volume},
    timeout=1800,
)
def download_base_weights(
    repo_id: str = "Qwen/Qwen3-14B",
    subdir: str = "base_weights_14b",
) -> str:
    from huggingface_hub import snapshot_download

    target_dir = Path(ARTIFACTS_MOUNT) / subdir
    target_dir.mkdir(parents=True, exist_ok=True)
    local_path = snapshot_download(
        repo_id=repo_id,
        local_dir=str(target_dir),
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
    artifacts_volume.commit()
    return local_path


def _resolve_model_paths() -> tuple[Path, Path]:
    weights_14b = Path(ARTIFACTS_MOUNT) / "base_weights_14b"
    if (weights_14b / "config.json").exists():
        return weights_14b, Path(ARTIFACTS_MOUNT) / "adapters_14b"
    weights_4b = Path(ARTIFACTS_MOUNT) / "base_weights_4b"
    if (weights_4b / "config.json").exists():
        return weights_4b, Path(ARTIFACTS_MOUNT) / "adapters_4b"
    return Path(ARTIFACTS_MOUNT) / "base_weights", Path(ARTIFACTS_MOUNT) / "adapters"


@app.cls(
    image=gpu_image,
    gpu="L4",
    volumes={ARTIFACTS_MOUNT: artifacts_volume},
    secrets=env_secrets,
    scaledown_window=300,
    max_containers=1,
    timeout=240,
)
class TaxInferenceWorker:
    @modal.enter()
    def load_model(self) -> None:
        if "/root" not in sys.path:
            sys.path.insert(0, "/root")
        os.chdir("/root")
        from ai_model_core.config import QuantizationConfig
        from ai_model_core.inference.generator import QuantizedGenerator

        weights_dir, adapters_root = _resolve_model_paths()
        adapter_version = os.getenv("ACTIVE_ADAPTER_VERSION", "v0.5")
        self.generator = QuantizedGenerator(
            adapter_version=adapter_version,
            weights_dir=weights_dir,
            adapters_root=adapters_root,
            quant_config=QuantizationConfig(load_in_4bit=True),
        )
        self.generator.ensure_loaded()

    @modal.method()
    def ping(self) -> bool:
        return True

    @modal.method()
    def generate(self, payload: dict) -> dict:
        from ai_model_core.config import GenerationRequest

        req = GenerationRequest.model_validate(payload)
        result = self.generator.generate(req)
        return result.model_dump(mode="json")


@app.function(
    image=gpu_image,
    gpu="L4",
    volumes={ARTIFACTS_MOUNT: artifacts_volume},
    secrets=env_secrets,
    timeout=2400,
)
def train_adapter(batch_version: str = "v0.5", epochs: int = 2, volume_dataset: str = "") -> dict:
    if "/root" not in sys.path:
        sys.path.insert(0, "/root")
    os.chdir("/root")
    from ai_model_core.config import QLoRATrainingConfig
    from ai_model_core.training.qlora_trainer import QLoRATrainer

    weights_dir, adapters_root = _resolve_model_paths()
    if volume_dataset:
        dataset_path = Path(ARTIFACTS_MOUNT) / volume_dataset.lstrip("/")
        if not dataset_path.exists():
            raise FileNotFoundError(f"Dataset no encontrado en volumen: {dataset_path}")
    else:
        from backend.services.curation_service import CurationService

        dataset_path = Path(CurationService().export_approved_jsonl(batch_version))
    config = QLoRATrainingConfig(
        profile="colab_t4",
        base_weights_dir=weights_dir,
        output_adapter_dir=adapters_root / batch_version,
        dataset_path=dataset_path,
        lora_r=16,
        lora_alpha=32,
        max_seq_len=2048,
        per_device_batch_size=2,
        num_epochs=epochs,
    )
    metrics = QLoRATrainer().train(config)
    artifacts_volume.commit()
    return metrics.model_dump(mode="json")


@app.function(
    image=cpu_image,
    volumes={ARTIFACTS_MOUNT: artifacts_volume},
    secrets=env_secrets,
    timeout=900,
)
def backfill_embeddings_remote(batch_size: int = 32, max_rows: int = 4000) -> dict:
    if "/root" not in sys.path:
        sys.path.insert(0, "/root")
    os.chdir("/root")
    from backend.db.supabase_client import SupabaseRestClient
    from backend.services.embedding_service import EmbeddingService, format_pgvector_literal

    client = SupabaseRestClient()
    embedder = EmbeddingService()
    doc_rows = client.select(
        "normative_documents",
        params={"select": "id,norm_number,title", "limit": "500"},
    )
    docs_by_id = {str(row["id"]): row for row in doc_rows}

    total_updated = 0
    total_failed = 0
    offset = 0

    while total_updated + total_failed < max_rows:
        rows = client.select(
            "normative_chunks",
            params={
                "select": "id,document_id,article_ref,content",
                "embedding": "is.null",
                "limit": str(batch_size),
                "offset": str(offset),
            },
        )
        if not rows:
            break

        passages = []
        for row in rows:
            doc = docs_by_id.get(str(row["document_id"]), {})
            header = f"{doc.get('norm_number', '')} {doc.get('title', '')} {row.get('article_ref') or ''}".strip()
            passages.append(f"{header}\n{row['content']}")

        vectors = embedder.embed_passages(passages)
        if not vectors:
            raise RuntimeError(f"No se pudo inicializar fastembed: {embedder.last_error}")

        for row, vec in zip(rows, vectors):
            try:
                client.update(
                    "normative_chunks",
                    match_params={"id": f"eq.{row['id']}"},
                    payload={"embedding": format_pgvector_literal(vec)},
                )
                total_updated += 1
            except Exception:
                total_failed += 1
                offset += 1

    return {"updated": total_updated, "failed": total_failed}


@app.function(
    image=cpu_image,
    volumes={ARTIFACTS_MOUNT: artifacts_volume},
    secrets=env_secrets,
    schedule=modal.Cron("0 12 * * *"),
    timeout=600,
)
def daily_official_sync() -> dict:
    if "/root" not in sys.path:
        sys.path.insert(0, "/root")
    os.chdir("/root")
    from data_pipeline.scrapers.sync_runner import sync_official_sources_to_supabase

    report = sync_official_sources_to_supabase(
        sources=["sunat", "sbs", "el_peruano", "tribunal_fiscal_mef"],
        max_per_source=3,
    )
    return report.model_dump(mode="json")


@app.function(
    image=cpu_image,
    volumes={ARTIFACTS_MOUNT: artifacts_volume},
    secrets=env_secrets,
    scaledown_window=60,
    max_containers=2,
    timeout=180,
)
@modal.asgi_app()
def fastapi_app():
    if "/root" not in sys.path:
        sys.path.insert(0, "/root")
    os.chdir("/root")
    from backend.main import app as web_app

    return web_app
