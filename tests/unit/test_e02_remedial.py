"""Tiny fixtures covering the correction and comparison boundaries."""

import pytest
from scripts.data.remedial import correction, variants
from scripts.evaluation.score_remedial import paired


def test_strip_only_the_optional_row_reference() -> None:
    row = dict(
        action="clarify", prompt="A12 6 kg", target="For books (first ID A12), what is the fee?"
    )
    assert correction(row) == "For books, what is the fee?"
    for change in [
        dict(action="rewrite"),
        dict(prompt="A123 6 kg"),
        dict(target="Is (A12) the first code?"),
    ]:
        assert correction({**row, **change}) is None


def test_variants_keep_constraints_and_missing_fields_separate() -> None:
    sample = dict(
        group="G02",
        lang="en",
        task="List cars.",
        data="P has 3 seats.",
        rule="Keep cars with 2 or more seats.",
        format="Only give IDs.",
        need_data="the available cars",
        need_rule="the selection rule",
    )
    full, plain, both, one = variants(sample)
    assert all(sample["rule"] in r["target"] for r in (full, plain))
    assert sample["format"] in full["target"] and sample["format"] not in plain["target"]
    assert "available cars" in both["target"] and "available cars" not in one["target"]
    assert sample["data"] in one["prompt"] and sample["data"] not in both["prompt"]
    assert all(r["split"] == "validation" for r in variants({**sample, "group": "G08"}))


def test_paired_comparison_rejects_missing_arms() -> None:
    rows = [
        dict(case=f"Q-{language}", mode=mode, flags=dict(passed=mode == "v2"))
        for mode in ("v1", "v2")
        for language in ("vi", "en")
    ]
    assert paired(rows)["delta_pp"] == 100
    with pytest.raises(ValueError, match="Missing arm"):
        paired(rows[:-1])
