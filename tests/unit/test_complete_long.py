"""Offline checks for the bilingual v2 supplement and selection order."""

import random
from collections import Counter, defaultdict

from scripts.data.complete_long import catalog, draw, table
from scripts.data.pack_complete import number_reason
from scripts.data.reconcile_long import digits
from scripts.data.release_complete import choose


def test_bilingual_decision_patterns() -> None:
    rng = random.Random(2242)
    counts = Counter()
    for card, details in catalog().items():
        if card[2] != 1:
            continue
        item = draw(card, details, "extended", rng)
        assert not item["human_verified"] and not item["approved_for_training"]
        assert item["state"] == "pending_review" and not item["approved_for_evaluation"]
        counts[item["action"]] += 1
        for field in ("prompt", "target"):
            assert digits(item["vi"][field]) == digits(item["en"][field]), card
        for lang in ("vi", "en"):
            prompt, target = item[lang]["prompt"], item[lang]["target"]
            if item["action"] == "rewrite":
                assert digits(prompt) == digits(target), card
            else:
                assert target.count("?") == 1 and target.endswith("?"), card
    assert counts == {"rewrite": 112, "clarify": 48}


def test_generated_count_constraints() -> None:
    rng = random.Random(11)
    for kind in ("return", "learning", "evidence", "calibration"):
        for _, total, first, second in table(kind, 30, rng):
            n, a, b = map(int, (total, first, second))
            if kind == "return":
                assert n >= a + b
            elif kind == "calibration":
                assert n >= a and 0 <= b <= 100
            else:
                assert n >= a >= b


def test_review_priority_distinguishes_missing_values_and_repetitions() -> None:
    def rank(source: str, label: str, action: str = "rewrite") -> int:
        fields = dict(prompt=source, target=label)
        record = dict(vi=fields, en=fields, action=action, notation_flags=["source_target"])
        return number_reason(record)[0]

    assert rank("12 2", "2") == 1
    assert rank("12 2", "12") == 2
    assert rank("12 12", "12") == 3
    assert rank("12 12", "?", "clarify") == 4


def test_keep_parent_then_new_delivery_then_fill_unoccupied_slots() -> None:
    a, b, blocked, pilot, near, fill, spare = (
        "DP25-01",
        "LP2-C-01",
        "LP2-C-02",
        "LP2-C-03",
        "LP2X-C-01",
        "LP2X-C-02",
        "LP2X-C-03",
    )
    rows = [
        dict(
            group_id=g,
            domain="cybersecurity",
            band="medium",
            action="rewrite",
            family_id=g,
            notation_flags=["value_change"] if g == blocked else [],
        )
        for g in (fill, near, b, blocked, a, pilot, spare)
    ]
    scores = {r["group_id"]: {"cosine": 0.85} for r in rows}
    edges = defaultdict(set, {near: {b}, b: {near}})
    limits = Counter({("cybersecurity", "medium", "rewrite"): 3})
    kept, status, gaps = choose(rows, scores, {pilot}, edges, limits)
    assert kept == {a, b, fill}
    assert not gaps
    assert status[near] == ("near", b)
    assert status[blocked][0] == "hold_filter"
    assert status[pilot][0] == "pilot"
    assert status[spare][0] == "reserve"
    assert len(status) == len(rows)
