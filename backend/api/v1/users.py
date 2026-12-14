from typing import Literal, Optional
from fastapi import APIRouter, HTTPException, Query
from pydantic import BaseModel
from backend.db.supabase_client import SupabaseRestClient

router = APIRouter(prefix="/users", tags=["users"])

RoleLiteral = Literal["superadmin", "supervisor", "ingesta", "contador"]


class UserRoleResponse(BaseModel):
    email: str
    role: RoleLiteral
    display_name: Optional[str] = None


class UserRoleUpsertRequest(BaseModel):
    email: str
    role: RoleLiteral
    display_name: Optional[str] = None


@router.get("/role", response_model=UserRoleResponse)
async def get_user_role(email: str = Query(..., min_length=3)) -> UserRoleResponse:
    normalized = email.strip().lower()
    try:
        client = SupabaseRestClient()
        rows = client.select(
            "app_users_roles",
            params={"select": "email,role,display_name", "email": f"eq.{normalized}", "limit": "1"},
        )
        if rows:
            row = rows[0]
            return UserRoleResponse(
                email=str(row["email"]),
                role=row["role"],
                display_name=row.get("display_name"),
            )
    except Exception:
        pass
    return UserRoleResponse(email=normalized, role="contador")


@router.get("/roles", response_model=list[UserRoleResponse])
async def list_user_roles() -> list[UserRoleResponse]:
    try:
        client = SupabaseRestClient()
        rows = client.select(
            "app_users_roles",
            params={"select": "email,role,display_name", "order": "role.asc,email.asc", "limit": "200"},
        )
        return [UserRoleResponse.model_validate(row) for row in rows]
    except Exception as exc:
        raise HTTPException(status_code=500, detail=str(exc)) from exc


@router.post("/roles", response_model=UserRoleResponse)
async def upsert_user_role(payload: UserRoleUpsertRequest) -> UserRoleResponse:
    normalized = payload.email.strip().lower()
    try:
        client = SupabaseRestClient()
        existing = client.select(
            "app_users_roles",
            params={"select": "email", "email": f"eq.{normalized}", "limit": "1"},
        )
        body = {
            "email": normalized,
            "role": payload.role,
            "display_name": payload.display_name,
        }
        if existing:
            client.update("app_users_roles", match_params={"email": f"eq.{normalized}"}, payload=body)
        else:
            client.insert("app_users_roles", body)
        return UserRoleResponse(**body)
    except Exception as exc:
        raise HTTPException(status_code=500, detail=str(exc)) from exc
