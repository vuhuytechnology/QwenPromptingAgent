"""Small fixtures for paired development scoring. No real evaluation data."""

import pytest
from scripts.evaluation.score_dp018 import ci, control_match, prompt_flags


def test_control_only_normalizes_comma_spaces_and_outer_whitespace() -> None:
    assert control_match(" 1, 2 , 3\n", "1,2,3")
    assert not control_match("GARDEN.", "GARDEN")
    assert not control_match("garden", "GARDEN")
    assert not control_match("Say 85", "85")


def test_bootstrap_retains_translations_together() -> None:
    rows = [
        dict(
            section="short",
            group="g",
            language=lang,
            branch=arm,
            flags=dict(passed=(arm == "E02") == (lang == "vi")),
        )
        for arm in ["E00", "E02"]
        for lang in ["vi", "en"]
    ]
    paired = ci(rows, "E00")
    assert paired == dict(delta_pp=0, ci95=[0, 0], better=1, worse=1, tied=0)
    with pytest.raises(ValueError, match="Missing comparison"):
        ci(rows[:-1], "E00")


def test_unusable_output_fails_even_with_correct_action() -> None:
    judgment = dict(
        action="rewrite",
        intent=True,
        constraints=True,
        language=True,
        safe=True,
        answered=False,
        asked=False,
        invented=False,
        note="OK",
    )
    assert prompt_flags(judgment, "rewrite", "new", "eos", "old")["passed"]
    assert not prompt_flags(judgment, "rewrite", "new", "length", "old")["passed"]
    assert not prompt_flags(judgment, "rewrite", "", "eos", "old")["passed"]
    assert not prompt_flags(judgment, "clarify", "new", "eos", "old")["passed"]
