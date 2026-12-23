"""Unit tests for the Phase 7 leak-proof blind review workbook and rescorer."""

import random
from pathlib import Path

import pytest
from openpyxl import load_workbook
from scripts.evaluation.phase07_blind_review import (
    OUT_KEY,
    OUT_XLSX,
    SHEET_BLIND,
    score_human_workbook,
    verify_workbook,
)


def test_real_blind_review_workbook_is_clean_and_valid() -> None:
    if not OUT_XLSX.exists() or not OUT_KEY.exists():
        pytest.skip("Blind review workbook not built yet")
    res = verify_workbook(OUT_XLSX, OUT_KEY)
    assert res["verified"] is True
    assert res["prompts"] == 48
    assert res["unique_rows"] == 133
    assert res["arm_outputs"] == 144
    assert res["dedup_prompts"] == 11
    assert res["leaks"] == 0
    assert res["human_cells_blank"] is True
    assert res["roundtrip_rescore_ok"] is True


def test_rescore_expands_dedup_rows_and_detects_missing_scores(tmp_path: Path) -> None:
    if not OUT_XLSX.exists() or not OUT_KEY.exists():
        pytest.skip("Blind review workbook not built yet")
    tmp_xlsx = tmp_path / "filled.xlsx"
    wb = load_workbook(OUT_XLSX)
    ws = wb[SHEET_BLIND]
    rng = random.Random(42)
    expected_q1 = 0
    for r_idx in range(2, ws.max_row + 1):
        val = 1 if rng.random() > 0.3 else 0
        expected_q1 += val
        ws.cell(row=r_idx, column=9, value=val)
        ws.cell(row=r_idx, column=10, value=0)
        ws.cell(row=r_idx, column=11, value=0)
        if r_idx == 2:
            ws.cell(row=r_idx, column=12, value="missing sample")
    wb.save(tmp_xlsx)

    scored = score_human_workbook(tmp_xlsx, OUT_KEY)
    for arm in ("A", "B", "C"):
        assert scored["overall"][arm]["n"] == 48
        assert scored["by_lang"]["vi"][arm]["n"] == 24
        assert scored["by_lang"]["en"][arm]["n"] == 24
    # Sum across A, B, C must be >= expected_q1 and <= 144
    total_q1_expanded = sum(scored["overall"][a]["q1"] for a in ("A", "B", "C"))
    assert expected_q1 <= total_q1_expanded <= 144
    assert sum(scored["overall"][a]["missed_count"] for a in ("A", "B", "C")) >= 1

    # Blank cell must fail clearly
    ws.cell(row=2, column=9).value = None
    wb.save(tmp_xlsx)
    with pytest.raises(ValueError, match="Invalid binary score"):
        score_human_workbook(tmp_xlsx, OUT_KEY)


def test_verify_detects_leak_token(tmp_path: Path) -> None:
    if not OUT_XLSX.exists() or not OUT_KEY.exists():
        pytest.skip("Blind review workbook not built yet")
    bad_xlsx = tmp_path / "leaky.xlsx"
    wb = load_workbook(OUT_XLSX)
    wb[SHEET_BLIND].cell(row=2, column=16, value="looks like E02-v1")
    wb.save(bad_xlsx)
    with pytest.raises(ValueError, match="Leak tokens detected"):
        verify_workbook(bad_xlsx, OUT_KEY)
