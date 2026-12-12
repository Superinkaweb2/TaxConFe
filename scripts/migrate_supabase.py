import argparse
import json
from pathlib import Path
import sys

ROOT_DIR = Path(__file__).resolve().parent.parent
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from backend.db.supabase_client import SupabaseRestClient


TABLES_ORDER = [
    "normative_documents",
    "normative_chunks",
    "dataset_entrenamiento",
]


def export_backup(output_path: Path, only_norms: bool) -> None:
    client = SupabaseRestClient()
    tables = TABLES_ORDER[:2] if only_norms else TABLES_ORDER
    snapshot: dict[str, list[dict]] = {}
    for table in tables:
        all_rows: list[dict] = []
        offset = 0
        page_size = 1000
        while True:
            page = client.select(
                table,
                params={"select": "*", "limit": str(page_size), "offset": str(offset)},
            )
            all_rows.extend(page)
            if len(page) < page_size:
                break
            offset += page_size
        snapshot[table] = all_rows

    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(json.dumps(snapshot, indent=2, ensure_ascii=False), encoding="utf-8")
    summary = {table: len(rows) for table, rows in snapshot.items()}
    print(json.dumps({"status": "exported", "file": str(output_path), "counts": summary}, indent=2))


def import_backup(input_path: Path, only_norms: bool) -> None:
    if not input_path.exists():
        raise FileNotFoundError(f"Backup file not found: {input_path}")
    snapshot = json.loads(input_path.read_text(encoding="utf-8"))
    client = SupabaseRestClient()
    tables = TABLES_ORDER[:2] if only_norms else TABLES_ORDER
    inserted: dict[str, int] = {}

    for table in tables:
        rows = snapshot.get(table, [])
        if not rows:
            inserted[table] = 0
            continue
        batch_size = 50
        count = 0
        for idx in range(0, len(rows), batch_size):
            batch = rows[idx : idx + batch_size]
            client.insert(table, batch)
            count += len(batch)
        inserted[table] = count

    print(json.dumps({"status": "imported", "file": str(input_path), "counts": inserted}, indent=2))


def main() -> None:
    parser = argparse.ArgumentParser(prog="migrate_supabase")
    subparsers = parser.add_subparsers(dest="command", required=True)

    exp = subparsers.add_parser("export")
    exp.add_argument("--output", type=Path, default=Path("data/processed/supabase_backup.json"))
    exp.add_argument("--only-norms", action="store_true")

    imp = subparsers.add_parser("import")
    imp.add_argument("--input", type=Path, default=Path("data/processed/supabase_backup.json"))
    imp.add_argument("--only-norms", action="store_true")

    args = parser.parse_args()
    if args.command == "export":
        export_backup(output_path=args.output, only_norms=args.only_norms)
    elif args.command == "import":
        import_backup(input_path=args.input, only_norms=args.only_norms)


if __name__ == "__main__":
    main()
