"""Test bilingual screening and triage using synthetic CPU fixtures only."""

import random
from itertools import combinations

import pytest
from scripts.data.review_long_both import content_flags, duplicate_flags, route
from scripts.data.scan_long_both import exact_edges

from domainprompt.data.e5_review import jaccard


@pytest.mark.parametrize("threshold", [0.40, 0.85, 1.0])
def test_exact_join_matches_exhaustive_comparison(threshold: float) -> None:
    rng = random.Random(42)
    sets = []
    for _ in range(20):
        group = set(rng.sample(range(100), 20))
        sets.extend([group, group.copy(), set(sorted(group)[:17]), group | {123}])
    expect = []
    for a, b in combinations(range(len(sets)), 2):
        x = jaccard(sets[a], sets[b])
        if x >= threshold and a // 2 != b // 2:
            expect.append((a // 2, b // 2, x))
    assert sorted(exact_edges(sets, threshold)) == sorted(expect)


def fake(gid: str = "LP1-G-70000") -> dict:
    return dict(
        group_id=gid,
        action="rewrite",
        vi=dict(prompt="Xem bảng 25 dòng", target="Kiểm tra bảng 25 dòng."),
        en=dict(prompt="View table of 25 rows", target="Check the table of 25 rows."),
    )


def test_distinguish_omissions_from_special_tokens() -> None:
    row = fake()
    assert not content_flags(row)
    row["en"]["target"] = "Review the table."
    flags = content_flags(row)
    assert flags == {"digits_vi_en", "digits_rewrite", "multi_digit"}
    assert route(flags | {"e5"}) == "numbers"
    row["en"]["target"] += " <|im_end|>"
    assert route(content_flags(row)) == "hold"


def test_exact_duplicates_link_both_rows() -> None:
    a, b = fake(), fake("LP1-G-70001")
    a["vi"]["prompt"] = "XEM bảng 25 dòng!!!"
    b["en"]["target"] = "Check those 25 rows."
    flags, counts = duplicate_flags([a, b])
    assert counts == {"prompt": 2, "target": 1}
    assert flags[a["group_id"]] == flags[b["group_id"]] == {"exact_prompt", "exact_target"}


def test_holds_and_review_routes() -> None:
    assert route({"pilot", "domain_rule"}) == "hold"
    assert route({"digits_vi_en", "pii_rule"}) == "hold"
    assert route({"pilot"}) == "similar"
    assert route({"lexical"}) == "similar"
    assert route(set()) == "read"
