from enum import Enum
from pydantic import BaseModel


class UserRole(str, Enum):
    ADMIN = "admin"
    SPECIALIST = "specialist"
    REVIEWER = "reviewer"
    CLIENT = "client"


class AuthenticatedPrincipal(BaseModel):
    user_id: str
    email: str
    tenant_id: str
    role: UserRole
    mfa_verified: bool = False


class SecurityManager:
    def verify_token(self, token: str) -> AuthenticatedPrincipal:
        raise NotImplementedError

    def require_roles(self, principal: AuthenticatedPrincipal, allowed: list[UserRole]) -> None:
        raise NotImplementedError
