from datetime import datetime
import json
from pathlib import Path
from typing import Optional
from pydantic import BaseModel


class AdapterManifest(BaseModel):
    version: str
    base_model_name: str
    dataset_sha256: str
    created_at: datetime
    fabricated_citations_rate: float = 0.0
    notes: Optional[str] = None


class AdapterRegistry:
    def __init__(self, adapters_root: Path = Path("artifacts/adapters")) -> None:
        self.adapters_root = adapters_root

    def register(self, manifest: AdapterManifest) -> Path:
        version_dir = self.adapters_root / manifest.version
        version_dir.mkdir(parents=True, exist_ok=True)
        manifest_path = version_dir / "manifest.json"
        manifest_path.write_text(manifest.model_dump_json(indent=2), encoding="utf-8")
        return manifest_path

    def list_versions(self) -> list[AdapterManifest]:
        if not self.adapters_root.exists():
            return []
        manifests: list[AdapterManifest] = []
        for manifest_path in sorted(self.adapters_root.glob("*/manifest.json")):
            data = json.loads(manifest_path.read_text(encoding="utf-8"))
            manifests.append(AdapterManifest.model_validate(data))
        return manifests

    def get_active(self, version: str) -> AdapterManifest:
        manifest_path = self.adapters_root / version / "manifest.json"
        if not manifest_path.exists():
            raise FileNotFoundError(f"Adapter manifest not found for version {version}")
        data = json.loads(manifest_path.read_text(encoding="utf-8"))
        return AdapterManifest.model_validate(data)
