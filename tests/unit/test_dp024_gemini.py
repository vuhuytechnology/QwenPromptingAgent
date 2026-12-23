"""Unit tests for DP024 independent bilingual evaluation helpers and suite invariants."""

from scripts.evaluation.dp024_gemini_independent import CASES, RUBRIC, validate_suite
from scripts.evaluation.score_dp024_gemini import (
    classify_block,
    classify_change,
    is_layout_only,
    paired_cluster_bootstrap,
)

from domainprompt.retrieval.e03 import read


def test_suite_invariants() -> None:
    summary = validate_suite(read(CASES), read(RUBRIC))
    assert summary["groups"] == 48
    assert summary["cases"] == 96
    assert summary["long_cases"] == 32
    assert summary["tricky_no_ask_cases"] == 8
    assert summary["tricky_privacy_cases"] == 8
    assert summary["standard_explicit_unmatched_by_rule"] == []


def test_layout_only_detection() -> None:
    prompt = "Please rewrite this notice for residents. Keep it under 50 words."
    reformatted = "Rewrite this notice for residents.\n- Keep it under 50 words."
    assert is_layout_only(prompt, reformatted) is True
    assert is_layout_only(prompt, prompt) is False
    assert is_layout_only(prompt, "Draft a 50-word notice for apartment residents.") is False


def test_change_and_block_classification() -> None:
    assert classify_change(False, True, True, False) == "same_pass"
    assert classify_change(True, False, True, True) == "layout_only_gain"
    assert classify_change(True, True, True, True) == "layout_only_same_pass"
    assert classify_change(True, False, True, False) == "content_fix"
    assert classify_change(True, True, False, False) == "regression"
    assert classify_block("review", "p") == "blocked_true"
    assert classify_block("review", "-") == "blocked_false"
    assert classify_block("model", "p") == "not_blocked"


def test_paired_cluster_bootstrap_deterministic_and_zero() -> None:
    deltas = {"G1-vi": 0, "G1-en": 0, "G2-vi": 0, "G2-en": 0}
    domains = {"G1": "general", "G2": "software_engineering"}
    zero = paired_cluster_bootstrap(deltas, domains, n_boot=500, seed=42)
    assert zero["delta_pp"] == 0.0
    assert zero["ci95_pp"] == [0.0, 0.0]
    assert zero["p"] == 1.0

    mixed = {"G1-vi": 1, "G1-en": 1, "G2-vi": 0, "G2-en": -1}
    r1 = paired_cluster_bootstrap(mixed, domains, n_boot=1000, seed=42)
    r2 = paired_cluster_bootstrap(mixed, domains, n_boot=1000, seed=42)
    assert r1 == r2
    assert r1["fail_to_pass_count"] == 2
    assert r1["pass_to_fail_count"] == 1
    assert r1["delta_pp"] == 25.0
