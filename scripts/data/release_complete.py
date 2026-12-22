"""Filter the joint graph, then balance by domain, token range and action for human review."""

import json
import platform
import subprocess
from collections import Counter, defaultdict

from scripts.data.complete_long import (
    A_MANIFEST,
    B_MANIFEST,
    CONTEXTS,
    FINAL,
    HOLD,
    RUN,
    TASKS,
    B,
    group,
    quotas,
)
from scripts.data.scan_complete import pool
from scripts.data.select_long import lines, save

from domainprompt.data.e5_review import LEXICAL, NEAR, PILOT_LEXICAL, PILOT_LIMIT
from domainprompt.data.long_cases import LANGS, spec
from domainprompt.data.phase2 import ROOT, digest, require

DST = FINAL.parent / "long-v2-combined"


def origin(r: dict) -> str:
    if r["group_id"].startswith("LP2X-"):
        return "codex_supplement"
    if r["group_id"].startswith(("LP2-C-", "LP2-M-")):
        return "gemini_new"
    return "long-v2-a"


def read_graph(rows: list) -> tuple:
    scores = {r["group_id"]: r for r in lines(RUN / "v2_scores.jsonl")}
    require([r["group_id"] for r in rows] == list(scores), "score alignment")
    pilot = {g for g, row in scores.items() if row["pilot"] >= PILOT_LIMIT}
    edges = defaultdict(set)
    counts = Counter()
    for file, key in [("v2_edges.jsonl", "e5"), ("v2_lexical.jsonl", "lexical")]:
        for item in lines(RUN / file):
            a, b = item["a"], item["b"]
            if item.get("kind") == "pilot":
                pilot.add(a)
                continue
            require(a in scores and b in scores and a != b, "edge ids")
            edges[a].add(b)
            edges[b].add(a)
            counts[key] += 1
    return scores, pilot, edges, dict(counts)


def choose(rows: list, scores: dict, pilot: set, edges: dict, limits: Counter) -> tuple:
    index = {r["group_id"]: r for r in rows}
    kept = set()
    status = {}
    need = limits.copy()
    candidates = []
    for g, r in index.items():
        if set(r.get("notation_flags", [])) & HOLD:
            status[g] = ("hold_filter", None)
        elif g in pilot:
            status[g] = ("pilot", None)
        elif origin(r) == "long-v2-a":
            require(not kept & edges[g], "parent drift " + g)
            kept.add(g)
            status[g] = ("retained", None)
            if group(r) in limits:
                need[group(r)] -= 1
        else:
            candidates.append(g)
    require(min(need.values()) >= 0, "old quota")

    # Prefer B and then underrepresented settings. Ties favor fewer graph neighbors.
    def rank(g: str) -> tuple:
        return (len(edges[g]), scores[g]["cosine"], g)

    depth = Counter()
    priority = {}
    for g in sorted(candidates, key=rank):
        r = index[g]
        family = r["family_id"]
        priority[g] = (origin(r) != "gemini_new", depth[family], rank(g))
        depth[family] += 1
    for g in sorted(candidates, key=priority.get):
        bucket = group(index[g])
        related = kept & edges[g]
        if related:
            status[g] = ("near", min(related))
        elif need[bucket] <= 0:
            status[g] = ("reserve", None)
        else:
            kept.add(g)
            status[g] = ("retained", None)
            need[bucket] -= 1
    require(not kept & pilot and not any(kept & edges[g] for g in kept), "surviving similarity")
    require(len(status) == len(index) == len(rows), "decision count")
    return kept, status, +need


def inspect() -> tuple:
    rows = pool()
    scores, pilot, edges, counts = read_graph(rows)
    kept, status, gaps = choose(rows, scores, pilot, edges, quotas())
    ledger = []
    retained = []
    for r in rows:
        g = r["group_id"]
        state, peer = status[g]
        item = dict(
            group_id=g,
            domain=r["domain"],
            band=r["band"],
            action=r["action"],
            source_batch=origin(r),
            status=state,
            peer=peer,
            remaining=r.get("notation_flags", []),
            pilot_flag=g in pilot,
            neighbors=len(edges[g]),
            human_verified=False,
        )
        ledger.append(item)
        if g in kept:
            retained.append(r)
    print("graph", counts, "kept", len(retained), "gaps", gaps, flush=True)
    print(Counter((x["source_batch"], x["status"]) for x in ledger), flush=True)
    return retained, ledger, gaps, counts


