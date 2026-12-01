"""Validated grade calculation and SQLite persistence for grading."""

from __future__ import annotations

import math
import shutil
import sqlite3
from datetime import datetime
from pathlib import Path

import pandas as pd

REQUIRED_COLUMNS = ["sid", "name", "dept", "mid", "fin", "absent", "hw"]
OUTPUT_COLUMNS = [*REQUIRED_COLUMNS, "att", "total", "rank", "grade"]
GRADE_ORDER = ["A", "B", "C", "F"]


class GradebookError(ValueError):
    """Raised when grade data is invalid or cannot be imported."""


def calculate_grades(source: pd.DataFrame) -> pd.DataFrame:
    """Validate source rows and calculate attendance, total, rank, and grades."""
    frame = source.copy()
    frame.columns = [str(column).strip() for column in frame.columns]
    if len(set(frame.columns)) != len(frame.columns):
        raise GradebookError("열 이름 정리 후 중복 열이 있습니다.")
    missing = [column for column in REQUIRED_COLUMNS if column not in frame.columns]
    if missing:
        raise GradebookError(f"필수 열이 없습니다: {', '.join(missing)}")
    frame = frame[REQUIRED_COLUMNS].copy()

    for column in ("sid", "name", "dept"):
        if frame[column].isna().any():
            raise GradebookError(f"{column} 열에 비어 있는 값이 있습니다.")
        frame[column] = frame[column].astype(str).str.strip()
        if frame[column].eq("").any():
            raise GradebookError(f"{column} 열에 빈 문자열이 있습니다.")
    if frame["sid"].duplicated().any():
        raise GradebookError("학번(sid)이 중복되어 있습니다.")

    for column in ("mid", "fin", "absent", "hw"):
        frame[column] = pd.to_numeric(frame[column], errors="coerce")
        if frame[column].isna().any() or not frame[column].map(math.isfinite).all():
            raise GradebookError(f"{column} 열에는 유효한 숫자가 필요합니다.")
    if (frame["absent"] < 0).any() or (frame["absent"] % 1 != 0).any():
        raise GradebookError("absent는 0 이상의 정수여야 합니다.")
    for column, maximum in (("mid", 40), ("fin", 40), ("hw", 10)):
        if ((frame[column] < 0) | (frame[column] > maximum)).any():
            raise GradebookError(f"{column} 점수는 0~{maximum} 범위여야 합니다.")

    frame["att"] = frame["absent"].map(lambda n: 10 if n <= 1 else 8 if n <= 3 else 6 if n <= 5 else 0).astype(int)
    frame["total"] = frame["mid"] + frame["fin"] + frame["att"] + frame["hw"]
    frame["rank"] = frame["total"].rank(method="min", ascending=False).astype(int)

    frame["grade"] = "F"
    eligible = frame["att"].ne(0) & frame["hw"].ne(0)
    eligible_count = int(eligible.sum())
    if eligible_count:
        # Cumulative quotas use conventional half-up rounding. Ties are grouped
        # by score; a boundary never splits students with equal totals.
        cut_a = math.floor(eligible_count * 0.30 + 0.5)
        cut_b = math.floor(eligible_count * 0.70 + 0.5)
        cut_c = math.floor(eligible_count * 0.95 + 0.5)
        ranked = frame.loc[eligible].sort_values(["total", "sid"], ascending=[False, True])
        rank_position = 0
        for _, group in ranked.groupby("total", sort=False):
            rank_position += len(group)
            grade = "A" if rank_position - len(group) < cut_a else "B" if rank_position - len(group) < cut_b else "C" if rank_position - len(group) < cut_c else "F"
            frame.loc[group.index, "grade"] = grade

    frame["mid"] = frame["mid"].astype(float)
    frame["fin"] = frame["fin"].astype(float)
    frame["absent"] = frame["absent"].astype(int)
    frame["hw"] = frame["hw"].astype(float)
    return frame[OUTPUT_COLUMNS].reset_index(drop=True)


def load_input_file(path: str | Path) -> pd.DataFrame:
    """Load CSV/XLS/XLSX through pandas and return validated calculated rows."""
    path = Path(path)
    if not path.is_file():
        raise GradebookError(f"입력 파일을 찾을 수 없습니다: {path}")
    suffix = path.suffix.lower()
    try:
        if suffix == ".csv":
            source = pd.read_csv(path, dtype={"sid": "string"})
        elif suffix in {".xls", ".xlsx"}:
            source = pd.read_excel(path, dtype={"sid": "string"})
        else:
            raise GradebookError("지원하는 입력 형식은 .csv, .xls, .xlsx입니다.")
    except GradebookError:
        raise
    except Exception as exc:
        raise GradebookError(f"입력 파일을 읽지 못했습니다 ({type(exc).__name__}). Excel 엔진과 파일 형식을 확인하세요.") from exc
    return calculate_grades(source)


def initialize_database(path: str | Path) -> None:
    """Create the database and table if missing; preserve existing rows."""
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    with sqlite3.connect(path) as connection:
        connection.execute(
            """CREATE TABLE IF NOT EXISTS grades (
                sid TEXT PRIMARY KEY,
                name TEXT NOT NULL,
                dept TEXT NOT NULL,
                mid REAL NOT NULL,
                fin REAL NOT NULL,
                absent INTEGER NOT NULL,
                att INTEGER NOT NULL,
                hw REAL NOT NULL,
                total REAL NOT NULL,
                rank INTEGER NOT NULL,
                grade TEXT NOT NULL CHECK (grade IN ('A', 'B', 'C', 'F'))
            )"""
        )


def replace_database(data: pd.DataFrame, path: str | Path, *, backup_existing: bool = True) -> Path | None:
    """Replace imported rows atomically and back up an existing DB by default."""
    path = Path(path)
    initialize_database(path)
    backup_path: Path | None = None
    if backup_existing and path.stat().st_size:
        stamp = datetime.now().strftime("%Y%m%d_%H%M%S_%f")
        backup_path = path.with_name(f"{path.name}.{stamp}.bak")
        shutil.copy2(path, backup_path)
    values = [tuple(row) for row in data[OUTPUT_COLUMNS].itertuples(index=False, name=None)]
    with sqlite3.connect(path) as connection:
        connection.execute("BEGIN IMMEDIATE")
        connection.execute("DELETE FROM grades")
        connection.executemany(
            """INSERT INTO grades
               (sid, name, dept, mid, fin, absent, att, hw, total, rank, grade)
               VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
            values,
        )
    return backup_path
