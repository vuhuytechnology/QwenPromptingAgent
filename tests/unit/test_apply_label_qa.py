"""Case-level tests for the DP-011 review revision."""

import hashlib
import json

import pytest
from scripts.data.apply_label_qa import RIGHTS, apply_one


def example(status: str) -> tuple:
    row = dict(
        group_id="fixture",
        pattern_id="p",
        action="clarify",
        vi=dict(prompt="Lọc theo SLA", target="sLA nào?"),
        en=dict(prompt="Filter by SLA", target="Which SLA?"),
        missing="sLA nào?",
        **RIGHTS,
    )
    sha = hashlib.sha256(json.dumps(row, sort_keys=True, ensure_ascii=False).encode()).hexdigest()
    review = dict(group_id="fixture", status=status, sha256=sha, issues=["casing"], **RIGHTS)
    change = dict(**review, patch={"vi.target": "SLA nào?"}, proposed_lengths=dict(vi=7, en=3))
    return row, review, change


def test_hold_overrides_partial_fix() -> None:
    assert apply_one(*example("hold")) == (None, [])


def test_sync_without_changing_parent() -> None:
    row, review, change = example("edit")
    new, sync = apply_one(row, review, change)
    assert sync == ["missing"]
    assert new["vi"]["target"] == new["missing"] == "SLA nào?"
    assert row["vi"]["target"] == row["missing"] == "sLA nào?"
    assert all(new[k] is False for k in RIGHTS)


def test_drift_and_unapproved_fields_rejected() -> None:
    row, review, change = example("edit")
    with pytest.raises(ValueError, match="parent"):
        apply_one(dict(row, action="rewrite"), review, change)
    with pytest.raises(ValueError, match="proposal"):
        apply_one(row, review, dict(change, patch={"vi.prompt": "Changed"}))
    with pytest.raises(ValueError, match="permission"):
        apply_one(row, review, dict(change, approved_for_training=True))
    with pytest.raises(ValueError, match="edit"):
        apply_one(row, review, None)


def test_screened_does_not_accept_patches() -> None:
    row, review, change = example("screened")
    assert apply_one(row, review, None) == (row, [])
    with pytest.raises(ValueError, match="unexpected"):
        apply_one(row, review, change)