def statistics(kept: list, ledger: list) -> dict:
    summary = {}
    for name in ("long-v2-a", "gemini_new", "codex_supplement"):
        summary[name] = dict(Counter(x["status"] for x in ledger if x["source_batch"] == name))
    domains = {}
    for d in spec()["quotas"]:
        subset = [r for r in kept if r["domain"] == d]
        domains[d] = dict(
            pairs=len(subset),
            bands=dict(Counter(r["band"] for r in subset)),
            actions=dict(Counter(r["action"] for r in subset)),
            sources=dict(Counter(origin(r) for r in subset)),
        )
    added = [r for r in kept if origin(r) == "codex_supplement"]
    return dict(
        sources=summary,
        by_domain=domains,
        pairs=len(kept),
        samples=2 * len(kept),
        bands=dict(Counter(r["band"] for r in kept)),
        actions=dict(Counter(r["action"] for r in kept)),
        pending_numbers=sum(bool(r.get("notation_flags")) for r in kept),
        additions=dict(
            families=len({r["family_id"] for r in added}),
            templates=len({r["pattern_id"] for r in added}),
            max_per_family=max(Counter(r["family_id"] for r in added).values()),
            by_topic=dict(Counter(r["subdomain"] for r in added)),
        ),
    )


def publish() -> None:
    import torch
    import transformers

    kept, ledger, gaps, counts = inspect()
    require(not gaps, "coverage incomplete")
    lengths = {r["group_id"]: r for r in lines(RUN / "lengths.jsonl")}
    measured = json.loads((RUN / "qwen.json").read_bytes())
    require(
        measured["rows"] == len(lengths) * 2 == len(ledger) * 2
        and measured["pool_sha256"] == digest(RUN / "supplement.jsonl"),
        "Qwen alignment",
    )
    for r in kept:
        g = r["group_id"]
        r["lengths"] = {lang: lengths[g][lang] for lang in LANGS}
        bounds = spec()["bands"][r["band"]]
        require(all(bounds[0] <= v <= bounds[1] for v in r["lengths"].values()), g)
        require(
            not r["human_verified"]
            and not r["approved_for_training"]
            and not r["approved_for_evaluation"]
            and r["state"] == "pending_review",
            g,
        )
        r["source_batch"] = origin(r)
        if origin(r) == "codex_supplement":
            r["parent_file"] = (RUN / "supplement.jsonl").relative_to(ROOT).as_posix()
            r["parent_sha256"] = measured["pool_sha256"]
    summary = statistics(kept, ledger)
    require(
        len(kept) == 15000 and summary["sources"]["long-v2-a"] == {"retained": 11761}, "preserve A"
    )
    for name, q in spec()["quotas"].items():
        require(
            summary["by_domain"][name]["bands"]
            == {k: q[k] + (q["reuse"] if k == "short" else 0) for k in spec()["bands"]},
            "quotas",
        )
    kept.sort(key=lambda r: (r["domain"], r["group_id"]))
    DST.mkdir(parents=True, exist_ok=True)
    save(DST / "candidate_pairs.jsonl", kept)
    save(DST / "decisions.jsonl", ledger)
    inputs = [
        B / "manifest.json",
        B / "cybersecurity.jsonl",
        B / "machine_learning.jsonl",
        FINAL / "manifest.json",
        FINAL / "candidate_pairs.jsonl",
        FINAL / "decisions.jsonl",
        FINAL / "corrections.jsonl",
        CONTEXTS,
        TASKS,
        ROOT / "configs/datasets/long_v1.json",
        ROOT / "configs/experiments/e00_pilot.yaml",
        ROOT / "planning/GEMINI_NEON_LONG_V2.md",
    ]
    inputs.extend(p for p in RUN.iterdir() if p.suffix in {".json", ".jsonl"})
    inputs.extend(
        ROOT / "scripts/data" / (s + ".py")
        for s in (
            "complete_long",
            "scan_complete",
            "release_complete",
            "check_long",
            "review_long_both",
            "extend_long",
            "screen_long_v2",
            "select_long",
            "scan_long_both",
            "make_long",
            "reconcile_long",
            "release_long_v2",
        )
    )
    inputs.extend(
        ROOT / "src/domainprompt/data" / (s + ".py")
        for s in ("phase2", "long_cases", "expansion_audit", "e5_review")
    )
    driver = subprocess.check_output(
        ["nvidia-smi", "--query-gpu=driver_version", "--format=csv,noheader"], text=True
    ).strip()
    meta = dict(
        revision="long-v2-combined",
        date="2026-12-21",
        seed=2242,
        task="DP-011",
        parent_manifest=A_MANIFEST,
        partner_manifest=B_MANIFEST,
        inputs={p.relative_to(ROOT).as_posix(): digest(p) for p in inputs},
        sha256={p.name: digest(p) for p in DST.glob("*.jsonl")},
        human_verified=False,
        approved_for_training=False,
        approved_for_evaluation=False,
        qwen_pool=measured,
        encoder=json.loads((RUN / "encoder.json").read_bytes()),
        edges_pool=counts,
        environment=dict(
            driver=driver,
            python=platform.python_version(),
            torch=torch.__version__,
            transformers=transformers.__version__,
        ),
        thresholds=dict(
            e5=NEAR, lexical=LEXICAL, pilot_e5=PILOT_LIMIT, pilot_lexical=PILOT_LEXICAL
        ),
        **summary,
    )
    save(DST / "manifest.json", [meta])
    print(summary)


if __name__ == "__main__":
    publish()
