"""Local CatBoost reasons must follow the published score and that tender's SHAP row."""

from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "streamlit_app"))
sys.path.insert(0, str(ROOT / "src"))

from _complaint_reasons import _load, _reason_lines  # noqa: E402


def test_liceu_and_brezovica_use_their_own_catboost_contributions():
    gold, shap = _load(("test",))
    liceu = "ocds-uhzcmx-616-25-4150-5-1-1"
    other = "ocds-uhzcmx-210-25-8078-1-2-1"
    row = {"ocid": liceu, "complaint_score": gold.loc[liceu, "review_score"]}
    lines = _reason_lines(row, gold, shap)
    assert "Vlera krahasuar me tenderët e mëparshëm të kategorisë" in lines[0]
    assert "Numri i ofertave krahasuar me tenderët e ngjashëm" in lines[0]
    assert "15 250 nga 15 287" in " ".join(lines[1].split())
    assert "çmimet për njësi" in lines[-1]

    details = {"ocid": other, "registration_score": gold.loc[other, "review_score"]}
    lines = _reason_lines(details, gold, shap)
    assert "Lloji i procedurës" in lines[0]
    assert "Numri i ofertuesve krahasuar me kategorinë" in lines[0]
    assert "kushtet e pjesëmarrjes" in lines[-1]
    assert not _reason_lines({**row, "ocid": other}, gold, shap)


def test_capped_open_period_and_missing_explanations():
    row = {"ocid": "A", "complaint_score": 0.65}
    facts = pd.DataFrame({"days_tender_open": [78], "review_score": [0.65]}, index=["A"])
    shap = pd.DataFrame({"log_open_days": [0.34], "base_value": [-3.9]}, index=["A"])
    lines = _reason_lines(row, facts, shap)
    assert "78,0 ditë" in lines[1] and "45 ditë" in lines[1]
    assert "korrigjimet" in lines[-1]
    assert not _reason_lines(row, facts, pd.DataFrame())
    shap.loc["A", "log_open_days"] = np.nan
    assert not _reason_lines(row, facts, shap)
