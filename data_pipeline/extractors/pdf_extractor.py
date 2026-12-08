from abc import ABC, abstractmethod
from io import BytesIO
from pathlib import Path
from pypdf import PdfReader


class BasePdfExtractor(ABC):
    @abstractmethod
    def extract(self, pdf_path: Path) -> str:
        raise NotImplementedError


class PdfTextExtractor(BasePdfExtractor):
    def extract(self, pdf_path: Path) -> str:
        reader = PdfReader(str(pdf_path))
        pages = [page.extract_text() or "" for page in reader.pages]
        return "\n".join(pages).strip()

    def extract_bytes(self, content: bytes, filename: str) -> str:
        lower_name = filename.lower()
        if lower_name.endswith(".pdf"):
            reader = PdfReader(BytesIO(content))
            pages = [page.extract_text() or "" for page in reader.pages]
            return "\n".join(pages).strip()
        return content.decode("utf-8", errors="replace").strip()
