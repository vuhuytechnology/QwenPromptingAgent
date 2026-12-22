"""Check every prompt with the pinned tokenizer and produce a review-only ledger."""

import json
import platform
import subprocess
from collections import Counter

from scripts.data.lexical_long import selected
from scripts.data.make_long import eligible, values
from scripts.data.select_long import DEST, lines, save

from domainprompt.data.e5_review import LEXICAL, NEAR, PILOT_LEXICAL, PILOT_LIMIT
from domainprompt.data.expansion_audit import BASE, qwen_lengths
from domainprompt.data.long_cases import DOMAINS, LANGS, OLD, spec
from domainprompt.data.phase2 import ROOT, digest, normalized, read_config, require


def validate_pair(r: dict, domain: str, number: int) -> None:
    code = next(k for k, v in DOMAINS.items() if v == domain)
    g = r["group_id"]
    require(g == f"LP1-{code}-{number:05d}" and r["domain"] == domain, g + " id/domain")
    require(r["source"] == "original_synthetic" and r["human_verified"] is False, g + " provenance")
    require(
        all(
            isinstance(r[k], str) and r[k].strip()
            for k in ("family_id", "pattern_id", "subdomain", "author", "intent", "rule")
        ),
        g + " metadata",
    )
    require(r["difficulty"] in {"easy", "medium", "hard"}, g + " difficulty")
    require(
        (r["action"] == "clarify" and isinstance(r["missing"], str) and r["missing"].strip())
        or (r["action"] == "rewrite" and r["missing"] is None),
        g + " missing",
    )
    for lang in LANGS:
        require(
            all(isinstance(r[lang][k], str) and r[lang][k].strip() for k in ("prompt", "target")),
            g + " prompt or target",
        )
    require(eligible(r), g + " language-independent checks")
    for kind in ("prompt", "target"):
        require(values(r["vi"][kind]) == values(r["en"][kind]), g + " numbers " + kind)
    if r["subdomain"] == "python" and r["action"] == "rewrite":
        for lang in LANGS:
            source = r[lang]["prompt"]
            code = source[source.index("def ") :].splitlines()[:2]
            require("\n".join(code) in r[lang]["target"], g + " code changed")


def chat_previews(rows: list) -> list:
    system = read_config("experiments/e00_pilot.yaml")["system_prompt"]
    return [
        dict(
            messages=[
                dict(role="system", content=system),
                dict(role="user", content=r[lang]["prompt"]),
                dict(role="assistant", content=r[lang]["target"]),
            ]
        )
        for r in rows
        for lang in LANGS
    ]


def counts(rows: list, field: str) -> dict:
    return dict(sorted(Counter(r[field] for r in rows).items()))


def summary(rows: list) -> dict:
    return dict(
        pairs=len(rows),
        rows=2 * len(rows),
        bands=counts(rows, "band"),
        actions=counts(rows, "action"),
        difficulty=counts(rows, "difficulty"),
        n_families=len(counts(rows, "family_id")),
        n_patterns=len(counts(rows, "pattern_id")),
        subdomains=dict(Counter(r.get("subdomain", "parent") for r in rows)),
        by_domain={
            d: counts([r for r in rows if r["domain"] == d], "band") for d in counts(rows, "domain")
        },
    )


def tokenizer_check(rows: list) -> tuple:
    from transformers import AutoTokenizer

    config = spec()
    tok = AutoTokenizer.from_pretrained(BASE, local_files_only=True, trust_remote_code=False)
    lengths = []
    for start in range(0, len(rows), 128):
        batch = rows[start : start + 128]
        data = [r[lang]["prompt"] for r in batch for lang in LANGS]
        sizes = [len(v) for v in tok(data, add_special_tokens=False, truncation=False)["input_ids"]]
        for j, r in enumerate(batch):
            lo, hi = config["bands"][r["band"]]
            vi, en = sizes[2 * j : 2 * j + 2]
            require(lo <= vi <= hi and lo <= en <= hi, r["group_id"] + " band")
            lengths.append(dict(vi=vi, en=en))
    maxima = qwen_lengths(chat_previews(rows))
    maxima["range_raw"] = {
        lang: [min(entry[lang] for entry in lengths), max(entry[lang] for entry in lengths)]
        for lang in LANGS
    }
    return lengths, maxima


