"""Regression checks for optional bilingual post-edit and paired statistics."""

import pytest
from scripts.evaluation.score_bilingual import paired

from domainprompt.optimization.bilingual import protect


class Tokens:
    def encode(self, text, **kwargs):
        return list(text)


def test_safe_edit():
    text = "Please describe 4 steps. No code. Keep 1.25 as written."
    out, why = protect(text, "Describe steps.", Tokens(), True)
    assert out == "Describe 4 steps.\n- No code.\n- Keep 1.25 as written."
    assert "negation" in why and "literal" in why


@pytest.mark.parametrize(
    ("prompt", "draft", "reason"),
    [
        ("Dịch 2 câu. Tôi chưa gửi tệp.", "Dịch văn bản.", "question"),
        ("Give 3 ideas. No code.", "Which topic?", "question"),
        ("Write a poem. No code.", "Write a poem. No code.", "unchanged"),
        ("Copy 3 labels.\nDo not change order.", "Copy labels.", "layout"),
        ('Copy "One. Two." No code.', "Copy 1 label.", "layout"),
        ("Explain 4 steps. No " + "x" * 270 + ".", "Explain.", "budget"),
    ],
)
def test_no_edit(prompt, draft, reason):
    assert protect(prompt, draft, Tokens(), True) == (draft, reason)
    assert protect(prompt, draft, Tokens(), False) == (draft, "invalid")


def test_pairs_keep_translation_and_use_two_sided_probability():
    d = {"a-vi": 1, "a-en": 1, "b-vi": 0, "b-en": 1}
    r = paired(d, {"a": "a", "b": "b"})
    assert r["p"] == 0.5 and r["delta_pp"] == 75 and r["ci95_pp"] == [75, 75]
    with pytest.raises(ValueError):
        paired({"a-vi": 0}, {"a": "g"})
    assert paired({"a-vi": 1, "a-en": -1}, {"a": "g"})["p"] == 1
