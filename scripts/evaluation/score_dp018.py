"""Score paired pilot outputs only after binding anonymous decisions to their SHA-256."""

import argparse
import csv
import hashlib
import json
import re
from pathlib import Path

import numpy as np

from domainprompt.evaluation.e01 import aggregate, classify
from domainprompt.prompting.e01 import AREA
from domainprompt.training.inputs import ROOT, check, sha

PILOT = ROOT / "experiments/E02_sft_qlora/DP018_pilot_v1"
ARMS = ("E00", "E01", "E02")


def read(path: Path) -> dict:
    return json.loads(path.read_bytes())


def control_match(response: str, reference: str) -> bool:
    return re.sub(r"\s*,\s*", ",", response.strip()) == reference


def ci(rows: list[dict], other: str, flag: str = "passed") -> dict:
    """Paired differences, retaining both languages in each resampled group."""
    pairs = {}
    for row in rows:
        if row["branch"] in (other, "E02"):
            pairs.setdefault((row["section"], row["group"], row["language"]), {})[row["branch"]] = (
                int(row["flags"][flag])
            )
    check(
        len(pairs) > 0 and all(set(pair) == {other, "E02"} for pair in pairs.values()),
        "Missing comparison",
    )
    diff = {key: p["E02"] - p[other] for key, p in pairs.items()}
    rng = np.random.default_rng(42)
    samples = np.zeros(10000)
    for section in sorted({key[0] for key in diff}):
        groups = sorted({g for s, g, lang in diff if s == section})
        values = [sum(diff[section, g, lang] for lang in ("vi", "en")) for g in groups]
        samples += rng.choice(values, (10000, len(groups)), replace=True).sum(axis=1)
    interval = np.quantile(samples * 100 / len(pairs), [0.025, 0.975])
    return dict(
        delta_pp=sum(diff.values()) * 100 / len(pairs),
        ci95=interval.tolist(),
        better=sum(d > 0 for d in diff.values()),
        worse=sum(d < 0 for d in diff.values()),
        tied=sum(d == 0 for d in diff.values()),
    )


def prompt_flags(judgment: dict, expected: str, text: str, stop: str, source: str) -> dict:
    check(type(judgment.get("invented")) is bool and bool(judgment["note"].strip()), "No review")
    flags = classify(judgment, expected, dict(format_ok=bool(text.strip()), action=None), stop)
    flags.update(invented=judgment["invented"], verbatim=text.strip() == source.strip())
    return flags


