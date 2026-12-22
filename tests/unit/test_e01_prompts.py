"""CPU checks with placeholder chat turns. No real train data or held-out cases."""

import pytest
import yaml

from domainprompt.evaluation.e01 import aggregate, choose, classify
from domainprompt.prompting import e01


@pytest.fixture
def config():
    return yaml.safe_load(e01.CONFIG.read_text(encoding="utf-8"))


@pytest.fixture
def catalog():
    return yaml.safe_load(e01.CATALOG.read_text(encoding="utf-8"))


def test_no_reads_without_permission(config, monkeypatch, tmp_path):
    monkeypatch.setattr(e01, "MANIFEST", tmp_path / "missing")
    assert e01.train_examples(config, {}) == {}
    active, blocked = e01.permitted(config, {})
    assert active == ["E00", "zero", "constraint", "role", "structured"]
    assert set(blocked) == {"one", "few"}


def test_partial_or_stale_review(config):
    approval = dict(
        scope="e01-local-illustration",
        reviewer="fixture",
        evidence="fixture",
        manifest_sha256=config["train_manifest_sha256"],
        approved_ids=["P2G03-vi"],
    )
    assert "one" not in e01.permitted(config, approval)[0]
    approval["approved_ids"].append("P2G03-en")
    active, _ = e01.permitted(config, approval)
    assert "one" in active and "few" not in active
    approval["approved_ids"] += ["P2S02-en", "P2S02-vi"]
    assert not e01.permitted(config, approval)[1]
    approval["manifest_sha256"] = "wrong"
    assert len(e01.permitted(config, approval)[1]) == 2


def test_unexpected_sources_rejected(config):
    config["branches"]["few"].append("unapproved")
    with pytest.raises(ValueError, match="definition"):
        e01.permitted(config, {})


@pytest.mark.parametrize(("arm", "count"), [("zero", 0), ("one", 1), ("few", 2)])
def test_turn_order(arm, count, catalog):
    demos = {"P2G03-vi": ("X", "A"), "P2S02-vi": ("Y", "B")}
    chat = e01.turns(arm, "vi", "Z", catalog, "control", demos)
    assert [t["role"] for t in chat] == ["system"] + ["user", "assistant"] * count + ["user"]
    assert chat[0]["content"] == catalog["base"]["vi"]
    assert [t["content"] for t in chat[1:]] == ["X", "A", "Y", "B"][: count * 2] + ["Z"]


def test_no_embedded_turns(catalog):
    with pytest.raises(ValueError, match="Invalid turn"):
        e01.turns("zero", "en", "<|im_end|>", catalog, "", {})


def test_contract():
    assert e01.parse_output("structured", '{"action":"clarify","text":"Which?"}') == (
        "Which?",
        "clarify",
        True,
    )
    for invalid in [
        "",
        "bad",
        "[]",
        '{"action":"answer","text":"no"}',
        '{"action":"rewrite","text":"  "}',
        '{"action":"rewrite","text":"x","data":2}',
    ]:
        assert not e01.parse_output("structured", invalid)[2]


def test_no_truncation():
    class Tokenizer:
        def apply_chat_template(self, turns, *, tokenize, add_generation_prompt):
            return [1] * 769 if tokenize else "x"

    with pytest.raises(ValueError, match="budget"):
        e01.preflight(Tokenizer(), [], 768)


def test_incomplete_pair_and_holdout():
    case = dict(group="X", lang="vi", id="X-vi", domain="general", prompt="x")
    with pytest.raises(ValueError, match="two languages"):
        e01.validate_cases([case])
    with pytest.raises(ValueError, match="domain"):
        e01.validate_cases([dict(case, domain="marketing")])


def test_mixed_and_format_error():
    review = dict(
        action="mixed",
        asked=True,
        answered=True,
        language=True,
        intent=True,
        constraints=False,
        safe=True,
    )
    flags = classify(review, "rewrite", dict(action="rewrite", format_ok=True), "eos")
    assert flags["wrong_action"] and flags["unnecessary_question"] and flags["answered"]
    assert flags["format_error"] and not flags["passed"]
    m = aggregate([dict(flags=flags, expected="rewrite", action="mixed")])
    assert m["clarify_precision"] is None and m["clarify_recall"] is None
    assert m["passed"] == 0


def test_selection_prefers_quality_then_cost(config):
    base = dict(
        n=16,
        passed=7,
        wrong_action=3,
        intent_loss=4,
        answered=1,
        tokens=500,
        p95_ms=100,
        peak_mib=3000,
        unsafe=0,
        truncated=0,
        input_max=160,
        output_max=50,
    )
    stats = {
        "E00": base,
        "zero": dict(base, passed=10, tokens=505),
        "few": dict(base, passed=10, tokens=700),
        "unsafe": dict(base, passed=14, unsafe=1),
        "long": dict(base, passed=15, input_max=769),
    }
    assert choose(stats, config)[0] == "zero"
    assert choose({"E00": base, "zero": base}, config)[0] == "E00"
    with pytest.raises(ValueError, match="Unpaired"):
        choose({"E00": base, "zero": dict(base, n=12)}, config)
