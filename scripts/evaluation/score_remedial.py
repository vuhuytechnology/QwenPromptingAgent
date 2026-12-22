"""Progressive masking followed by one paired E02-v1/v2 development analysis."""

import argparse
import hashlib
import json
import secrets
from pathlib import Path

import numpy as np
from scripts.evaluation.score_dp018 import control_match, prompt_flags

from domainprompt.evaluation.e01 import aggregate
from domainprompt.training.inputs import ROOT, check, sha

OUT = ROOT / "experiments/E02_sft_qlora/E02_v2_20261222T113845+0700"
OLD = ROOT / "experiments/E02_sft_qlora/DP018_pilot_v1/20261222T113022+0700"
AREA = ROOT / "experiments/E01_prompt_engineering"
BLIND = OUT / "blind.json"
KEY = OUT / "key.json"


def read(path: Path) -> dict:
    return json.loads(path.read_bytes())


def lines(path: Path) -> list:
    return [json.loads(b) for b in path.read_bytes().splitlines() if b.endswith(b"}")]


def write(path: Path, data: dict) -> None:
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf8")


def historical() -> tuple:
    old = read(OLD / "key.json")
    labels = read(OLD / "review.json")
    check(sha(OLD / "blind.jsonl") == labels["blind_sha256"], "Review drift")
    prev = {}
    for ob in lines(OLD / "blind.jsonl"):
        meta = old[ob["id"]]
        if meta["branch"] == "E02":
            check(hashlib.sha256(ob["text"].encode()).hexdigest() == meta["sha256"], "Old response")
            prev[ob["case"]] = dict(meta, output=ob["text"])
    return prev, labels["judgments"]


def cases() -> dict:
    extra = read(OLD.parent / "development.json")
    rule = {**read(AREA / "criteria.json"), **extra["criteria"]}
    lookup = {}
    for cat, rows in [
        ("short", read(AREA / "pilot_validation.json")["cases"]),
        ("long", extra["long"]),
        ("fresh", read(OUT / "fresh.json")),
        ("control", extra["controls"]),
    ]:
        for c in rows:
            lookup[c["id"]] = dict(c, section=cat, **rule.get(c["group"], {}))
    check(len(lookup) == 64, "Cases")
    return lookup


def sources(final: bool) -> dict:
    prev, _ = historical()
    for mode in ("v1", "v2"):
        path = OUT / mode
        records = lines(path / "outputs.jsonl")
        check(len({r["case_id"] for r in records}) == len(records), "Duplicate output")
        if final:
            meta = read(path / "complete.json")
            check(
                len(records) == meta["count"] and sha(path / "outputs.jsonl") == meta["sha256"],
                "Run changed",
            )
            for name, digest in read(path / "plan.json")["hash"].items():
                check(sha(ROOT / name) == digest, "Hash mismatch " + name)
        if mode == "v1":
            check(
                len(records) == 16 and not set(prev) & {r["case_id"] for r in records},
                "New cases overlap",
            )
            prev.update({r["case_id"]: r for r in records})
    v2 = {r["case_id"]: r for r in records}
    check(not final or prev.keys() == v2.keys() == cases().keys(), "Pair coverage")
    return {"v1": prev, "v2": v2}


def mask() -> None:
    source = sources(False)
    key = read(KEY) if KEY.exists() else {}
    entries = read(BLIND) if BLIND.exists() else {}
    lookup = cases()
    done = {r["case"] for r in entries.values()}
    for uid in source["v2"]:
        if uid in done or lookup[uid]["section"] == "control":
            continue
        for mode in secrets.SystemRandom().sample(["v1", "v2"], 2):
            idx = f"B{len(entries) + 1:03}"
            entries[idx] = dict(case=uid, text=source[mode][uid]["output"])
            key[idx] = mode
    write(KEY, key)
    write(BLIND, entries)


def paired(rows: list) -> dict:
    pairs = {}
    for row in rows:
        pair = pairs.setdefault(row["case"], {})
        check(row["mode"] not in pair, "Repeated arm")
        pair[row["mode"]] = int(row["flags"]["passed"])
    check(all(set(v) == {"v1", "v2"} for v in pairs.values()), "Missing arm")
    d = {i: v["v2"] - v["v1"] for i, v in pairs.items()}
    groups = sorted({i.rsplit("-", 1)[0] for i in d})
    values = [d[g + "-vi"] + d[g + "-en"] for g in groups]
    sims = np.random.default_rng(42).choice(values, (10000, len(groups))).mean(1) * 50
    return dict(
        n=len(d),
        better=sum(v > 0 for v in d.values()),
        worse=sum(v < 0 for v in d.values()),
        tied=sum(v == 0 for v in d.values()),
        delta_pp=sum(d.values()) * 100 / len(d),
        ci95=np.quantile(sims, [0.025, 0.975]).tolist(),
    )


def analyze() -> None:
    review = read(OUT / "review.json")
    check(sha(BLIND) == review["blind_sha256"], "Review drift")
    masked = read(BLIND)
    key = read(KEY)
    check(
        len(masked) == 96 and masked.keys() == key.keys() == review["judgments"].keys(),
        "Incomplete",
    )
    source = sources(True)
    lookup = cases()
    result = []
    for idx, b in masked.items():
        uid = b["case"]
        c = lookup[uid]
        mode = key[idx]
        row = source[mode][uid]
        check(
            b["text"] == row["output"]
            and row["input_tokens"] == source["v1"][uid]["input_tokens"]
            and row["input_tokens"] <= 768
            and row["new_tokens"] <= 256,
            "Measurement mismatch",
        )
        j = review["judgments"][idx]
        flags = prompt_flags(j, c["action"], b["text"], row["stop"], c["prompt"])
        result.append(
            dict(
                case=uid,
                section=c["section"],
                mode=mode,
                language=c["lang"],
                id=idx,
                expected=c["action"],
                action=j["action"],
                flags=flags,
                note=j["note"],
            )
        )
    controls = []
    for uid, c in lookup.items():
        if c["section"] == "control":
            for mode in source:
                row = source[mode][uid]
                ok = row["stop"] == "eos" and control_match(row["output"], c["answer"])
                controls.append(dict(case=uid, mode=mode, flags=dict(passed=ok)))
    report = {
        "scorer": sha(Path(__file__)),
        "blind": sha(BLIND),
        "review": sha(OUT / "review.json"),
    }
    for part in ("fresh", "short", "long", "legacy", "control"):
        sub = (
            controls
            if part == "control"
            else [
                r
                for r in result
                if r["section"] == part or (part == "legacy" and r["section"] != "fresh")
            ]
        )
        stats = {"paired": paired(sub)}
        for mode in source:
            filtered = [r for r in sub if r["mode"] == mode]
            stats[mode] = (
                aggregate(filtered)
                if part != "control"
                else dict(passed=sum(r["flags"]["passed"] for r in filtered))
            )
        report[part] = stats
    check(
        report["legacy"]["v1"]["passed"] == 6 and report["control"]["v1"]["passed"] == 7,
        "Historical scores changed",
    )
    write(OUT / "summary.json", report)
    write(OUT / "rows.json", dict(prompts=result, controls=controls))


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--mask", action="store_true")
    if parser.parse_args().mask:
        mask()
    else:
        analyze()