def audit(rows: list, raw: list) -> list:
    flagged = set()
    pilots = set()
    for x in lines(DEST / "lexical.jsonl"):
        if x["kind"] == "pairs":
            flagged.update((x["a"], x["b"]))
        else:
            pilots.add(x["a"])
    out = []
    for r, x, length in zip(rows, lines(DEST / "e5.jsonl"), raw, strict=True):
        g = r["group_id"]
        require(x["group_id"] == g, g + " alignment")
        flags = []
        if x["near"]:
            flags.append("e5")
        if x["pilot_flag"]:
            flags.append("e5_pilot")
        if g in flagged:
            flags.append("lexical")
        if g in pilots:
            flags.append("lexical_pilot")
        out.append(
            {
                **x,
                "tokens": length,
                "flags": flags,
                "band": r["band"],
                "domain": r["domain"],
                "action": r["action"],
                "human_verified": False,
            }
        )
    return out


def flags(rows: list) -> dict:
    return dict(
        any=sum(bool(x["flags"]) for x in rows), **Counter(f for x in rows for f in x["flags"])
    )


def verify(only: bool = False) -> dict:
    config = spec()
    all_rows = selected()
    old = [r for r in all_rows if r["source"] == OLD.name]
    new = all_rows[len(old) :]
    require(not config["approved_for_training"] and not config["approved_for_evaluation"], "rights")
    for d in config["owners"]["codex"]:
        batch = [r for r in new if r["domain"] == d]
        require(
            Counter(r["band"] for r in batch)
            == Counter({k: config["quotas"][d][k] for k in config["bands"]}),
            d + " quota",
        )
        for i, r in enumerate(batch, 1):
            validate_pair(r, d, i)
    for field in ("prompt", "target"):
        seq = [normalized(r[lang][field]) for r in all_rows for lang in LANGS]
        if field == "prompt":
            require(len(set(seq)) == len(seq), "exact duplicate")
        else:
            n_repeat = len(seq) - len(set(seq))
    print("verified", len(all_rows), "repeated targets", n_repeat, flush=True)
    if only:
        return {}
    sizes, qwen = tokenizer_check(all_rows)
    ledger = audit(all_rows, sizes)
    save(DEST / "review.jsonl", ledger)
    print(qwen, flags(ledger), flags(ledger[len(old) :]), flush=True)
    return dict(
        new=summary(new),
        reused=summary(old),
        screened=summary(all_rows),
        qwen=qwen,
        flags_total=flags(ledger),
        flags_new=flags(ledger[len(old) :]),
        limits=dict(near=NEAR, lexical=LEXICAL, pilot=PILOT_LIMIT, pilot_lexical=PILOT_LEXICAL),
        repeated_normalized_targets=n_repeat,
        exact_duplicate_prompts=0,
        approved_for_training=False,
        approved_for_evaluation=False,
        human_verified=False,
    )


def manifest(stats: dict) -> None:
    import torch
    import transformers

    keys = [
        "configs/datasets/long_v1.json",
        "configs/datasets/long_topics.txt",
        "configs/datasets/long_tasks.tsv",
        "configs/experiments/e00_pilot.yaml",
        "src/domainprompt/data/long_cases.py",
        "src/domainprompt/data/long_text.py",
        "src/domainprompt/data/e5_review.py",
        "src/domainprompt/data/phase2.py",
        "src/domainprompt/data/expansion_audit.py",
        "scripts/data/make_long.py",
        "scripts/data/select_long.py",
        "scripts/data/lexical_long.py",
        "scripts/data/check_long.py",
    ]
    driver = subprocess.check_output(
        ["nvidia-smi", "--query-gpu=driver_version", "--format=csv,noheader"], text=True
    ).strip()
    stats.update(
        revision="long-v1-codex",
        date="2026-12-21",
        seed=spec()["seed"],
        parent_manifest_sha256=digest(OLD / "manifest.json"),
        selection=json.loads((DEST / "selection.json").read_bytes()),
        environment=dict(
            python=platform.python_version(),
            torch=torch.__version__,
            transformers=transformers.__version__,
            driver=driver,
        ),
        sha256={
            p.name: digest(p)
            for p in DEST.iterdir()
            if p.is_file() and p.suffix in (".jsonl", ".json") and p.name != "manifest.json"
        },
        inputs={k: digest(ROOT / k) for k in keys},
    )
    save(DEST / "manifest.json", [stats])


if __name__ == "__main__":
    manifest(verify())
