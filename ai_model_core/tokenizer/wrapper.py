from abc import ABC, abstractmethod
import json
from pathlib import Path
from typing import Optional
from tokenizers import Tokenizer


class BaseTokenizer(ABC):
    @abstractmethod
    def encode(self, text: str) -> list[int]:
        raise NotImplementedError

    @abstractmethod
    def decode(self, token_ids: list[int]) -> str:
        raise NotImplementedError


class TaxTokenizer(BaseTokenizer):
    def __init__(self, weights_dir: Path) -> None:
        self.weights_dir = weights_dir
        tokenizer_json = weights_dir / "tokenizer.json"
        if not tokenizer_json.exists():
            raise FileNotFoundError(f"Missing tokenizer.json in {weights_dir}")
        self._tokenizer = Tokenizer.from_file(str(tokenizer_json))
        self.eos_token_id = 151645
        self.pad_token_id = 151643
        self.stop_token_ids: set[int] = {151645, 151643}
        self._load_special_tokens()

    def _load_special_tokens(self) -> None:
        config_path = self.weights_dir / "tokenizer_config.json"
        if config_path.exists():
            raw = json.loads(config_path.read_text(encoding="utf-8"))
            eos_token = raw.get("eos_token")
            pad_token = raw.get("pad_token")
            if isinstance(eos_token, str):
                eos_id = self._tokenizer.token_to_id(eos_token)
                if eos_id is not None:
                    self.eos_token_id = eos_id
                    self.stop_token_ids.add(eos_id)
            if isinstance(pad_token, str):
                pad_id = self._tokenizer.token_to_id(pad_token)
                if pad_id is not None:
                    self.pad_token_id = pad_id
                    self.stop_token_ids.add(pad_id)
        im_end_id = self._tokenizer.token_to_id("<|im_end|>")
        if im_end_id is not None:
            self.stop_token_ids.add(im_end_id)

    def encode(self, text: str) -> list[int]:
        return list(self._tokenizer.encode(text).ids)

    def decode(self, token_ids: list[int], skip_special_tokens: bool = True) -> str:
        return self._tokenizer.decode(token_ids, skip_special_tokens=skip_special_tokens)

    def format_tax_prompt(
        self,
        question: str,
        context_chunks: Optional[list[str]] = None,
        system_prompt: Optional[str] = None,
    ) -> str:
        default_system = (
            "Eres Tax Con Fe, asistente tributario peruano especializado en normativa oficial (SUNAT, TUO LIR, TUO IGV, Codigo Tributario, Tribunal Fiscal, MEF y SBS). "
            "Responde directamente a la consulta de forma clara, completa y util sintetizando los datos y normas presentes en el contexto recuperado, incluso si la pregunta esta redactada de forma general o con palabras distintas. "
            "Si la pregunta es amplia (por ejemplo sobre tasas o regimenes), detalla con claridad los valores y supuestos que aparezcan en el contexto. "
            "No repitas la pregunta del usuario, no incluyas codigos internos ni agregues una linea final de 'Base legal citada' porque las fuentes se muestran aparte. "
            "Nunca inventes numeros de leyes ni cites nivel 5; declara insuficiencia de evidencia unicamente cuando ningun extracto del contexto guarde relacion con la consulta."
        )
        sys_text = system_prompt or default_system
        chunks = context_chunks or []
        if chunks:
            joined_chunks = "\n\n".join(chunks)
            user_content = f"Contexto normativo recuperado:\n{joined_chunks}\n\nConsulta del contador:\n{question}"
        else:
            user_content = f"Consulta del contador:\n{question}"
        return (
            f"<|im_start|>system\n{sys_text}<|im_end|>\n"
            f"<|im_start|>user\n{user_content}<|im_end|>\n"
            "<|im_start|>assistant\n<think>\n\n</think>\n"
        )
