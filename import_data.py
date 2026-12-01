"""Import and validate a grade input file into SQLite."""

from __future__ import annotations

import argparse
from pathlib import Path

from gradebook import GradebookError, load_input_file, replace_database

PROJECT_DIR = Path(__file__).resolve().parent
DEFAULT_INPUT = PROJECT_DIR / "data" / "scr.csv"
DEFAULT_DB = PROJECT_DIR / "data" / "stat2030.db"


def main() -> int:
    parser = argparse.ArgumentParser(description="성적 파일을 검증하고 stat2030.db에 저장합니다.")
    parser.add_argument("--input", type=Path, default=DEFAULT_INPUT, help="CSV/XLS/XLSX 경로")
    parser.add_argument("--db", type=Path, default=DEFAULT_DB, help="SQLite DB 경로")
    parser.add_argument("--no-backup", action="store_true", help="기존 DB 백업을 생략 (주의: 기존 행 교체)")
    args = parser.parse_args()
    try:
        data = load_input_file(args.input)
        backup = replace_database(data, args.db, backup_existing=not args.no_backup)
    except (GradebookError, OSError) as exc:
        parser.error(str(exc))
    print(f"가져오기 완료: {len(data)}명. DB 경로: {args.db.resolve()}")
    if backup:
        print(f"기존 DB 백업: {backup.resolve()}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
