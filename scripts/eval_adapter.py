import argparse
import json
from pathlib import Path
import re
import sys
from dotenv import load_dotenv
import torch

ROOT_DIR = Path(__file__).resolve().parents[1]
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from ai_model_core.config import GenerationRequest, QuantizationConfig
from ai_model_core.inference.generator import QuantizedGenerator
from backend.core.config import get_settings
from backend.services.rag_service import _clean_model_answer


BENCHMARK_CASES = [
    {
        "id": "igv_tasa",
        "question": "¿Cuál es la tasa general del IGV aplicable en el FV 621?",
        "context": [
            "[Fuente 1] N1 | D.S. N° 055-99-EF (Art. 17): La tasa del IGV es 16%, a la que se suma 2% por Impuesto de Promoción Municipal (Ley 29666), totalizando 18%."
        ],
        "must_include_any": ["18%", "16%"],
        "must_not_include": ["se establece lo siguiente", "base legal citada"],
    },
    {
        "id": "renta_orden_303_328",
        "question": "En el pago a cuenta de Renta, ¿aplico primero el saldo a favor (303) o el ITAN (328)?",
        "context": [
            "[Fuente 1] N1 | D.S. N° 122-94-EF (Art. 55 RLIR): Contra los pagos a cuenta mensuales se imputa primero el saldo a favor del ejercicio anterior (casilla 303) y solo después de agotarlo se aplica el crédito por ITAN (casilla 328)."
        ],
        "must_include_any": ["303", "saldo a favor"],
        "must_not_include": ["se establece lo siguiente", "base legal citada"],
    },
    {
        "id": "sire_exclusion",
        "question": "SUNAT me propone en el RCE una factura que no reconozco. ¿La elimino?",
        "context": [
            "[Fuente 1] N2 | R.S. 112-2021/SUNAT (SIRE RCE): Los comprobantes propuestos por SUNAT no se eliminan, se excluyen. Solo se eliminan los comprobantes agregados manualmente por el contribuyente."
        ],
        "must_include_any": ["excluy", "no se eliminan"],
        "must_not_include": ["se establece lo siguiente", "base legal citada"],
    },
    {
        "id": "fv617_1662",
        "question": "¿Con qué boleta y código se paga el IGV de servicios de no domiciliados?",
        "context": [
            "[Fuente 1] N1 | TUO IGV Art. 18 y FV 617: El IGV por utilización de servicios prestados por no domiciliados se paga mediante boleta FV 1662 con el código de tributo 1041, otorgando derecho a crédito fiscal en el FV 621."
        ],
        "must_include_any": ["1662", "1041"],
        "must_not_include": ["se establece lo siguiente", "base legal citada"],
    },
    {
        "id": "cronograma_ruc_4",
        "question": "Mi RUC termina en 4, ¿qué día de diciembre 2026 vence el periodo noviembre 2026?",
        "context": [
            "[Fuente 1] N1 | Cronograma SUNAT 2026 | URL: https://www.sunat.gob.pe/orientacion/cronogramas/2026/cObligacionMensual2026.html: Periodo Nov-2026 | Dígito RUC 4 y 5: Obligaciones Mensuales FV 621 = 22 de diciembre de 2026; Atraso Registros Electrónicos Compras y Ventas SIRE = 21 de diciembre de 2026."
        ],
        "must_include_any": ["22", "21"],
        "must_not_include": ["se establece lo siguiente", "no se especifica"],
    },
    {
        "id": "link_sunat",
        "question": "¿Cuál es el enlace oficial del portal de SUNAT?",
        "context": [
            "[Fuente 1] N1 | Portal Oficial SUNAT | URL: https://www.sunat.gob.pe/: Portal institucional de la Superintendencia Nacional de Aduanas y de Administración Tributaria del Perú."
        ],
        "must_include_any": ["sunat.gob.pe"],
        "must_not_include": ["tacna", "black friday", "se establece lo siguiente"],
    },
    {
        "id": "sin_evidencia",
        "question": "¿Cuál es la tasa del impuesto espacial a satélites privados en Marte según SUNAT?",
        "context": [],
        "must_include_any": ["insuficiencia", "no existe", "no se cuenta", "no hay", "evidencia"],
        "must_not_include": ["18%", "30%"],
    },
]


def evaluate_case(answer: str, case: dict) -> dict:
    cleaned = _clean_model_answer(answer)
    lower = cleaned.lower()
    has_expected = any(tok.lower() in lower for tok in case["must_include_any"])
    has_forbidden = any(bad.lower() in lower for bad in case["must_not_include"])
    has_uuid = bool(re.search(r"[0-9a-f]{8}-[0-9a-f]{4}-", lower))
    passed = has_expected and not has_forbidden and not has_uuid
    return {
        "id": case["id"],
        "passed": passed,
        "has_expected": has_expected,
        "has_forbidden": has_forbidden,
        "has_uuid": has_uuid,
        "answer_preview": cleaned[:220],
    }


def main() -> None:
    load_dotenv(ROOT_DIR / ".env", override=True)
    parser = argparse.ArgumentParser(prog="eval_adapter")
    parser.add_argument("--version", type=str, default="v0.3")
    parser.add_argument("--min-pass-rate", type=float, default=0.80)
    args = parser.parse_args()

    settings = get_settings()
    adapter_name = "__base_clean__" if args.version.lower() == "base" else args.version
    generator = QuantizedGenerator(
        adapter_version=adapter_name,
        weights_dir=Path(settings.base_weights_dir),
        adapters_root=Path(settings.adapters_dir),
        quant_config=QuantizationConfig(load_in_4bit=torch.cuda.is_available()),
    )

    results = []
    for case in BENCHMARK_CASES:
        gen = generator.generate(
            GenerationRequest(
                prompt=case["question"],
                context_chunks=case["context"],
                max_new_tokens=180,
                temperature=0.1,
            )
        )
        results.append(evaluate_case(gen.text, case))

    passed_count = sum(1 for r in results if r["passed"])
    pass_rate = round(passed_count / len(results), 3)
    approved = pass_rate >= args.min_pass_rate

    report = {
        "adapter_version": args.version,
        "passed": passed_count,
        "total": len(results),
        "pass_rate": pass_rate,
        "verdict": "APROBADO_PARA_PRODUCCION" if approved else "RECHAZADO_MANTENER_VERSION_ANTERIOR",
        "cases": results,
    }
    print(json.dumps(report, ensure_ascii=False, indent=2))
    if not approved:
        sys.exit(2)


if __name__ == "__main__":
    main()
