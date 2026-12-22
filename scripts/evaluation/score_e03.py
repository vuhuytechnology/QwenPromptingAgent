"""Verify E03 trial evidence, then join blind reviews to arms."""

from pathlib import Path

from domainprompt.retrieval.e03 import AREA, ROOT, check, create, read, sha

RUN = AREA / "20261222T145522+0700"


def analyze() -> dict:
    cases = {q["id"]: q for q in read(AREA / "cases.json") if q["part"] == "check"}
    for name, digest in read(RUN / "complete.json")["hashes"].items():
        check(sha(RUN / name) == digest, "Trial drift")
    for name, digest in read(RUN / "plan.json")["hashes"].items():
        check(sha(ROOT / name) == digest, "Source drift " + name)
    blind = read(RUN / "blind.json")
    review = read(RUN / "review.json")
    check(
        review["sha256"] == sha(RUN / "blind.json") and review["reviews"].keys() == blind.keys(),
        "Review drift",
    )
    mapping = read(RUN / "mapping.json")
    arms = ["base", "e03", "oracle"]
    check(
        len(mapping) == 72
        and {(v["case"], v["mode"]) for v in mapping}
        == {(k, mode) for k in cases for mode in arms},
        "Coverage",
    )
    rows = []
    for v in mapping:
        uid = v["blind"]
        q = cases[v["case"]]
        b = blind[uid]
        check(
            b["case"] == q["id"]
            and v["context"] <= 320
            and v["count"] <= 768
            and v["tokens"] <= 256,
            "Budget",
        )
        check(set(v["used"]) <= set(v["requested"]), "Source mismatch")
        flags = review["reviews"][uid]["flags"]
        text = b["text"].strip().casefold()
        question = text.endswith("?")
        matched = (
            question
            if q["anchors"] == ["?"]
            else not question and all(t in text for t in q["anchors"])
        )
        rows.append(
            dict(
                case=v["case"],
                arm=v["mode"],
                blind=uid,
                language=q["lang"],
                passed=flags == "-" and bool(text) and v["eos"],
                anchor_match=matched,
                answered="a" in flags,
                wrong_language="l" in flags,
                omitted="k" in flags,
                asked_extra="q" in flags,
                truncated=not v["eos"],
                used=bool(v["used"]),
                correct_source=any(u.split(":")[0] in q["relevant"] for u in v["used"]),
                input_tokens=v["count"],
                output_tokens=v["tokens"],
            )
        )
    totals = {}
    for arm in arms:
        cut = [v for v in rows if v["arm"] == arm]
        totals[arm] = dict(
            n=len(cut),
            **{k: sum(v[k] for v in cut) for k in cut[0] if isinstance(cut[0][k], (bool, int))},
        )
        for lang in ["vi", "en"]:
            totals[arm][lang] = sum(v["passed"] for v in cut if v["language"] == lang)
        totals[arm]["pass_ids"] = [v["case"] for v in cut if v["passed"]]
    return dict(
        scores=totals, rows=rows, scorer=sha(Path(__file__)), review=sha(RUN / "review.json")
    )


if __name__ == "__main__":
    result = analyze()
    path = RUN / "summary.json"
    if path.exists():
        check(read(path) == result, "Score changed")
    else:
        create(path, result)
    print(result["scores"])
