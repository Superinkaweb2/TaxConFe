import json
from pathlib import Path
import re
import openpyxl
from openpyxl.styles import Font, PatternFill
import requests


HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/126.0.0.0 Safari/537.36"
    ),
    "Accept-Language": "es-PE,es;q=0.9,en;q=0.5",
}


def check_url(url: str, cache: dict[str, str]) -> str:
    if url in cache:
        return cache[url]
    try:
        resp = requests.get(url, headers=HEADERS, timeout=16, allow_redirects=True)
        code = resp.status_code
        content_len = len(resp.content or b"")
        if 200 <= code < 300:
            if content_len < 300:
                status = "En revisión"
            else:
                status = "Aprobado"
        elif code in (404, 410):
            status = "Roto"
        else:
            status = "En revisión"
    except requests.exceptions.Timeout:
        status = "En revisión"
    except requests.exceptions.SSLError:
        status = "En revisión"
    except Exception:
        status = "Roto"
    cache[url] = status
    return status


def evaluate_cell_links(cell_value: object, cache: dict[str, str]) -> str:
    if cell_value is None:
        return "En revisión"
    text = str(cell_value).strip()
    if not text:
        return "En revisión"
    urls = [m.rstrip(".,;:") for m in re.findall(r"https?://[^\s\)\]\>,;]+", text)]
    if not urls:
        return "En revisión"
    statuses = [check_url(u, cache) for u in urls]
    if any(s == "Roto" for s in statuses):
        return "Roto"
    if any(s == "En revisión" for s in statuses):
        return "En revisión"
    return "Aprobado"


def apply_sheet_verification(ws, cache: dict[str, str]) -> dict[str, int]:
    headers = [ws.cell(row=1, column=c).value for c in range(1, ws.max_column + 1)]
    link_col = None
    status_col = None
    for idx, name in enumerate(headers, start=1):
        if name and str(name).strip().lower() == "enlace":
            link_col = idx
        if name and str(name).strip().lower() == "estado enlace":
            status_col = idx

    if link_col is None:
        return {}

    if status_col is None:
        status_col = ws.max_column + 1
        header_cell = ws.cell(row=1, column=status_col, value="Estado enlace")
        ref_header = ws.cell(row=1, column=link_col)
        if ref_header.has_style:
            header_cell.font = ref_header.font.copy()
            header_cell.fill = ref_header.fill.copy()
            header_cell.alignment = ref_header.alignment.copy()
            header_cell.border = ref_header.border.copy()

    fills = {
        "Aprobado": PatternFill(start_color="DCFCE7", end_color="DCFCE7", fill_type="solid"),
        "Roto": PatternFill(start_color="FEE2E2", end_color="FEE2E2", fill_type="solid"),
        "En revisión": PatternFill(start_color="FEF3C7", end_color="FEF3C7", fill_type="solid"),
    }
    fonts = {
        "Aprobado": Font(color="166534", bold=True),
        "Roto": Font(color="991B1B", bold=True),
        "En revisión": Font(color="92400E", bold=True),
    }

    counts = {"Aprobado": 0, "Roto": 0, "En revisión": 0}
    for row_idx in range(2, ws.max_row + 1):
        row_values = [ws.cell(row=row_idx, column=c).value for c in range(1, link_col + 1)]
        if not any(v is not None and str(v).strip() for v in row_values):
            continue
        link_val = ws.cell(row=row_idx, column=link_col).value
        state = evaluate_cell_links(link_val, cache)
        counts[state] += 1
        cell = ws.cell(row=row_idx, column=status_col, value=state)
        cell.fill = fills[state]
        cell.font = fonts[state]

    col_letter = openpyxl.utils.get_column_letter(status_col)
    ws.column_dimensions[col_letter].width = 16
    return counts


def main() -> None:
    excel_path = Path("documentos/Bateria de consultas 621 y 617 FF.xlsx")
    wb = openpyxl.load_workbook(excel_path)
    cache: dict[str, str] = {}
    report: dict[str, object] = {}

    for sheet_name in ("Batería", "Fuentes"):
        if sheet_name in wb.sheetnames:
            report[sheet_name] = apply_sheet_verification(wb[sheet_name], cache)

    wb.save(excel_path)
    broken_urls = [url for url, st in sorted(cache.items()) if st == "Roto"]
    review_urls = [url for url, st in sorted(cache.items()) if st == "En revisión"]
    report["unique_urls_checked"] = len(cache)
    report["broken_urls"] = broken_urls
    report["review_urls"] = review_urls
    print(json.dumps(report, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
