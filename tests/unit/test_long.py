"""CPU-only checks with fictional inputs. No access to held-out sets or checkpoints."""

import random
from copy import deepcopy

import pytest
from scripts.data.check_long import validate_pair
from scripts.data.make_long import eligible

from domainprompt.data.long_cases import LANGS, catalog, draft, spec
from domainprompt.data.long_text import text_case


def test_distribution() -> None:
    conf = spec()
    assert not conf["approved_for_training"] and not conf["approved_for_evaluation"]
    assert set(conf["owners"]["codex"]).isdisjoint(conf["owners"]["gemini_neon"])
    assert set(conf["quotas"]) == set(sum(conf["owners"].values(), []))
    assert {sum(q.values()) for q in conf["quotas"].values()} == {3750}
    assert [
        sum(q[k] for q in conf["quotas"].values())
        for k in ("reuse", "short", "medium", "long", "extended")
    ] == [4429, 71, 4500, 3750, 2250]
    bounds = [i for a, b in conf["bands"].values() for i in range(a, b + 1)]
    assert bounds == list(range(10, 641))


@pytest.mark.parametrize("action", ["rewrite", "clarify"])
@pytest.mark.parametrize("band", ["medium", "long", "extended"])
@pytest.mark.parametrize("style", ["table", "text"])
def test_mirrored_tasks(action: str, band: str, style: str) -> None:
    rng = random.Random(42)
    produce = draft if style == "table" else text_case
    for key, data in catalog().items():
        for _ in range(20):
            row = produce(data, key, band, action, rng)
            if eligible(row):
                break
        row["group_id"] = f"LP1-{data['code']}-00001"
        validate_pair(row, row["domain"], 1)
        assert row["action"] == action and row["band"] == band
        if action == "clarify":
            assert all(row[k]["target"].endswith("?") for k in LANGS)
        assert row["human_verified"] is False


def test_mismatches_block_review_export() -> None:
    row = text_case(catalog()["tests"], "tests", "extended", "rewrite", random.Random(8))
    row["group_id"] = "LP1-S-00001"
    domain = "software_engineering"
    validate_pair(row, domain, 1)
    bad = deepcopy(row)
    bad["vi"]["target"] += " 987"
    assert not eligible(bad)
    bad = deepcopy(row)
    bad["en"]["target"] = bad["en"]["target"].replace("return ", "yield ")
    with pytest.raises(ValueError, match="code changed"):
        validate_pair(bad, domain, 1)
    bad = deepcopy(row)
    bad["human_verified"] = True
    with pytest.raises(ValueError, match="provenance"):
        validate_pair(bad, domain, 1)
    with pytest.raises(ValueError, match="id/domain"):
        validate_pair(row, domain, 2)
    with pytest.raises(ValueError, match="id/domain"):
        validate_pair(row, "machine_learning", 1)
