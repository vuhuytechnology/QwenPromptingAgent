"""Emit a review-only cut with an ID-level exclusion and repair history."""

import json
import platform
import subprocess
from collections import Counter, defaultdict

from scripts.data.apply_long_repairs import CHANGES, PATCH_SHA, QUEUE_SHA, REV, A
from scripts.data.assign_long_v2 import PARENT
from scripts.data.extend_long import need
from scripts.data.review_long_both import duplicate_flags
from scripts.data.select_long import lines, save

from domainprompt.data.e5_review import LEXICAL, NEAR, PILOT_LEXICAL, PILOT_LIMIT
from domainprompt.data.long_cases import LANGS, spec
from domainprompt.data.phase2 import ROOT, digest, require

FINAL = ROOT / "data/processed/long-v2-a"


def group(r: dict) -> tuple:
    return r["domain"], r["band"], r["action"]


def pick(rows: dict, scores: dict, links: dict, excluded: set, remaining: Counter) -> tuple:
    kept = set()
    decisions = {}
    left = remaining.copy()

    def order(g: str) -> tuple:
        r = rows[g]
        tier = (
            0
            if g in CHANGES
            else 2
            if g.startswith("LP2-")
            else 3
            if (r.get("resolution") in {"codex_compact", "gemini_patch", "gemini_equivalent"})
            else 1
        )
        return (tier, tier == 2 and r["action"] != "clarify", len(links[g]), scores[g]["cosine"], g)

    for g in sorted(rows, key=order):
        conflict = links[g] & kept
        key = group(rows[g])
        if g in excluded:
            decisions[g] = ("pilot", None)
        elif conflict:
            decisions[g] = ("near", min(conflict))
        elif g.startswith("LP2-") and left[key] <= 0:
            decisions[g] = ("reserve", None)
        else:
            if g.startswith("LP2-"):
                left[key] -= 1
            decisions[g] = ("retained", None)
            kept.add(g)
    return kept, decisions, +left


def check_pool() -> tuple:
    rows = {r["group_id"]: r for r in lines(REV / "pool.jsonl")}
    scores = {r["group_id"]: r for r in lines(REV / "v2_scores.jsonl")}
    lengths = {r["group_id"]: r for r in lines(REV / "v2_lengths.jsonl")}
    require(rows.keys() == scores.keys() == lengths.keys(), "pool mismatch")
    links = defaultdict(set)
    excluded = {g for g, x in scores.items() if x["pilot"] >= PILOT_LIMIT}
    for path in ("v2_edges.jsonl", "v2_lexical.jsonl"):
        for r in lines(REV / path):
            a, b = r["a"], r["b"]
            if r.get("kind") == "pilot":
                excluded.add(a)
            else:
                links[a].add(b)
                links[b].add(a)
    original = list(lines(A / "baseline.jsonl"))
    kept, result, missing = pick(rows, scores, links, excluded, need(original))
    require(not missing, str(missing))
    require(set(CHANGES) <= kept, "four known gaps")
    require(not kept & excluded and not any(links[g] & kept for g in kept), "cross-screen")
    selected = [rows[g] for g in sorted(kept)]
    flags, exact = duplicate_flags(selected)
    require(not flags and not any(exact.values()), "exact duplicate")
    for r in selected:
        g = r["group_id"]
        r["lengths"] = {lang: lengths[g][lang] for lang in LANGS}
        require(
            r["human_verified"] is False
            and not r["approved_for_training"]
            and not r["approved_for_evaluation"]
            and r["state"] == "pending_review",
            g,
        )
        lo, hi = spec()["bands"][r["band"]]
        require(all(lo <= n <= hi for n in r["lengths"].values()), g)
    previous = {r["group_id"]: r for r in lines(A / "audit.jsonl")}
    repairs = {r["group_id"]: r for r in lines(REV / "repairs.jsonl")}
    ledger = []
    for g, r in previous.items():
        role = r["resolution"]
        if g in repairs:
            role = repairs[g]["resolution"]
        if g in result:
            disposition, peer = result[g]
        elif r["representative"]:
            disposition, peer = "near", r["representative"]
        elif role in {"pilot", "hold_parent"}:
            disposition, peer = role, None
        else:
            require(repairs[g]["held"], g)
            disposition, peer = "number_review", None
        ledger.append(
            dict(
                group_id=g,
                domain=r["domain"],
                band=r["band"],
                resolution=role,
                status=disposition,
                peer=peer,
                flags=r["previous_flags"],
                remaining=repairs.get(g, {}).get("alerts", []),
            )
        )
    for g, r in rows.items():
        if g.startswith("LP2-"):
            disposition, peer = result[g]
            ledger.append(
                dict(
                    group_id=g,
                    domain=r["domain"],
                    band=r["band"],
                    resolution="new",
                    status=disposition,
                    peer=peer,
                    flags=[],
                    remaining=[],
                )
            )
    require(all(x["peer"] in kept for x in ledger if x["peer"]), "missing representative")
    require({r["group_id"] for r in ledger if r["status"] == "retained"} == kept, "missing ID")
    return selected, ledger


