"""Synthetic counterexamples for the Phase 2 gates. No model or dataset downloads."""

import json

import numpy as np
import pytest

from domainprompt.data.leakage import compare
from domainprompt.data.phase2 import (
    check_content,
    normalized,
    read_config,
    records,
    validate,
    validators,
)
from domainprompt.data.review import workbook


@pytest.fixture
def settings():
    return read_config("datasets/phase02.yaml")


@pytest.fixture
def group():
    return dict(
        group_id="P2G99",
        domain="general",
        subdomain="sound",
        difficulty="easy",
        rule="Không ví dụ",
        intent="Giải thích tiếng vang",
        missing=None,
        vi=dict(
            prompt="Nói về tiếng vang trong 2 câu, không ví dụ.",
            target="Giải thích tiếng vang trong 2 câu. Không nêu ví dụ.",
        ),
        en=dict(
            prompt="Explain echoes in 2 sentences, no examples.",
            target="Use 2 sentences to explain echoes without examples.",
        ),
    )


def test_normalization():
    assert normalized("THƯ VIỆN!") == normalized("  thư   viện ")
    assert normalized("ca") != normalized("cá")


@pytest.mark.parametrize(
    ("field", "value", "error"),
    [
        ("target", "Use 3 sentences without examples.", "numbers"),
        ("target", "Use 2 sentences with examples.", "negation"),
        ("prompt", "Explain 2 examples for sample@example.invalid.", "PII"),
        ("prompt", "Plan 2 ad campaign themes.", "marketing"),
        ("target", "Viết 2 câu không ví dụ.", "language"),
    ],
)
def test_rejections(group, settings, field, value, error):
    group["en"][field] = value
    with pytest.raises(ValueError, match=error):
        check_content(group, "train", settings["domains"])


def test_ood_only(group, settings):
    group.update(group_id="P2O88", domain="marketing")
    for split in ("validation", "train", "test"):
        with pytest.raises(ValueError, match="holdout"):
            check_content(group, split, settings["domains"])
    check_content(group, "ood", settings["domains"])


def test_schema_lineage_and_null_target(group, settings):
    group.update(missing="Thông tin thiếu")
    group["vi"]["target"] = "Bạn muốn giới hạn bao nhiêu câu?"
    raw, row, link = records(group, "vi", "train", settings, "example", "v0")
    assert link["parent_id"] == raw["id"] and link["id"] == row["id"]
    assert not row["human_verified"] and not link["approved_for_training"]
    assert row["optimized_prompt"] is None and len(row["clarification_questions"]) == 1
    schema = validators()
    validate(schema["optimized_prompt"], row)
    row["optimized_prompt"] = "X"
    with pytest.raises(ValueError, match="schema"):
        validate(schema["optimized_prompt"], row)
    raw["created_at"] = "2026-13-42"
    with pytest.raises(ValueError, match="schema"):
        validate(schema["raw_prompt"], raw)


def test_cross_split_and_exact(settings):
    params = settings["audit"]
    texts = [("A", "train", "one"), ("A", "test", "two")]
    with pytest.raises(ValueError, match="group leakage"):
        compare(texts, [], np.eye(2), params)
    with pytest.raises(ValueError, match="exact overlap"):
        compare(texts[:1], [("MBPP-0", "MBPP", "ONE!")], np.eye(2), params)


def test_hidden_values_are_not_in_report(settings):
    texts = [("A", "train", "first"), ("B", "test", "second")]
    result = compare(texts, [], np.array([[1.0, 0.0], [0.89, 0.456]]), settings["audit"])
    assert result["review"][0]["bucket"] == "across"
    assert "second" not in json.dumps(result)


def test_preserves_user_review(tmp_path, settings, monkeypatch):
    monkeypatch.setattr("domainprompt.data.review.ROOT", tmp_path)
    path = tmp_path / "reports/Phase02_Review_p2-rc1.xlsx"
    path.parent.mkdir()
    path.write_bytes(b"user edits")
    with pytest.raises(ValueError, match="review copy exists"):
        workbook(settings, {}, "example", [])
    assert path.read_bytes() == b"user edits"
