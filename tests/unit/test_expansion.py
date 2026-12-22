import pytest
from scripts.data.check_partner import validate_group
from scripts.data.review_expansion import priority

from domainprompt.data.expansion import check_pair, patterns, public_topics


@pytest.mark.parametrize(
    ("prompt", "target", "clarify", "error"),
    [
        ("List 3 tasks", "List 5 clear tasks.", False, "numbers"),
        ("No examples", "Give examples.", False, "negation"),
        ("Missing text", "Where? When?", True, "question"),
        ("Test {x}", "Test the text.", False, "marker"),
        ("Test name@example.org", "Check this.", False, "content"),
        ("Mix", "Marketing", False, "content"),
        ("repeat", "Repeat.", False, "unchanged"),
    ],
)
def test_candidate_guard(prompt, target, clarify, error):
    with pytest.raises(ValueError, match=error):
        check_pair("fixture", prompt, target, clarify)


def test_pattern_contract():
    frames = patterns()
    assert sum(map(len, frames.values())) == 108
    for bucket in frames.values():
        for _, _, forms in bucket:
            assert len(forms) == 4
            assert all("{x}" in part for part in forms)


def test_data_read_as_text(tmp_path):
    path = tmp_path / "modules.txt"
    path.write_text('raise RuntimeError()\n"json",\n"crypt",', encoding="utf-8")
    assert [item[3] for item in public_topics("python", path)] == ["json"]


def test_both_languages_in_triage():
    low = dict(dev_cosine=0.8, cross_cosine=0.95)
    high = dict(dev_cosine=0.90, cross_cosine=0.97)
    assert priority([low, low]).startswith("1")
    assert priority([low, dict(high, dev_cosine=0.89)]).startswith("2")
    assert priority([high, low]).startswith("3")


def test_partner_has_no_approval():
    row = dict(
        group_id="EXT-G-00001",
        domain="general",
        subdomain="text",
        source="original_synthetic",
        human_verified=False,
        author="fixture",
        rule="ask",
        intent="summary",
        difficulty="easy",
        action="clarify",
        missing="văn bản",
        vi=dict(prompt="Tóm tắt đoạn này", target="Bạn gửi đoạn cần tóm tắt được không?"),
        en=dict(prompt="Summarize this", target="Can you provide the text to summarize?"),
    )
    validate_group(row, "general")
    with pytest.raises(ValueError, match="scope"):
        validate_group(dict(row, human_verified=True), "general")
