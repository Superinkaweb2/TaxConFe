from functools import lru_cache
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    app_name: str = "tax_con_fe"
    app_env: str = "development"
    app_host: str = "0.0.0.0"
    app_port: int = 8000
    cors_origins: str = "http://localhost:5173"
    database_url: str = "postgresql+psycopg://postgres:postgres@localhost:5432/tax_con_fe"
    supabase_rest_url: str = ""
    supabase_api_key: str = ""
    pgvector_embedding_dim: int = 1024
    jwt_secret_key: str = "replace_with_secure_random_secret"
    jwt_algorithm: str = "HS256"
    jwt_expire_minutes: int = 60
    mfa_required: bool = True
    base_model_name: str = "Qwen/Qwen3-1.7B"
    base_weights_dir: str = "./artifacts/base_weights"
    adapters_dir: str = "./artifacts/adapters"
    active_adapter_version: str = "v0.1"
    embedding_model_name: str = "BAAI/bge-m3"
    enable_vector_embeddings: bool = False
    quantization_bits: int = 4
    max_vram_gb: int = 6
    data_datasets_dir: str = "./data/datasets"


@lru_cache
def get_settings() -> Settings:
    return Settings()
