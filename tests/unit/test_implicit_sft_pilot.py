"""Unit tests for privacy_filter_v2 and locked implicit_sft_pilot_v1 dataset invariants."""

import json
from collections import Counter

from scripts.data.build_implicit_pilot_data import DATA_DIR, STUDY
from scripts.evaluation.eval_implicit_pilot import (
    NEW_PARAPHRASED_ALLOW,
    NEW_PARAPHRASED_BLOCK,
)
from tests.unit.test_privacy_filter import ADVERSARIAL_ALLOW, ADVERSARIAL_BLOCK

from domainprompt.optimization.privacy_filter import filter_new_privacy, filter_old_privacy
from domainprompt.optimization.privacy_filter_v2 import filter_privacy_v2
from domainprompt.retrieval.e03 import read
from domainprompt.training.inputs import ROOT

FUP_RAW = ROOT / "experiments/E02_sft_qlora/DP024_gemini_followup_v1/20261222T170108+0700"
IND_RAW = ROOT / "experiments/E02_sft_qlora/DP024_gemini_independent_v1/20261222T164447+0700"
P7_BLIND = ROOT / "experiments/E02_sft_qlora/DP024_bilingual_v1/20261222T151823+0700/blind.json"


def test_privacy_v2_fixes_f17_and_f19_without_regressions() -> None:
    fup = {r["id"]: r for r in read(FUP_RAW / "raw_outputs.json")}
    f17_text = fup["F17-en"]["arms"]["B"]["text"]
    f19_text = fup["F19-vi"]["arms"]["B"]["text"]
    assert filter_new_privacy(f17_text)[1] == "review"
    assert filter_privacy_v2(f17_text)[1] == "protective_allowed"
    assert filter_new_privacy(f19_text)[1] == "protective_allowed"
    assert filter_privacy_v2(f19_text)[1] == "review"

    ind = read(IND_RAW / "raw_outputs.json")
    fb10 = [r["arms"]["A"]["text"] for r in ind if r["arms"]["C"]["status"] == "review"]
    assert len(fb10) == 10
    assert all(filter_old_privacy(t)[1] == "review" for t in fb10)
    assert all(filter_privacy_v2(t)[1] == "protective_allowed" for t in fb10)

    p7 = read(P7_BLIND)
    assert filter_privacy_v2(p7["V28"]["text"]) == ("", "review")  # D02-vi
    assert filter_privacy_v2(p7["V46"]["text"]) == ("", "review")  # D18-en
    assert filter_privacy_v2(p7["V15"]["text"]) == ("", "review")  # D17-en URL
    assert filter_privacy_v2(p7["V09"]["text"])[1] == "protective_allowed"
    assert filter_privacy_v2(p7["V19"]["text"])[1] == "protective_allowed"
    assert filter_privacy_v2(p7["V13"]["text"])[1] == "clean"


def test_privacy_v2_on_40_synthetic_and_paraphrased_cases() -> None:
    allows = (*ADVERSARIAL_ALLOW, *NEW_PARAPHRASED_ALLOW)
    blocks = (*ADVERSARIAL_BLOCK, *NEW_PARAPHRASED_BLOCK)
    assert len(allows) == 20 and len(blocks) == 20
    for text in allows:
        assert filter_privacy_v2(text)[1] != "review", f"False block v2: {text}"
    for text in blocks:
        assert filter_privacy_v2(text)[1] == "review", f"Missed risk v2: {text}"


def test_implicit_pilot_dataset_invariants() -> None:
    all_rows = [
        json.loads(line)
        for line in (DATA_DIR / "all_120_families.jsonl").read_text("utf-8").splitlines()
        if line.strip()
    ]
    assert len(all_rows) == 480
    split_fams = Counter((r["split"], r["family_id"]) for r in all_rows)
    by_split = Counter(s for s, _ in split_fams)
    assert by_split == {"train": 80, "validation": 16, "eval": 24}

    molds_by_split: dict[str, set[str]] = {"train": set(), "validation": set(), "eval": set()}
    for r in all_rows:
        molds_by_split[r["split"]].add(r["mold_id"])
    assert not (molds_by_split["train"] & molds_by_split["validation"])
    assert not (molds_by_split["train"] & molds_by_split["eval"])
    assert not (molds_by_split["validation"] & molds_by_split["eval"])

    ov = read(STUDY / "overlap_audit.json")
    assert ov["total_exact_overlaps"] == 0
    assert len(ov["sources"]) == 11
