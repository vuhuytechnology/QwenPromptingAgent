import random
from itertools import combinations

import pytest
from scripts.data.assemble_e5 import reconcile
from scripts.data.assign_e5 import owner, partner_item
from scripts.data.qa_e5 import validate_results

from domainprompt.data.e5_review import (
    components,
    grams,
    jaccard,
    lexical_edges,
    screen,
    shortlist,
)


def test_family_ownership_and_graph():
    a = {"origin": "dp25-v1", "family_id": "DP25-M001", "group_id": "DP25-M001-01"}
    assert owner(a) == owner(dict(a, group_id="DP25-M001-08"))
    assert owner(a) != owner(dict(a, family_id="DP25-M002"))
    ids = list("ABCD")
    assert list(components(ids, [("A", "B"), ("C", "B")]).values()) == ["A", "A", "A", "D"]


def test_lexical_matches_brute_force():
    rng = random.Random(42)
    rows = [grams("Cùng một cụm " + str(rng.randint(0, 20))) for _ in range(70)]
    for cutoff in (0.40, 0.85, 1.0):
        expected = {
            (i // 2, j // 2, jaccard(a, b))
            for (i, a), (j, b) in combinations(enumerate(rows), 2)
            if i // 2 != j // 2 and jaccard(a, b) >= cutoff
        }
        assert expected == set(lexical_edges(rows, cutoff))


def test_partner_redaction_precedes_scoring():
    p = partner_item(
        dict(
            group_id="EXT-G-00001",
            domain="general",
            action="clarify",
            source="original_synthetic",
            human_verified=False,
            vi={"prompt": "x@example.org"},
        ),
        "general",
        1,
    )
    assert p["withheld"] and "vi" not in p and p["issues"] == ["privacy_flag"]


def test_transitive_similarity_does_not_force_endpoint_removal():
    data = dict.fromkeys("ABCD")
    scores = {g: dict(translation=0.8) for g in data}
    edges = [
        dict(left=a, right=b, cosine=0.98, jaccard=0.5) for a, b in zip("ABC", "BCD", strict=True)
    ]
    assert shortlist(data, scores, edges, {"D"}) == {"B": "A"}


@pytest.mark.parametrize("case", ["missing", "duplicate", "approval", "wrong_owner", "quarantine"])
def test_handoff_rejected(case):
    a = dict(
        group_id="x",
        status="hold",
        issues=["privacy_flag"],
        method="withheld",
        note="Giữ riêng",
        human_verified=False,
    )
    batch = {"x": dict(withheld=True, issues=["privacy_flag"])}
    assert validate_results(batch, [a])["x"] == a
    invalid = dict(
        missing=[],
        duplicate=[a, a],
        approval=[dict(a, human_verified=True)],
        wrong_owner=[dict(a, group_id="y")],
        quarantine=[dict(a, status="clear", issues=[])],
    )
    with pytest.raises(ValueError):
        validate_results(batch, invalid[case])


def test_all_languages_and_batch_boundary():
    torch = pytest.importorskip("torch")
    n = 131
    names = [
        "".join(random.Random(i).choices("abcdefghijklmnopqrstuvwxyz", k=18))
        for i in range(2 * n + 1)
    ]
    v = torch.eye(2 * n + 1)
    v[260] = v[1]  # English of first versus Vietnamese of last across a tile.
    v[261] = v[260]
    v[-1] = v[5]
    pairs = [dict(group_id=str(i)) for i in range(n)]
    scores, edges = screen(v, pairs, [("pilot", names[-1])], names)
    assert len(edges) == 1 and edges[0]["en_vi"] == 1
    assert edges[0]["left"] == "0" and edges[0]["right"] == "130"
    assert scores[130]["translation"] == 1 and scores[130]["peer"] == "0"
    assert [s["group_id"] for s in scores if s["pilot_flag"]] == ["2"]


@pytest.mark.parametrize("unit", ["word", "minute"])
def test_cross_check_preserves_handoff_and_source(unit):
    original = dict(prompt=f"A 81-{unit} review.", target=f"Write a 81-{unit} review.")
    row = dict(origin="dp25-v1", action="rewrite", withheld=False, en=original)
    qa = dict(status="clear", issues=[], note="Đã kiểm.")
    reviewed, edits = reconcile({"x": row}, {"x": {}}, {"x": qa})
    assert original["prompt"].startswith("A 81") and qa["status"] == "clear"
    assert reviewed["x"]["status"] == "needs_review"
    assert edits["x"]["changes"] == dict(
        prompt=f"An 81-{unit} review.", target=f"Write an 81-{unit} review."
    )
    assert edits["x"]["human_verified"] is False


def test_combined_length_and_withheld():
    pairs = {"x": dict(origin="partner", withheld=False), "y": dict(withheld=True)}
    qa = {
        "x": dict(status="clear", issues=[], note=""),
        "y": dict(status="hold", issues=["privacy_flag"], note=""),
    }
    scores = {"x": dict(qwen=dict(vi=[340, 257], en=[260, 210]))}
    checked, edits = reconcile(pairs, scores, qa)
    assert not edits and checked["y"]["status"] == "hold"
    assert checked["x"]["issues"] == ["qwen_length"]
    with pytest.raises(ValueError, match="incomplete"):
        reconcile(pairs, scores, {"x": qa["x"]})
