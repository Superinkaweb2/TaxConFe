from pathlib import Path
from tax_engine.canonical.schemas import CanonicalPurchaseRecord, CanonicalSalesRecord


class XmlCdrAdapter:
    def parse_purchase_xml(self, xml_path: Path, tenant_id: str, company_ruc: str, period: str) -> CanonicalPurchaseRecord:
        raise NotImplementedError

    def parse_sales_xml(self, xml_path: Path, tenant_id: str, company_ruc: str, period: str) -> CanonicalSalesRecord:
        raise NotImplementedError

    def verify_cdr_accepted(self, cdr_path: Path) -> bool:
        raise NotImplementedError
