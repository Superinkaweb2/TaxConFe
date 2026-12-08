from datetime import datetime
from typing import Any, Optional
from pydantic import BaseModel, Field


class AuditEvent(BaseModel):
    tenant_id: Optional[str] = None
    actor_user_id: str
    action: str
    resource_type: str
    resource_id: str
    payload_diff: dict[str, Any] = Field(default_factory=dict)
    created_at: datetime = Field(default_factory=datetime.utcnow)


class ImmutableAuditLogger:
    def record(self, event: AuditEvent) -> str:
        raise NotImplementedError