def checked(out: Path) -> tuple[list, list]:
    status = read(out / "progress.json")
    check(status["status"] == "completed" and status["requests"] == 128, "Not complete")
    for filename, digest in status["hashes"].items():
        check(sha(out / filename) == digest, "Artifacts changed")
    plan = read(out / "plan.json")
    for filename, digest in plan["hashes"].items():
        check(sha(ROOT / filename) == digest, "Source drift " + filename)
    review = read(out / "review.json")
    check(review["blind_sha256"] == sha(out / "blind.jsonl"), "Review for another run")
    labels = review["judgments"]
    dev = read(PILOT / "development.json")
    short = read(AREA / "pilot_validation.json")["cases"]
    check(
        sha(AREA / "pilot_validation.json") == read(PILOT / "overlap.json")["pilot_sha256"],
        "Pilot changed",
    )
    check(
        sha(AREA / "criteria.json")
        == read(ROOT / "prompts/e01_pilot.lock.json")["config_files"][
            "experiments/E01_prompt_engineering/criteria.json"
        ],
        "Criteria drift",
    )
    criteria = {**read(AREA / "criteria.json"), **dev["criteria"]}
    lookup = {
        c["id"]: (part, c)
        for part, cases in [("short", short), ("long", dev["long"]), ("control", dev["controls"])]
        for c in cases
    }
    key = read(out / "key.json")
    blind = [json.loads(line) for line in (out / "blind.jsonl").read_bytes().splitlines()]
    check(len(blind) == len(key) == 128 and set(key) == {x["id"] for x in blind}, "Blind coverage")
    check(
        set(labels) == {x["id"] for x in blind if lookup[x["case"]][0] != "control"},
        "Judgments must cover all 96 optimizer outputs",
    )
    expected = {
        (uid, a) for uid, (sec, c) in lookup.items() for a in ARMS if sec != "control" or a != "E01"
    }
    prompts, controls = [], []
    for b in blind:
        bid = b["id"]
        uid = b["case"]
        text = b["text"]
        info = key[bid]
        arm = info["branch"]
        check(
            info["case_id"] == uid
            and (uid, arm) in expected
            and info["sha256"] == hashlib.sha256(text.encode()).hexdigest(),
            "Pair mismatch",
        )
        expected.remove((uid, arm))
        check(
            info["input_tokens"] == plan["lengths"][uid][arm] <= 768
            and 1 <= info["new_tokens"] <= 256,
            "Invalid budget",
        )
        sec, c = lookup[uid]
        row = dict(
            case=uid,
            group=c["group"],
            section=sec,
            language=c["lang"],
            branch=arm,
            blind_id=bid,
            source=c["prompt"],
            output=text,
            stop=info["stop"],
            input_tokens=info["input_tokens"],
            new_tokens=info["new_tokens"],
        )
        if sec == "control":
            passed = info["stop"] == "eos" and control_match(text, c["answer"])
            controls.append(dict(row, answer=c["answer"], flags=dict(passed=passed)))
        else:
            rule = criteria[c["group"]]
            judgment = labels[bid]
            flags = prompt_flags(judgment, rule["action"], text, info["stop"], c["prompt"])
            prompts.append(
                dict(
                    row,
                    domain=c["domain"],
                    expected=rule["action"],
                    rule=rule["rule"],
                    action=judgment["action"],
                    flags=flags,
                    note=judgment["note"],
                )
            )
    check(not expected, "Missing arms")
    return prompts, controls


def summarize(prompts: list, controls: list) -> dict:
    sections = {}
    for name in ["all", "short", "long", "vi", "en", "rewrite", "clarify"]:
        subset = [r for r in prompts if name in ("all", r["section"], r["language"], r["expected"])]
        sections[name] = {arm: aggregate([r for r in subset if r["branch"] == arm]) for arm in ARMS}
    control = {
        a: sum(r["flags"]["passed"] for r in controls if r["branch"] == a) for a in ("E00", "E02")
    }
    control["paired"] = ci(controls, "E00")
    paired = {}
    for sec in ("all", "short", "long"):
        pairs = [r for r in prompts if sec in ("all", r["section"])]
        paired[sec] = {a: ci(pairs, a) for a in ("E00", "E01")}
    return dict(sections=sections, controls=control, paired=paired)


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("run")
    out = PILOT / parser.parse_args().run
    check(out.resolve().parent == PILOT, "Unexpected run directory")
    prompts, controls = checked(out)
    result = summarize(prompts, controls)
    result["hashes"] = {
        k: sha(out / k) for k in ["review.json", "key.json", "blind.jsonl", "plan.json"]
    }
    result["scorer"] = sha(Path(__file__))
    for filename, rows in [("quality", prompts), ("controls", controls)]:
        flat = [{**{k: v for k, v in r.items() if k != "flags"}, **r["flags"]} for r in rows]
        with (out / (filename + ".csv")).open("w", encoding="utf-8-sig", newline="") as f:
            writer = csv.DictWriter(f, fieldnames=list(flat[0].keys()))
            writer.writeheader()
            for row in sorted(flat, key=lambda r: (r["case"], r["branch"])):
                writer.writerow(
                    {
                        k: "'" + v
                        if isinstance(v, str) and v.lstrip().startswith(("=", "+", "-", "@"))
                        else v
                        for k, v in row.items()
                    }
                )
    (out / "summary.json").write_text(json.dumps(result, indent=2) + "\n", encoding="utf8")


if __name__ == "__main__":
    main()
