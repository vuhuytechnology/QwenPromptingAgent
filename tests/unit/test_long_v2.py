"""Small local fixtures for the long-v2 review pipeline."""

import random
from collections import Counter, defaultdict

import pytest
from scripts.data.apply_long_repairs import apply, residual
from scripts.data.assign_long_v2 import assigned
from scripts.data.extend_long import bank, make
from scripts.data.reconcile_long import choose, digits
from scripts.data.release_long_v2 import pick
from scripts.data.screen_long_v2 import short_cases


def test_no_edge_survives_and_endpoints_not_collapsed() -> None:
    links = {"a": {"b"}, "b": {"c", "a"}, "c": {"b"}}
    chosen, blocked = choose({k: dict(cosine=0.99) for k in links}, links)
    assert chosen == {"a", "c"} and blocked["b"] in chosen


def test_hold_and_manual_assignments() -> None:
    row = dict(group_id="LP1-M-00003", state="numbers", flags=[])
    assert assigned(row)
    for gid in ("LP1-M-00067", "LP1-C-00191", "DP25-C0001", "LP1-S-00500"):
        assert not assigned(dict(row, group_id=gid))
    assert not assigned(dict(row, flags=["pilot"]))
    assert not assigned(dict(row, state="hold"))


def test_cross_check_returns_and_fields() -> None:
    row = dict(
        group_id="LP1-C-00002",
        input_sha256="pin",
        action="rewrite",
        state="numbers",
        flags=["digits_vi_en"],
        vi=dict(prompt="Xếp 19 mục", target="Xếp 19 mục theo mã"),
        en=dict(prompt="Sort the items", target="Sort 19 items by code"),
    )
    assert "review_multidigit" in residual(row)
    change = dict(
        group_id=row["group_id"],
        input_sha256="pin",
        decision="fixed",
        patch={"en.prompt": "Sort 19 items"},
        changed_fields=["en.prompt"],
        reason="missing count",
    )
    with pytest.raises(ValueError):
        apply(row, dict(change, input_sha256="other"))
    with pytest.raises(ValueError):
        apply(row, dict(change, changed_fields=["domain"], patch={"domain": "general"}))
    apply(row, change)
    assert residual(row) == []


def test_pilot_and_near_suppression() -> None:
    ids = ["LP2-S-00001", "LP2-S-00002", "LP2-S-00003"]
    rows = {g: dict(domain="software_engineering", band="medium", action="clarify") for g in ids}
    links = defaultdict(set, {ids[0]: {ids[1]}, ids[1]: {ids[0]}})
    scores = {g: dict(cosine=0.98) for g in ids}
    selection, why, left = pick(
        rows, scores, links, {ids[2]}, Counter({("software_engineering", "medium", "clarify"): 2})
    )
    assert selection == {ids[0]} and why[ids[2]][0] == "pilot"
    assert why[ids[1]] == ("near", ids[0]) and sum(left.values()) == 1


def test_new_scenarios_preserve_numbers() -> None:
    deck = bank()
    assert len(short_cases()) >= 30
    rng = random.Random(91)
    for card, details in deck.items():
        if card[2] != 1:
            continue
        r = make(card, details, "extended", rng)
        for field in ("prompt", "target"):
            assert digits(r["vi"][field]) == digits(r["en"][field])
        for lang in ("vi", "en"):
            if r["action"] == "clarify":
                assert r[lang]["target"].count("?") == 1
            else:
                assert digits(r[lang]["prompt"]) == digits(r[lang]["target"])
