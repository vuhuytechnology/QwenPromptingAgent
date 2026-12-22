"""Internal triage, without editing the submitted data or approving any labels."""

import json
import platform
import re
import subprocess
from collections import Counter, defaultdict
from pathlib import Path

from scripts.data.scan_long_both import A_HASH, B_HASH, OUT, B, load_all
from scripts.data.select_long import DEST, lines, save

from domainprompt.data.e5_review import LEXICAL, NEAR, PILOT_LEXICAL, PILOT_LIMIT
from domainprompt.data.long_cases import LANGS, OLD
from domainprompt.data.phase2 import MARKETING, PII, ROOT, digest, normalized, require

HOLDS = {"special", "pii_rule", "domain_rule"}
NUMBERS = {"digits_vi_en", "digits_rewrite", "multi_digit", "confirmed_gap"}
SIMILAR = {"e5", "lexical", "exact_prompt", "exact_target", "pilot"}
OBSERVED = {
    "LP1-M-00067": "Bản Việt ghi 300 ca, bản Anh thiếu cỡ mẫu.",
    "LP1-M-00662": "Bản Việt ghi 250 ca, bản Anh thiếu cỡ mẫu.",
    "LP1-C-00191": "Bản Anh không giữ đủ hai chênh lệch thời gian của RPO và RTO.",
    "LP1-M-00784": "Đối chiếu ngưỡng 0,95 và số đặc trưng giữa hai bản.",
}
STATES = ["hold", "numbers", "similar", "read"]


def batch(gid: str) -> str:
    if gid.startswith("DP25-"):
        return "parent"
    return "gemini_neon" if gid.startswith(("LP1-C-", "LP1-M-")) else "codex"


def route(flags: set) -> str:
    if flags & HOLDS:
        return "hold"
    if flags & NUMBERS:
        return "numbers"
    return "similar" if flags & SIMILAR else "read"


def content_flags(r: dict) -> set:
    flags = set()
    digits = {}
    for lang in LANGS:
        for key in ("prompt", "target"):
            s = r[lang][key]
            if "<|" in s:
                flags.add("special")
            if PII.search(s):
                flags.add("pii_rule")
            if MARKETING.search(s):
                flags.add("domain_rule")
            digits[lang, key] = Counter(re.findall(r"\d+", s))
        if r["action"] == "rewrite" and digits[lang, "prompt"] != digits[lang, "target"]:
            flags.add("digits_rewrite")
    for key in ("prompt", "target"):
        a, b = digits["vi", key], digits["en", key]
        if a != b:
            flags.add("digits_vi_en")
            if any(len(n) >= 2 for n in set(a) ^ set(b)):
                flags.add("multi_digit")
    if r["group_id"] in OBSERVED:
        flags.add("confirmed_gap")
    return flags


def duplicate_flags(rows: list) -> tuple:
    flagged = defaultdict(set)
    counts = {}
    for key in ("prompt", "target"):
        seen = {}
        n = 0
        for r in rows:
            gid = r["group_id"]
            for lang in LANGS:
                s = normalized(r[lang][key])
                if s in seen:
                    flagged[gid].add("exact_" + key)
                    flagged[seen[s]].add("exact_" + key)
                    n += 1
                else:
                    seen[s] = gid
        counts[key] = n
    return flagged, counts


def clusters(ids: list, labels: dict) -> tuple:
    parent = {k: k for k in ids}

    def root(x: str) -> str:
        while parent[x] != x:
            parent[x] = parent[parent[x]]
            x = parent[x]
        return x

    counts = Counter()
    for name in ["e5", "lexical"]:
        for row in lines(OUT / (name + "_edges.jsonl")):
            a, b = row["a"], row["b"]
            if row.get("kind") == "pilot":
                labels[a].add("pilot")
                counts["pilot_lexical"] += 1
                continue
            require(a in parent and b in parent and a != b, "edge ids")
            labels[a].add(name)
            labels[b].add(name)
            counts[name] += 1
            if batch(a) != batch(b):
                counts[name + "_between_batches"] += 1
            if (batch(a) == "gemini_neon") != (batch(b) == "gemini_neon"):
                counts[name + "_B_to_A"] += 1
            ra, rb = root(a), root(b)
            if ra != rb:
                parent[max(ra, rb)] = min(ra, rb)
    names = {k: root(k) for k in ids}
    sizes = Counter(names.values())
    counts["components_multi"] = sum(v > 1 for v in sizes.values())
    counts["largest_component"] = max(sizes.values())
    return names, sizes, dict(counts)


def stats(ledger: list) -> dict:
    return dict(
        pairs=len(ledger),
        samples=2 * len(ledger),
        flags=dict(Counter(f for r in ledger for f in r["flags"])),
        states=dict(Counter(r["state"] for r in ledger)),
        actions=dict(Counter(r["action"] for r in ledger)),
        bands=dict(Counter(r["band"] for r in ledger)),
        any_similarity=sum(bool(set(r["flags"]) & SIMILAR) for r in ledger),
        any_number=sum(bool(set(r["flags"]) & NUMBERS) for r in ledger),
        flagged=sum(bool(r["flags"]) for r in ledger),
    )


