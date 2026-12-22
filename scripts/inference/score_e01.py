"""Link the blinded judgments to arms, check hashes and freeze pilot results."""

import argparse
import json
from pathlib import Path

import yaml
from jsonschema import Draft202012Validator, FormatChecker
from scripts.inference.e00 import digest, read_json, write_json

from domainprompt.evaluation.e01 import aggregate, choose, classify
from domainprompt.prompting.e01 import AREA, CONFIG, ROOT, parse_output


def check(ok: bool, label: str) -> None:
    if not ok:
        raise ValueError(label)


def analyze(out: Path) -> tuple[dict, list]:
    log = read_json(out / "log.json")
    check(log["status"] == "OK" and out.name == log["run_id"], "Run not complete")
    for name, sha in {**log["config_files"], **log["code"]}.items():
        check(sha == digest(ROOT / name), f"Revision mismatch {name}")
    check(digest(AREA / "pilot_validation.json") == log["data_sha256"], "Pilot changed")
    config = yaml.safe_load(CONFIG.read_text(encoding="utf-8"))
    criteria = read_json(AREA / "criteria.json")
    cases = {c["id"]: c for c in read_json(AREA / "pilot_validation.json")["cases"]}
    files = {r["file"]: r["sha256"] for r in log["rounds"]}
    for name, sha in {**log["blind_hashes"], **files}.items():
        check(sha == digest(out / name), f"Measurement changed {name}")
    rounds = [read_json(out / name)["requests"] for name in files]
    check(len(rounds) == config["repetitions"], "Missing rounds")
    for i, batch in enumerate(rounds):
        ids = cases if i == 0 else config["repeat_ids"]
        expected = {(a, c) for a in log["active"] for c in ids}
        actual = {(r["branch"], r["case_id"]) for r in batch}
        check(len(batch) == len(expected) and actual == expected, "Missing/duplicate arm or case")
    first = {(r["branch"], r["case_id"]): r for r in rounds[0]}
    blind = read_json(out / "blind.json")["entries"]
    key = read_json(out / "key.json")
    reviews = read_json(out / "review.json")
    check(reviews["blind_sha256"] == digest(out / "blind.json"), "Review not bound to blind file")
    labels = reviews["judgments"]
    check(
        labels.keys() == key.keys() == {b["id"] for b in blind} and len(blind) == len(first),
        "Incomplete review",
    )
    rows = []
    seen = set()
    for b in blind:
        uid = b["id"]
        info = key[uid]
        arm = info["branch"]
        case = cases[b["case"]]
        measurement = first[arm, b["case"]]
        seen.add((arm, b["case"]))
        check(
            parse_output(arm, measurement["output"])
            == (b["text"], info["action"], info["format_ok"]),
            "Blind entry mismatch",
        )
        expected = criteria[case["group"]]["action"]
        flags = classify(labels[uid], expected, info, measurement["stop"])
        rows.append(
            dict(
                id=uid,
                case=b["case"],
                group=case["group"],
                language=case["lang"],
                branch=arm,
                expected=expected,
                action=labels[uid]["action"],
                flags=flags,
            )
        )
    check(seen == first.keys(), "Unpaired review")
    schema = read_json(ROOT / "data/schemas/experiment_result.schema.json")
    validator = Draft202012Validator(schema, format_checker=FormatChecker())
    stats = {}
    for arm in log["active"]:
        validator.validate(read_json(out / f"result_{arm}.json"))
        measured = [r for r in rounds[0] if r["branch"] == arm]
        sample = [r for r in rows if r["branch"] == arm]
        groups = {r["group"] for r in sample}
        timing = log["branches"][arm]["timing"]
        base = log["branches"][arm]["first"]
        p95 = timing["total_ms"]["p95"]
        stats[arm] = dict(
            **aggregate(sample),
            both_languages=sum(
                all(r["flags"]["passed"] for r in sample if r["group"] == g) for g in groups
            ),
            by_language={
                lang: aggregate([r for r in sample if r["language"] == lang])
                for lang in ("vi", "en")
            },
            input_mean=round(base["input_tokens"] / len(measured), 3),
            output_mean=base["mean_new_tokens"],
            input_max=max(r["input_tokens"] for r in measured),
            output_max=max(r["new_tokens"] for r in measured),
            tokens=base["input_tokens"] + base["new_tokens"],
            peak_mib=base["peak_allocated_mib"],
            p50_ms=timing["total_ms"]["p50"],
            p95_ms=p95,
            warning=p95 > config["latency_limit_ms"],
            repeat_stable=timing["cases_with_stable_ids"],
            timing_n=timing["n_requests"],
        )
    for row in stats.values():
        row["extra_input_tokens"] = round(row["input_mean"] - stats["E00"]["input_mean"], 3)
    candidate, excluded = choose(stats, config)
    selection = dict(
        run=out.name,
        reviewer=reviews["reviewer"],
        human_review=False,
        pilot_candidate=candidate,
        official_selection=None,
        template_sha256=log["template_hashes"][candidate],
        blocked=log["blocked"],
        excluded=excluded,
        branches=stats,
        log_sha256=digest(out / "log.json"),
        review_sha256=digest(out / "review.json"),
        analysis_sha256=digest(Path(__file__)),
        rules_sha256=digest(ROOT / "src/domainprompt/evaluation/e01.py"),
    )
    return selection, rows


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("run_id")
    args = parser.parse_args()
    out = (AREA / args.run_id).resolve()
    check(out.parent == AREA and out.name.startswith("E01_pilot_"), "Unexpected path")
    summary, rows = analyze(out)
    for name, payload in (("scores.json", {"rows": rows}), ("selection.json", summary)):
        if (out / name).exists():
            check(read_json(out / name) == payload, f"Frozen file differs {name}")
        else:
            write_json(out / name, payload)
    print(json.dumps({k: v["passed"] for k, v in summary["branches"].items()}))
    print("Pilot only", summary["pilot_candidate"])


if __name__ == "__main__":
    main()
