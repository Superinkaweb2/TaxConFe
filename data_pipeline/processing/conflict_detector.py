from data_pipeline.schemas import NormativeChunk, NormativeConflict


class NormativeConflictDetector:
    def detect(self, chunks: list[NormativeChunk]) -> list[NormativeConflict]:
        raise NotImplementedError