def main() -> None:
    import torch
    import transformers

    selected, ledger = check_pool()
    by_domain = {
        d: dict(Counter(r["band"] for r in selected if r["domain"] == d)) for d in spec()["quotas"]
    }
    kept = Counter(r["domain"] for r in selected)
    sources = Counter(r.get("resolution", "new") for r in selected)
    previous = Counter(r["status"] for r in ledger if r["resolution"] != "new")
    fresh = Counter(r["status"] for r in ledger if r["resolution"] == "new")
    required = {
        d: {
            b: spec()["quotas"][d][b]
            + (spec()["quotas"][d]["reuse"] if b == "short" else 0)
            - by_domain[d].get(b, 0)
            for b in spec()["bands"]
        }
        for d in by_domain
    }
    require(sum(previous.values()) == 15000, "original accounting")
    require(kept["general"] == kept["software_engineering"] == 3750, "assigned domains")
    require(all(n >= 0 for q in required.values() for n in q.values()), "domain capacity")
    print(kept, sources, previous, fresh, required, flush=True)
    FINAL.mkdir(parents=True, exist_ok=True)
    save(FINAL / "candidate_pairs.jsonl", selected)
    save(FINAL / "decisions.jsonl", ledger)
    save(
        FINAL / "corrections.jsonl",
        [dict(group_id=g, patch=p, source="codex") for g, p in CHANGES.items()]
        + list(lines(REV / "repairs.jsonl")),
    )
    include = [p for p in REV.iterdir() if p.is_file()] + [
        A / "audit.jsonl",
        A / "baseline.jsonl",
        A / "additions.jsonl",
        ROOT / "configs/datasets/long_v1.json",
        ROOT / "configs/experiments/e00_pilot.yaml",
    ]
    include.extend((ROOT / "configs/datasets").glob("long_v2_*.txt"))
    include.extend(
        ROOT / "scripts/data" / (k + ".py")
        for k in (
            "assign_long_v2",
            "reconcile_long",
            "extend_long",
            "apply_long_repairs",
            "screen_long_v2",
            "release_long_v2",
            "scan_long_both",
            "check_long",
            "make_long",
            "select_long",
            "review_long_both",
        )
    )
    include.extend(
        ROOT / "src/domainprompt/data" / (k + ".py")
        for k in ("e5_review", "expansion_audit", "phase2", "long_cases")
    )
    driver = subprocess.check_output(
        ["nvidia-smi", "--query-gpu=driver_version", "--format=csv,noheader"], text=True
    ).strip()
    meta = dict(
        revision="long-v2-a",
        date="2026-12-21",
        task="DP-011",
        seed=42,
        pairs=len(selected),
        samples=len(selected) * 2,
        by_domain=by_domain,
        remaining=required,
        sources=dict(sources),
        old=dict(previous),
        fresh=dict(fresh),
        actions=dict(Counter(r["action"] for r in selected)),
        retained_notation_flags=sum(bool(r.get("notation_flags")) for r in selected),
        parent=PARENT,
        partner_repairs=PATCH_SHA,
        queue=QUEUE_SHA,
        environment=dict(
            driver=driver,
            torch=torch.__version__,
            transformers=transformers.__version__,
            python=platform.python_version(),
        ),
        encoder=json.loads((REV / "encoder.json").read_bytes()),
        qwen_pool=json.loads((REV / "qwen.json").read_bytes()),
        limits=dict(e5=NEAR, lexical=LEXICAL, pilot=PILOT_LIMIT, pilot_lexical=PILOT_LEXICAL),
        inputs={p.relative_to(ROOT).as_posix(): digest(p) for p in include},
        sha256={p.name: digest(p) for p in FINAL.glob("*.jsonl")},
        human_verified=False,
        approved_for_training=False,
        approved_for_evaluation=False,
    )
    save(FINAL / "manifest.json", [meta])


if __name__ == "__main__":
    main()
