"""Read-only excerpts for the optional presentation walkthrough."""

from pathlib import Path
from textwrap import dedent

import streamlit as st

ROOT = Path(__file__).resolve().parents[1]


def _excerpt(path: str, first: str, last: str) -> None:
    try:
        lines = (ROOT / path).read_text(encoding="utf-8").splitlines()
        start = next(i for i, line in enumerate(lines) if line.lstrip().startswith(first))
        snippet = lines[start : start + 10]
        end = next(i for i, line in enumerate(snippet, 1) if line.lstrip().startswith(last))
    except (OSError, UnicodeError, StopIteration):
        st.caption(f"`{path}` · Kjo pjesë e kodit nuk është e disponueshme.")
        return
    st.caption(f"`{path}` · Rreshtat {start + 1}-{start + end}")
    st.code(dedent("\n".join(snippet[:end])), language="python", wrap_lines=True)


def render_examples() -> None:
    with st.container(key="prova_rule", border=True):
        st.markdown("**Qysh e gjetëm tenderin e transformatorit?**")
        st.write(
            "Te procedurat e hapura i kërkojmë dy kushte bashkë. Ka veç një ofertues "
            "dhe çmimi dallon për jo më shumë se 2% prej vlerës së parashikuar."
        )
        _excerpt(
            "src/procurement_review/competition.py",
            "priced = priced_open_awards(",
            "cases = priced.loc[",
        )

    with st.container(key="prova_test", border=True):
        st.markdown("**A hyn ankesa e vetë tenderit në historikun e ofertuesve?**")
        st.write(
            "Për tenderin D e llogarisim historikun dy herë, me dhe pa ankesën e tij. "
            "Nëse ndryshon qoftë edhe një vlerë, testi dështon."
        )
        _excerpt(
            "tests/unit/test_registration_history.py",
            "early = pd.concat([CASES,",
            "pd.testing.assert_series_equal(with_own.loc[",
        )
