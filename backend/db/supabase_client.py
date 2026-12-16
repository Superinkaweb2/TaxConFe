from typing import Any, Optional
import httpx
from backend.core.config import get_settings


class SupabaseRestClient:
    def __init__(self, rest_url: Optional[str] = None, api_key: Optional[str] = None) -> None:
        settings = get_settings()
        base = (rest_url or settings.supabase_rest_url).rstrip("/")
        key = api_key or settings.supabase_api_key
        if not base or not key:
            raise RuntimeError("SUPABASE_REST_URL and SUPABASE_API_KEY must be configured in .env")
        self.base_url = base
        self.headers = {
            "apikey": key,
            "Authorization": f"Bearer {key}",
            "Content-Type": "application/json",
            "Prefer": "return=representation",
        }

    def select(
        self,
        table: str,
        params: Optional[dict[str, str]] = None,
    ) -> list[dict[str, Any]]:
        with httpx.Client(timeout=20.0) as client:
            response = client.get(
                f"{self.base_url}/{table}",
                headers=self.headers,
                params=params or {},
            )
            response.raise_for_status()
            return list(response.json())

    def insert(
        self,
        table: str,
        payload: dict[str, Any] | list[dict[str, Any]],
    ) -> list[dict[str, Any]]:
        with httpx.Client(timeout=30.0) as client:
            response = client.post(
                f"{self.base_url}/{table}",
                headers=self.headers,
                json=payload,
            )
            response.raise_for_status()
            return list(response.json())

    def update(
        self,
        table: str,
        match_params: dict[str, str],
        payload: dict[str, Any],
    ) -> list[dict[str, Any]]:
        with httpx.Client(timeout=20.0) as client:
            response = client.patch(
                f"{self.base_url}/{table}",
                headers=self.headers,
                params=match_params,
                json=payload,
            )
            response.raise_for_status()
            return list(response.json())

    def delete(
        self,
        table: str,
        match_params: dict[str, str],
    ) -> int:
        with httpx.Client(timeout=20.0) as client:
            response = client.delete(
                f"{self.base_url}/{table}",
                headers=self.headers,
                params=match_params,
            )
            response.raise_for_status()
            data = response.json()
            return len(data) if isinstance(data, list) else 0

    def rpc(
        self,
        function_name: str,
        payload: dict[str, Any],
    ) -> list[dict[str, Any]]:
        with httpx.Client(timeout=20.0) as client:
            response = client.post(
                f"{self.base_url}/rpc/{function_name}",
                headers=self.headers,
                json=payload,
            )
            response.raise_for_status()
            data = response.json()
            return list(data) if isinstance(data, list) else []

    def health_check(self) -> bool:
        with httpx.Client(timeout=10.0) as client:
            response = client.get(
                f"{self.base_url}/normative_documents",
                headers=self.headers,
                params={"select": "id", "limit": "1"},
            )
            return response.status_code == 200
