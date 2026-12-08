from pydantic import BaseModel


class TenantContext(BaseModel):
    tenant_id: str
    group_name: str
    allowed_company_rucs: list[str]


class TenantIsolationGuard:
    def assert_company_access(self, context: TenantContext, company_ruc: str) -> None:
        raise NotImplementedError
