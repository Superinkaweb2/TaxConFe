from pathlib import Path
from tax_engine.working_papers.schemas import WorkingPapersBundle


class WorkingPapersGenerator:
    def generate_bundle(self, period_context: dict) -> WorkingPapersBundle:
        raise NotImplementedError

    def export_excel(self, bundle: WorkingPapersBundle, output_path: Path) -> Path:
        raise NotImplementedError
