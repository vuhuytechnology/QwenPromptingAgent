"""Paired descriptive estimates on two internal development cohorts."""

import argparse
import re
from collections import Counter, defaultdict
from pathlib import Path

import numpy as np
from scripts.inference.bilingual import CASES, DIGEST, STUDY

from domainprompt.retrieval.e03 import create, read
from domainprompt.training.inputs import ROOT, check, sha

PREVIOUS = ROOT / "experiments/E04_qlora_rag/validation_v1/20261222T150654+0700/summary.json"


def paired(deltas: dict[str, int], domains: dict[str, str]) -> dict:
    groups = defaultdict(list)
    for uid in sorted(deltas):
        group = uid.rsplit("-", 1)[0]
        groups[group].append(deltas[uid])
    strata = defaultdict(list)
    ways = Counter({0: 1})
    for group, vals in groups.items():
        check(len(vals) == 2 and all(group + "-" + lang in deltas for lang in ("vi", "en")), "Pair")
        weight = sum(vals)
        strata[domains[group]].append(weight)
        counts = Counter()
        for s, n in ways.items():
            counts[s + weight] += n
            counts[s - weight] += n
        ways = counts
    rng = np.random.default_rng(42)
    sims = np.zeros(10000)
    for values in strata.values():
        sims += rng.choice(values, size=(10000, len(values))).sum(axis=1)
    n = len(deltas)
    observed = sum(deltas.values())
    return dict(
        n=n,
        clusters=len(groups),
        delta_pp=100 * observed / n,
        ci95_pp=np.percentile(sims * 100 / n, [2.5, 97.5]).tolist(),
        p=sum(v for s, v in ways.items() if abs(s) >= abs(observed)) / sum(ways.values()),
        wins=[k for k, v in deltas.items() if v == 1],
        losses=[k for k, v in deltas.items() if v == -1],
    )


def previous() -> dict:
    check(
        sha(PREVIOUS) == "32f24da7e143520f9e8850197ea9888c83e3ff1fc95ce4bc417a45e763260eeb",
        "E04 source",
    )
    arms = defaultdict(dict)
    for v in read(PREVIOUS)["rows"]:
        arms[v["arm"]][v["case"]] = int(v["passed"])
    comparisons = {}
    for a, b in (("e04", "e02"), ("e04", "e03"), ("e03", "e00")):
        comparisons[a + "-" + b] = paired(
            {k: v - arms[b][k] for k, v in arms[a].items()},
            {k.split("-")[0]: "all" for k in arms[a]},
        )
    adj = 0
    for i, c in enumerate(sorted(comparisons.values(), key=lambda c: c["p"])):
        adj = min(1, max(adj, (len(comparisons) - i) * c["p"]))
        c["holm"] = adj
    return comparisons


def norm(text: str) -> str:
    return " ".join(text.casefold().split())


def score(folder: Path) -> dict:
    for f, h in read(folder / "complete.json")["hashes"].items():
        check(sha(folder / f) == h, "Run file " + f)
    for f, h in read(folder / "plan.json")["hashes"].items():
        check(sha(ROOT / f) == h, "Input " + f)
    check(sha(CASES) == DIGEST, "Cases")
    cases = read(CASES)
    metrics = read(folder / "metrics.json")
    blind = read(folder / "blind.json")
    joins = read(folder / "mapping.json")
    review = read(folder / "review.json")
    check(
        len(cases) == len(joins) == len(metrics) == 48
        and set(joins) == set(metrics)
        and set(blind) == set(review["ratings"]) == {k for m in joins.values() for k in m.values()}
        and review["sha256"] == sha(folder / "blind.json"),
        "Review coverage",
    )
    rows = {}
    domains = {}
    for q in cases:
        k = q["id"]
        group = k.split("-")[0]
        check(domains.setdefault(group, q["domain"]) == q["domain"], "Domain")
        m = metrics[k]
        row = {field: q[field] for field in ("lang", "domain", "task", "level")}
        row["changed"] = joins[k]["base"] != joins[k]["guard"]
        for arm in ("base", "guard"):
            uid = joins[k][arm]
            item = blind[uid]
            flags = review["ratings"][uid]["flags"]
            check(
                item["case"] == k and (flags == "-" or flags and set(flags) <= set("akhls")),
                "Rating",
            )
            text = item["text"]
            same = norm(text) == norm(q["prompt"])
            layout = norm(re.sub(r"(?m)^- ", "", text)) == norm(q["prompt"])
            passed = flags == "-" and m["stop"] == "eos" and bool(text.strip()) and not same
            row[arm] = dict(
                blind=uid,
                passed=passed,
                flags=flags,
                same=same,
                layout_only=layout and not same,
                strict=passed and not layout,
            )
        rows[k] = row
    stats = {}
    for arm in ("base", "guard"):
        counts = defaultdict(lambda: [0, 0])
        for row in rows.values():
            for key in ("all", row["lang"], row["domain"], row["level"], row["task"]):
                counts[key][1] += 1
                counts[key][0] += row[arm]["passed"]
        stats[arm] = dict(
            by=dict(counts),
            both=sum(
                all(rows[g + "-" + lang][arm]["passed"] for lang in ("vi", "en")) for g in domains
            ),
            flags={f: sum(f in r[arm]["flags"] for r in rows.values()) for f in "akhls"},
            exact=sum(r[arm]["same"] for r in rows.values()),
            layout_only=sum(r[arm]["layout_only"] for r in rows.values()),
            strict=sum(r[arm]["strict"] for r in rows.values()),
        )
    latency = {}
    for key in (
        "input_tokens",
        "output_tokens",
        "edited_tokens",
        "ttft_ms",
        "tpot_ms",
        "tps",
        "e2e_ms",
        "extra_ms",
        "total_ms",
    ):
        values = [
            m["e2e_ms"] + m["extra_ms"] if key == "total_ms" else m[key] for m in metrics.values()
        ]
        v = [x for x in values if x is not None]
        latency[key] = dict(n=len(v), mean=float(np.mean(v)), p95=float(np.percentile(v, 95)))
    return dict(
        stats=stats,
        changed=sum(r["changed"] for r in rows.values()),
        latency=latency,
        paired={
            field: paired(
                {k: int(r["guard"][field]) - int(r["base"][field]) for k, r in rows.items()},
                domains,
            )
            for field in ("passed", "strict")
        },
        e04=previous(),
        rows=rows,
        scorer=sha(Path(__file__)),
        review=sha(folder / "review.json"),
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("run")
    dest = STUDY / parser.parse_args().run
    result = score(dest)
    path = dest / "summary.json"
    if path.exists():
        check(read(path) == result, "Score drift")
    else:
        create(path, result)
    print(result["stats"], result["paired"])