def report(rows: list) -> tuple:
    ids = [r["group_id"] for r in rows]
    labels, exact = duplicate_flags(rows)
    components, sizes, edges = clusters(ids, labels)
    meter = list(lines(OUT / "lengths.jsonl"))
    scores = list(lines(OUT / "cosine.jsonl"))
    ledger = []
    for r, info, t in zip(rows, scores, meter, strict=True):
        gid = r["group_id"]
        require(info["group_id"] == gid == t["group_id"], "audit alignment")
        flags = labels[gid] | content_flags(r)
        require(("e5" in flags) == (info["cosine"] >= NEAR), "E5 graph mismatch")
        if info["pilot"] >= PILOT_LIMIT:
            flags.add("pilot")
        comp = components[gid]
        ledger.append(
            dict(
                **info,
                component=comp,
                component_size=sizes[comp],
                batch=batch(gid),
                **{
                    k: r[k]
                    for k in ("family_id", "pattern_id", "domain", "band", "difficulty", "action")
                },
                lengths={lang: t[lang] for lang in LANGS},
                flags=sorted(flags),
                state=route(flags),
                note=OBSERVED.get(gid),
                human_verified=False,
            )
        )
    summary = dict(total=stats(ledger), by_batch={}, by_domain={}, edges=edges, exact=exact)
    for field in ("batch", "domain"):
        for key in sorted({r[field] for r in ledger}):
            subset = [r for r in ledger if r[field] == key]
            summary["by_" + field][key] = stats(subset)
    require(all(v["pairs"] == 3750 for v in summary["by_domain"].values()), "per-domain totals")
    return ledger, summary


def provenance(r: dict) -> str:
    origin = batch(r["group_id"])
    if origin == "parent":
        path = OLD / "candidate.jsonl"
    else:
        path = (B if origin == "gemini_neon" else DEST) / (r["domain"] + ".jsonl")
    return path.relative_to(ROOT).as_posix()


def main() -> None:
    import torch
    import transformers

    rows = load_all()
    ledger, summary = report(rows)
    print(summary["total"], summary["edges"], summary["exact"], flush=True)
    save(OUT / "review.jsonl", ledger)
    safe = []
    held = []
    for r, info in zip(rows, ledger, strict=True):
        fields = dict(
            parent_file=provenance(r),
            state=info["state"],
            flags=info["flags"],
            approved_for_training=False,
            approved_for_evaluation=False,
        )
        if info["state"] != "hold":
            safe.append({**r, **fields})
        else:
            held.append(dict(group_id=info["group_id"], **fields))
    save(OUT / "pending_review.jsonl", safe)
    save(OUT / "hold_ids.jsonl", held)
    inputs = {
        p.relative_to(ROOT).as_posix(): digest(p)
        for p in (
            DEST / "manifest.json",
            B / "manifest.json",
            OLD / "manifest.json",
            OLD / "candidate.jsonl",
            ROOT / "configs/datasets/long_v1.json",
            ROOT / "configs/experiments/e00_pilot.yaml",
            ROOT / "src/domainprompt/data/e5_review.py",
            ROOT / "src/domainprompt/data/phase2.py",
            ROOT / "src/domainprompt/data/expansion_audit.py",
            ROOT / "scripts/data/scan_long_both.py",
            ROOT / "scripts/data/check_long.py",
            ROOT / "scripts/data/lexical_long.py",
            ROOT / "scripts/data/select_long.py",
            Path(__file__).resolve(),
        )
    }
    require(A_HASH in inputs.values() and B_HASH in inputs.values(), "manifest pin")
    driver = subprocess.check_output(
        ["nvidia-smi", "--query-gpu=driver_version", "--format=csv,noheader"], text=True
    ).strip()
    save(
        OUT / "manifest.json",
        [
            dict(
                revision="long-v1-review",
                created="2026-12-21",
                task="DP-011",
                seed=42,
                approved_for_training=False,
                approved_for_evaluation=False,
                human_verified=False,
                inputs=inputs,
                sha256={
                    p.name: digest(p)
                    for p in sorted(OUT.iterdir())
                    if p.suffix in {".json", ".jsonl"} and p.name != "manifest.json"
                },
                environment=dict(
                    python=platform.python_version(),
                    torch=torch.__version__,
                    driver=driver,
                    transformers=transformers.__version__,
                ),
                e5=json.loads((OUT / "encoder.json").read_bytes()),
                qwen=json.loads((OUT / "qwen.json").read_bytes()),
                thresholds=dict(
                    e5=NEAR, lexical=LEXICAL, pilot_e5=PILOT_LIMIT, pilot_lexical=PILOT_LEXICAL
                ),
                **summary,
            )
        ],
    )


if __name__ == "__main__":
    main()
