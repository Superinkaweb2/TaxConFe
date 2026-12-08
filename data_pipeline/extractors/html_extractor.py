from abc import ABC, abstractmethod
import re
from bs4 import BeautifulSoup


UI_NOISE_LINES = {
    "ver mas",
    "ver más",
    "buscar",
    "limpiar",
    "cerrar",
    "search",
    "clear",
    "cargando...",
    "cargando normas...",
    "suscribete al diario",
    "suscríbete al diario",
    "descargue edicion",
    "descargue edición",
    "ediciones anteriores",
    "secciones",
    "destacadas",
    "las ultimas",
    "las últimas",
    "ver en lista",
    "publicaciones oficiales",
    "titulo de la ventana modal",
    "título de la ventana modal",
    "contenido de la ventana modal...",
}


class BaseHtmlExtractor(ABC):
    @abstractmethod
    def extract(self, html: str) -> str:
        raise NotImplementedError


class HtmlTextExtractor(BaseHtmlExtractor):
    def extract(self, html: str) -> str:
        soup = BeautifulSoup(html, "lxml")
        for tag in soup(["script", "style", "noscript", "svg", "iframe", "nav", "footer", "header", "aside", "form", "button"]):
            tag.decompose()
        main_container = soup.find("main") or soup.find("article") or soup.body or soup
        raw_text = main_container.get_text(separator="\n")
        cleaned_lines: list[str] = []
        for line in raw_text.splitlines():
            normalized = re.sub(r"\s+", " ", line).strip()
            if len(normalized) < 4:
                continue
            if normalized.lower() in UI_NOISE_LINES:
                continue
            cleaned_lines.append(normalized)
        return "\n".join(cleaned_lines).strip()

    def extract_title(self, html: str) -> str:
        soup = BeautifulSoup(html, "lxml")
        h1 = soup.find("h1")
        if h1:
            h1_text = re.sub(r"\s+", " ", h1.get_text()).strip()
            if len(h1_text) >= 10:
                return h1_text[:180]
        if soup.title and soup.title.string:
            return re.sub(r"\s+", " ", soup.title.string).strip()[:180]
        return ""
