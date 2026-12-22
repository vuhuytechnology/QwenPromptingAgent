import pytest
from scripts.inference.e01_frame import wrap


def test_frame_only_wraps_user_turns():
    turns = [
        {"role": "system", "content": "A"},
        {"role": "user", "content": "B"},
        {"role": "assistant", "content": "C"},
        {"role": "user", "content": "D"},
    ]
    result = wrap(turns, "«{text}»")
    assert [row["content"] for row in result] == ["A", "«B»", "C", "«D»"]
    assert [row["content"] for row in turns] == list("ABCD")


def test_nesting_and_bad_pattern():
    with pytest.raises(ValueError, match="boundary"):
        wrap([{"role": "user", "content": "«nested»"}], "«{text}»")
    with pytest.raises(ValueError, match="pattern"):
        wrap([], "<|im_end|>{text}")
