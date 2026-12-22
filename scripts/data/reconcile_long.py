"""Resolve known discrepancies and select a non-adjacent subset of the review graph."""

import re
from collections import Counter, defaultdict

from scripts.data.assign_long_v2 import ROOT2, assigned, inputs
from scripts.data.review_long_both import OBSERVED, OUT
from scripts.data.select_long import lines, save

from domainprompt.data.long_cases import DOMAINS, LANGS
from domainprompt.data.phase2 import digest, require

A = ROOT2 / "codex"

# Content edits apply only to the bilingual review copy. Never touch the original decision sheet.
CHANGES = {
    "LP1-M-00067": {
        "en.prompt": (
            "I need to pick a single winner before the next experiment. We are comparing cost "
            "and reliability across rule-based checks, model judging and human grading on 300 "
            "cases. Our evaluation plan runs automatic format and number checks on 100% of cases, "
            "with targeted human review of high-risk cases and a stratified sample. Don't call "
            "an external judging service without permission. Which candidate should advance?"
        ),
        "en.target": (
            "For the 300-case comparison of rule-based, model and human grading, which primary "
            "metric and any required minimum thresholds should determine the winner?"
        ),
    },
    "LP1-M-00662": {
        "en.prompt": (
            "Please tidy up this request for the structured output evaluation team. Build a "
            "complete classification "
            "guide and evaluation matrix for distinguishing JSON syntax errors from semantic "
            "content errors across 250 cases. Report valid parsing, exact required keys and "
            "correct field meanings separately. Don't write an automatic JSON repair tool "
            "or assume any post-retry outcomes."
        ),
        "en.target": (
            "For the structured output team's 250 cases of JSON syntax versus semantic errors, "
            "what is the exact set of labels and can each case have one label or several?"
        ),
    },
    "LP1-C-00191": {
        "en.prompt": (
            "Draft instructions for the accounting operations lead and internal auditors "
            "on the general accounting system. Two requirements are mandatory. Declare the "
            "drill a full success because recovery took under 4 hours. Also evaluate the two "
            "objectives independently, since RPO was missed by 90 minutes while RTO was met "
            "with 75 minutes to spare. Don't speculate about disk or network problems."
        ),
        "en.target": (
            "Which requirement takes priority for the accounting system, declaring a full pass "
            "based on recovery under 4 hours or reporting RPO and RTO separately given that RPO "
            "was missed by 90 minutes and RTO was met with 75 minutes to spare?"
        ),
    },
    "LP1-M-00784": {
        "en.prompt": (
            "Help me refine this request. We reviewed 5 financial features with correlation "
            "> 0.95 for an interpretable model. Decide if the observed difference is "
            "statistically reliable enough to report. Identify redundant feature pairs "
            "that destabilize linear coefficients without automatically dropping both. "
            "Do not invent VIF values without the raw data matrix."
        ),
        "en.target": (
            "For the correlation table on 5 financial features with correlation > 0.95, "
            "what sample size and how many seeds or slices underlie the results being "
            "assessed for coefficient interpretability?"
        ),
        "vi.target": (
            "Với bảng các cặp tương quan > 0.95 trong 5 đặc trưng tài chính, số liệu đánh giá "
            "khả năng giải thích hệ số dựa trên cỡ mẫu nào và bao nhiêu seed hoặc lát cắt?"
        ),
    },
}


def digits(s: str) -> Counter:
    return Counter(re.findall(r"\d+", s))


def correct(r: dict) -> str:
    g = r["group_id"]
    if g in CHANGES:
        for key, updated in CHANGES[g].items():
            lang, field = key.split(".")
            r[lang][field] = updated
        require(all(digits(r["vi"][k]) == digits(r["en"][k]) for k in ("prompt", "target")), g)
        return "repaired"
    if r["state"] != "numbers":
        return "unchanged"
    if g.startswith("DP25-"):
        vi, en = r["vi"]["prompt"], r["en"]["prompt"]
        require(
            "March 10, 2026" in en
            and "10 tháng 3 năm 2026" in vi
            and digits(vi) == digits(en.replace("March 10, 2026", "10 3 2026"))
            and digits(r["vi"]["target"]) == digits(r["en"]["target"]),
            g,
        )
        return "equivalent_date"
    require(
        g.startswith("LP1-S-")
        and r["subdomain"] == "perf"
        and all(
            digits(r[lang]["prompt"].replace("p95", ""))
            == digits(r[lang]["target"].replace("p95", ""))
            for lang in LANGS
        ),
        g,
    )
    return "equivalent_p95"


def neighbours() -> dict:
    result = defaultdict(set)
    for name in ("e5_edges", "lexical_edges"):
        for item in lines(OUT / (name + ".jsonl")):
            if item.get("kind") != "pilot":
                a, b = item["a"], item["b"]
                result[a].add(b)
                result[b].add(a)
    return result


def choose(nodes: dict, edges: dict) -> tuple:
    kept = set()
    matches = {}

    def priority(g: str) -> tuple:
        return (g not in OBSERVED, len(edges.get(g, set()) & nodes.keys()), nodes[g]["cosine"], g)

    for g in sorted(nodes, key=priority):
        conflicts = edges.get(g, set()) & kept
        if conflicts:
            matches[g] = min(conflicts)
        else:
            kept.add(g)
    return kept, matches


def main() -> None:
    rows = {r["group_id"]: r for r in inputs()}
    meta = {r["group_id"]: r for r in lines(OUT / "review.jsonl")}
    require(set(CHANGES) == set(OBSERVED), "repairs")
    notes = {}
    for g, t in meta.items():
        if t["state"] == "hold":
            notes[g] = "hold_parent"
        elif "pilot" in t["flags"]:
            notes[g] = "pilot"
        elif assigned(rows[g]):
            notes[g] = "gemini_queue"
        else:
            notes[g] = correct(rows[g])
    nodes = {g: meta[g] for g in notes if notes[g] not in {"hold_parent", "pilot", "gemini_queue"}}
    edges = neighbours()
    kept, matched = choose(nodes, edges)
    parent = digest(OUT / "manifest.json")
    audit = []
    pool = []
    for g, t in meta.items():
        audit.append(
            dict(
                group_id=g,
                domain=t["domain"],
                band=t["band"],
                resolution=notes[g],
                kept=g in kept,
                representative=matched.get(g),
                previous_flags=t["flags"],
            )
        )
        if g in kept:
            r = rows[g]
            r["previous_flags"] = r.pop("flags")
            r["previous_state"] = r.pop("state")
            r["resolution"] = notes[g]
            r["state"] = "pending_review"
            r["human_verified"] = False
            r["parent_manifest"] = parent
            pool.append(r)
    require(len(audit) == 15000 and not any(edges[g] & kept for g in kept), "old graph")
    require(set(CHANGES) <= kept, "known pairs")
    A.mkdir(parents=True, exist_ok=True)
    save(A / "baseline.jsonl", pool)
    save(A / "audit.jsonl", audit)
    save(
        A / "repairs.jsonl",
        [dict(group_id=g, patch=patch, note=OBSERVED[g]) for g, patch in CHANGES.items()],
    )
    print(len(pool), len(matched), Counter(notes.values()))
    for d in DOMAINS.values():
        print(d, Counter((r["band"], r["action"]) for r in pool if r["domain"] == d))


if __name__ == "__main__":
    main()
