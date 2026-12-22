"""Count post-review results and replay the two original privacy regressions."""

import argparse
from pathlib import Path
from statistics import mean

from scripts.evaluation.score_bilingual import norm
from scripts.inference.clarify import AREA, PARENT

from domainprompt.optimization.clarify import checked
from domainprompt.retrieval.e03 import create, read
from domainprompt.training.inputs import ROOT, check, sha


def score(folder: Path) -> dict:
    for f, h in read(folder / "complete.json")["hashes"].items():
        check(sha(folder / f) == h, "Evidence " + f)
    for f, h in read(folder / "plan.json")["hashes"].items():
        check(sha(ROOT / f) == h, "Input " + f)
    cases = read(AREA / "cases.json")
    metrics = read(folder / "metrics.json")
    blind = read(folder / "blind.json")
    joins = read(folder / "mapping.json")
    review = read(folder / "review.json")
    check(
        len(cases) == len(metrics) == len(joins) == 24
        and set(metrics) == set(joins)
        and set(blind) == set(review["ratings"]) == {k for m in joins.values() for k in m.values()}
        and review["sha256"] == sha(folder / "blind.json"),
        "Review coverage",
    )
    rows = {}
    for q in cases:
        k = q["id"]
        row = dict(group=q["group"], lang=q["lang"], route=metrics[k]["status_check"])
        for a in ("base", "checked"):
            uid = joins[k][a]
            item = blind[uid]
            flags = review["ratings"][uid]["flags"]
            check(
                item["case"] == k and (flags == "-" or flags and set(flags) <= set("akhlsr")),
                "Review",
            )
            row[a] = dict(
                blind=uid,
                flags=flags,
                passed=bool(item["text"].strip())
                and flags == "-"
                and norm(item["text"]) != norm(q["prompt"])
                and metrics[k]["stop"] == "eos",
            )
        rows[k] = row
    groups = {}
    for g in ("explicit", "control", "implicit", "all", "vi", "en"):
        cut = [r for r in rows.values() if g in (r["group"], r["lang"], "all")]
        groups[g] = dict(
            n=len(cut),
            base=sum(r["base"]["passed"] for r in cut),
            checked=sum(r["checked"]["passed"] for r in cut),
            withheld=sum(r["route"] == "review" for r in cut),
            explicit=sum(r["route"] == "explicit_gap" for r in cut),
        )
    previous = read(PARENT / "blind.json")
    questions = {q["id"]: q["prompt"] for q in read(PARENT.parent / "cases.json")}
    for k in ("D02-vi", "D18-en"):
        uid = read(PARENT / "mapping.json")[k]["base"]
        check(
            checked(questions[k], previous[uid]["text"], None) == ("", "review"),
            "Privacy replay " + k,
        )
    return dict(
        groups=groups,
        privacy_replay=["D02-vi", "D18-en"],
        rows=rows,
        extra_ms=mean(m["extra_ms"] for m in metrics.values()),
        review=sha(folder / "review.json"),
        scorer=sha(Path(__file__)),
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("run")
    dest = AREA / parser.parse_args().run
    result = score(dest)
    path = dest / "summary.json"
    if path.exists():
        check(read(path) == result, "Score drift")
    else:
        create(path, result)
    print(result["groups"])
