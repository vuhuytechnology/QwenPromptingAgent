"""Verify E04 evidence before joining ratings and computing paired outcomes."""

import argparse
from pathlib import Path

import numpy as np
from scripts.inference.e04 import ARMS, HERE, PREV, pins

from domainprompt.retrieval.e03 import AREA, check, create, read, sha


def prior() -> dict:
    old = read(PREV / "blind.json")
    review = read(PREV / "review.json")
    check(
        sha(PREV / "blind.json") == review["sha256"]
        and sha(PREV / "review.json") == read(PREV / "summary.json")["review"],
        "E03 review",
    )
    return {(v["case"], v["text"]): review["reviews"][uid] for uid, v in old.items()}


def timing(rows: list) -> dict:
    result = {}
    for name in ("ttft_ms", "tpot_ms", "tps", "e2e_ms", "retrieval_ms", "output_tokens"):
        vals = [r[name] for r in rows if r[name] is not None]
        if vals:
            result[name] = dict(
                n=len(vals), mean=float(np.mean(vals)), p95=float(np.percentile(vals, 95))
            )
    return result


def score(folder: Path) -> dict:
    complete = read(folder / "complete.json")
    for f, h in complete["hashes"].items():
        check(sha(folder / f) == h, "Artifact drift " + f)
    check(pins() == read(folder / "plan.json")["hashes"], "Bundle drift")
    cases = {q["id"]: q for q in read(AREA / "cases.json") if q["part"] == "check"}
    refs = {(r["case"], r["mode"]): r for r in read(PREV / "mapping.json")}
    blind = read(folder / "blind.json")
    rows = read(folder / "mapping.json")
    review = read(folder / "review.json")
    check(
        review["sha256"] == sha(folder / "blind.json")
        and set(blind) == set(review["reviews"]) == {r["blind"] for r in rows},
        "Review coverage",
    )
    old = prior()
    check(
        len(rows) == 96
        and {(r["case"], r["arm"]) for r in rows} == {(q, a) for q in cases for a in ARMS},
        "Case coverage",
    )
    by_case = {k: {} for k in cases}
    for r in rows:
        q = cases[r["case"]]
        arm = r["arm"]
        rag = arm in ("e03", "e04")
        ref = refs[q["id"], "e03" if rag else "base"]
        check(
            r["used"] == ref["used"]
            and r["key"] == ref["key"]
            and r["input_tokens"] == ref["count"] <= 768
            and r["context"] <= 320
            and r["output_tokens"] <= 256,
            "Context or budget",
        )
        item = blind[r["blind"]]
        mark = review["reviews"][r["blind"]]
        key = (q["id"], item["text"])
        flags = mark["flags"]
        check(
            item["case"] == q["id"]
            and old.get(key, mark) == mark
            and (flags == "-" or (flags and set(flags) <= set("alqk"))),
            "Review mismatch",
        )
        r.update(
            passed=bool(item["text"].strip()) and flags == "-" and r["stop"] == "eos",
            flags=flags,
            lang=q["lang"],
            correct=any(k.split(":")[0] in q["relevant"] for k in r["used"]),
        )
        by_case[q["id"]][arm] = r
    summary = {}
    for a in ARMS:
        sub = [row[a] for row in by_case.values()]
        summary[a] = dict(
            passed=sum(r["passed"] for r in sub),
            vi=sum(r["passed"] for r in sub if r["lang"] == "vi"),
            en=sum(r["passed"] for r in sub if r["lang"] == "en"),
            errors={f: sum(f in r["flags"] for r in sub) for f in "alqk"},
            cut=sum(r["stop"] != "eos" for r in sub),
            timing=timing(sub),
        )
    pairs = {}
    for a, b in (("e04", "e02"), ("e04", "e03"), ("e03", "e00")):
        diff = {k: int(v[a]["passed"]) - int(v[b]["passed"]) for k, v in by_case.items()}
        pairs[a + "-" + b] = dict(
            delta=sum(diff.values()),
            wins=[k for k, v in diff.items() if v == 1],
            losses=[k for k, v in diff.items() if v == -1],
            identical=sum(v[a]["digest"] == v[b]["digest"] for v in by_case.values()),
        )
    groups = {}
    for label in ("correct", "other", "none"):
        sub = [
            v
            for v in by_case.values()
            if label
            == ("correct" if v["e04"]["correct"] else "other" if v["e04"]["used"] else "none")
        ]
        if label == "none":
            for v in sub:
                for a, b in (("e04", "e02"), ("e03", "e00")):
                    check(
                        v[a]["digest"] == v[b]["digest"] and v[a]["stop"] == v[b]["stop"],
                        "Fallback regression",
                    )
        groups[label] = dict(n=len(sub), **{a: sum(v[a]["passed"] for v in sub) for a in ARMS})
    return dict(
        summary=summary,
        pairs=pairs,
        groups=groups,
        interaction=pairs["e04-e02"]["delta"] - pairs["e03-e00"]["delta"],
        reviewed=sha(folder / "review.json"),
        code=sha(Path(__file__)),
        rows=rows,
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("run")
    folder = HERE / parser.parse_args().run
    result = score(folder)
    path = folder / "summary.json"
    if path.exists():
        check(result == read(path), "Summary changed")
    else:
        create(path, result)
    print({k: v for k, v in result.items() if k != "rows"})
