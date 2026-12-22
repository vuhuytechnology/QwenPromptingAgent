"""Verify the frozen development results, including the archived pre-fix source."""

from scripts.evaluation.score_bilingual import score as primary
from scripts.evaluation.score_clarify import score as replay
from scripts.inference.clarify import AREA, PARENT

from domainprompt.retrieval.e03 import read
from domainprompt.training.inputs import ROOT, check, sha

FIRST = AREA / "20261222T152101+0700"
LAST = AREA / "20261222T152237+0700"


def verify() -> None:
    check(primary(PARENT) == read(PARENT / "summary.json"), "Main comparison")
    check(replay(LAST) == read(LAST / "summary.json"), "Regression")
    for name, digest in read(FIRST / "plan.json")["hashes"].items():
        p = (
            FIRST / "clarify_before.py.txt"
            if name == "src/domainprompt/optimization/clarify.py"
            else ROOT / name
        )
        check(sha(p) == digest, "Source " + name)
    for name, digest in read(FIRST / "complete.json")["hashes"].items():
        check(sha(FIRST / name) == digest, "Evidence " + name)
    report = read(FIRST / "summary.json")
    check(sha(FIRST / "review.json") == report["review"], "Before review")
    check(sha(ROOT / "scripts/evaluation/score_clarify.py") == report["scorer"], "Before code")
    ratings = read(FIRST / "review.json")["ratings"]
    blind = read(FIRST / "blind.json")
    joins = read(FIRST / "mapping.json")
    before = read(FIRST / "metrics.json")
    after = read(LAST / "metrics.json")
    for key, arms in joins.items():
        check(before[key]["digest"] == after[key]["digest"], "Changed base " + key)
        for arm, uid in arms.items():
            r = report["rows"][key][arm]
            check(
                r["blind"] == uid
                and blind[uid]["case"] == key
                and r["passed"]
                == (
                    ratings[uid]["flags"] == "-"
                    and bool(blind[uid]["text"].strip())
                    and before[key]["stop"] == "eos"
                ),
                "Rating " + uid,
            )
    for arm in ("base", "checked"):
        check(
            sum(r[arm]["passed"] for r in report["rows"].values()) == report["groups"]["all"][arm],
            "Totals",
        )
    print("Verified primary, initial clarification and regression evidence.")


if __name__ == "__main__":
    verify()
