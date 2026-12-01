"""Streamlit grade lookup dashboard. Student identity and grades are private."""

from __future__ import annotations

import sqlite3
import os
from pathlib import Path

import pandas as pd
import streamlit as st

from gradebook import GRADE_ORDER, initialize_database

PROJECT_DIR = Path(__file__).resolve().parent
DB_PATH = Path(os.environ.get("GRADING_DB_PATH", PROJECT_DIR / "data" / "stat2030.db"))
MESSAGES = {
    "A": "훌륭한 성과예요! 꾸준한 노력이 빛났습니다. 지금의 좋은 흐름을 이어가 보세요.",
    "B": "좋은 결과를 얻었어요. 지금까지의 노력을 바탕으로 한 걸음 더 나아가 봅시다.",
    "C": "수고 많았어요. 배운 점을 차근차근 다져가면 다음에는 더 성장할 수 있어요.",
    "F": "이번 결과가 여러분의 가능성을 정하는 것은 아니에요. 작은 목표부터 다시 시작해 봐요. 응원합니다!",
}


def read_dashboard_data() -> pd.DataFrame:
    initialize_database(DB_PATH)
    with sqlite3.connect(DB_PATH) as connection:
        return pd.read_sql_query("SELECT grade, total FROM grades", connection)


def lookup_student(sid: str, name: str) -> dict[str, object] | None:
    with sqlite3.connect(DB_PATH) as connection:
        connection.row_factory = sqlite3.Row
        row = connection.execute(
            "SELECT sid, name, mid, fin, att, hw, total, rank, grade FROM grades WHERE sid = ? AND name = ?",
            (sid.strip(), name.strip()),
        ).fetchone()
    return dict(row) if row else None


def reset_lookup() -> None:
    st.session_state.pop("lookup_result", None)
    st.session_state["sid_input"] = ""
    st.session_state["name_input"] = ""


def main() -> None:
    st.set_page_config(page_title="성적 조회", page_icon="📊", layout="centered")
    st.title("학생 성적 조회")
    st.caption("학번과 이름을 입력해 본인의 성적을 확인하세요.")

    try:
        summary = read_dashboard_data()
    except sqlite3.Error:
        st.info("성적 데이터베이스를 읽을 수 없습니다. 관리자에게 문의해 주세요.")
        summary = pd.DataFrame(columns=["grade", "total"])

    if summary.empty:
        st.info("아직 등록된 성적 데이터가 없습니다. 담당자가 성적 파일을 가져오면 조회할 수 있습니다.")
    else:
        left, right = st.columns(2)
        with left:
            counts = summary["grade"].value_counts().reindex(GRADE_ORDER, fill_value=0)
            st.subheader("등급별 인원")
            st.bar_chart(counts.rename_axis("등급").rename("학생 수"))
        with right:
            st.subheader("총점 분포")
            histogram = pd.cut(summary["total"], bins=10, include_lowest=True).value_counts(sort=False)
            histogram.index = histogram.index.astype(str)
            st.bar_chart(histogram.rename("학생 수"))
        st.caption("등급은 강제 F 및 동점자 경계 처리에 따라 목표 비율과 실제 인원이 다를 수 있습니다.")

    if "lookup_result" not in st.session_state:
        with st.form("lookup_form", clear_on_submit=False):
            st.text_input("학번", key="sid_input")
            st.text_input("이름", key="name_input")
            submitted = st.form_submit_button("성적 조회", type="primary")
        if submitted:
            sid = st.session_state.get("sid_input", "").strip()
            name = st.session_state.get("name_input", "").strip()
            if not sid or not name:
                st.warning("학번과 이름을 모두 입력해 주세요.")
            else:
                try:
                    result = lookup_student(sid, name)
                except sqlite3.Error:
                    result = None
                if result is None:
                    st.error("입력한 정보와 일치하는 조회 결과가 없습니다. 학번과 이름을 확인해 주세요.")
                else:
                    st.session_state["lookup_result"] = result
                    st.rerun()
    else:
        result = st.session_state["lookup_result"]
        st.subheader("성적 조회 결과")
        st.write(f"학번: {result['sid']}")
        st.write(f"이름: {result['name']}")
        col1, col2 = st.columns(2)
        col1.metric("중간시험", f"{result['mid']:g} / 40점")
        col2.metric("기말시험", f"{result['fin']:g} / 40점")
        col1.metric("출석", f"{result['att']} / 10점")
        col2.metric("과제", f"{result['hw']:g} / 10점")
        col1.metric("총점", f"{result['total']:g} / 100점")
        col2.metric("순위", f"{result['rank']}위")
        st.success(f"등급: {result['grade']}")
        st.info(MESSAGES[result["grade"]])
        if st.button("조회 완료", type="primary"):
            reset_lookup()
            st.rerun()


if __name__ == "__main__":
    main()
