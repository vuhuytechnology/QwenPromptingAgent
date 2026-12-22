"""Compare paired E02-v1 validation outputs, using score flags only."""

import argparse
import hashlib
import json
from collections import defaultdict
from pathlib import Path

import numpy as np
from scripts.evaluation.validation_penalty import RUN, validated

from domainprompt.training.inputs import ROOT, check, sha

BASE = ROOT / "experiments/E02_sft_qlora/E02_validation_penalty_20261222T142248+0700"
MODES = (1.1, 1.05, 1.0)
ALERTS = ("empty", "clipped", "sentence", "loop", "q_error", "numbers", "missing", "added")
METRICS = ("exact", "text_match", "numeric", "repeat4", "repeated", *ALERTS)


def paired(data: list[dict], new: float) -> dict:
    clusters = defaultdict(lambda: defaultdict(lambda: np.zeros(2, dtype=np.int64)))
    gains = losses = changes = 0
    for item in data:
        a, b = item[1.1], item[new]
        delta = b["exact"] - a["exact"]
        gains += delta > 0
        losses += delta < 0
        changes += a["digest"] != b["digest"]
        clusters[item["domain"]][item["block"]] += (delta, 1)
    rng = np.random.default_rng(42)
    sims = np.zeros((10000, 2), dtype=np.int64)
    for domain in sorted(clusters):
        counts = clusters[domain]
        vals = np.stack([counts[k] for k in sorted(counts)])
        sims += vals[rng.integers(len(vals), size=(len(sims), len(vals)))].sum(axis=1)
    sample = sims[:, 0] * 100 / sims[:, 1]
    return dict(
        gains=gains,
        losses=losses,
        changed=changes,
        delta_pp=100 * (gains - losses) / len(data),
        ci95=np.quantile(sample, [0.025, 0.975]).tolist(),
        ci975=np.quantile(sample, [0.0125, 0.9875]).tolist(),
    )


def counts(data: list[dict]) -> dict:
    section = {"n": len(data)}
    for m in MODES:
        sub = [x[m] for x in data]
        section[str(m)] = {k: sum(int(x[k]) for x in sub) for k in METRICS}
        section[str(m)]["mean_tokens"] = sum(x["length"] for x in sub) / len(sub)
    return section


def analyze(folder: Path) -> dict:
    meta = json.loads((folder / "plan.json").read_bytes())
    status = json.loads((folder / "complete.json").read_bytes())
    for name, digest in meta["hashes"].items():
        check(sha(ROOT / name) == digest, f"Source changed: {name}")
    results = folder / "metrics.jsonl"
    check(sha(results) == status["sha256"] and status["n"] == 384, "Metrics drift")
    fields = ("domain", "lang", "group_id", "block", "band", "action")
    old = {int(x["row_idx"]): x for x in validated("v1")}
    groups = defaultdict(set)
    for row in old.values():
        groups[row["domain"], row["band"], row["action"]].add(row["group_id"])

    def rank(gid: str) -> bytes:
        return hashlib.sha256(f"42|validation|{gid}".encode()).digest()

    cohort = {
        i: "AB"[j] for bucket in groups.values() for j, i in enumerate(sorted(bucket, key=rank)[:2])
    }
    idx = {
        i: dict({k: v[k] for k in fields}, phase=cohort[v["group_id"]])
        for i, v in old.items()
        if v["group_id"] in cohort
    }
    check(len(idx) == 128 and len(groups) == 32, "Sample")
    for row in map(json.loads, results.read_bytes().splitlines()):
        item = idx[row["idx"]]
        m = row["factor"]
        check(m in MODES and m not in item and item["phase"] == row["phase"], "Pairing")
        row["numbers"] = row["added"] or row["missing"]
        row["repeated"] = row["loop"] or row["sentence"]
        item[m] = row
    data = list(idx.values())
    check(all(all(m in q for m in MODES) for q in data), "Incomplete")
    check(
        len({(x["block"], x["domain"]) for x in data}) == len({x["block"] for x in data}), "Block"
    )
    all_counts = counts(data)
    strata = {
        k: {v: counts([x for x in data if x[k] == v]) for v in sorted({x[k] for x in data})}
        for k in ("lang", "band", "action", "phase", "domain")
    }
    comparisons = {}
    for m in MODES[1:]:
        test = paired(data, m)
        test["worse_alerts"] = [k for k in ALERTS if all_counts[str(m)][k] > all_counts["1.1"][k]]
        test["better_both"] = all(
            v[str(m)]["exact"] > v["1.1"]["exact"] for v in strata["phase"].values()
        )
        test["eligible"] = test["better_both"] and test["ci975"][0] > 0 and not test["worse_alerts"]
        comparisons[str(m)] = test
    return dict(
        overall=all_counts,
        strata=strata,
        comparisons=comparisons,
        previous_agreement=sum(x[1.1]["prior_match"] for x in data if x["phase"] == "A"),
        blocks=len({x["block"] for x in data}),
        script=sha(Path(__file__)),
        validation_reference=sha(RUN / "tf_validation_v1.csv"),
        metrics=sha(results),
        plan=sha(folder / "plan.json"),
        complete=sha(folder / "complete.json"),
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("attempt")
    folder = BASE / parser.parse_args().attempt
    check(folder.resolve().parent == BASE, "Attempt")
    report = analyze(folder)
    target = folder / "summary.json"
    text = json.dumps(report, indent=2, allow_nan=False) + "\n"
    if target.exists():
        check(target.read_text(encoding="utf-8") == text, "Unexpected report drift")
    else:
        with target.open("x", encoding="utf-8") as f:
            f.write(text)
    print(report["overall"], report["comparisons"], report["previous_agreement"])
