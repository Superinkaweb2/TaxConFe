from pathlib import Path
from data_pipeline.schemas import TrainingSample


class JsonlDatasetBuilder:
    def write_jsonl(self, samples: list[TrainingSample], output_path: Path) -> Path:
        raise NotImplementedError

    def build_from_curation_records(self, records: list[dict], output_path: Path) -> Path:
        raise NotImplementedError
