"""Lock and run DP024 follow-up evaluation (A/B/C/D on 48 new prompts + old-96 regression)."""

import argparse
import platform
import random
import subprocess
import time
from collections import Counter, defaultdict
from datetime import datetime
from importlib.metadata import version
from pathlib import Path

import yaml
from scripts.evaluation.dp024_gemini_independent import (
    ADAPTER_DIR,
    ADAPTER_WEIGHTS,
    DOMAINS,
    EXCLUDED_HOLDOUTS,
    MARKETING_RE,
    PERMITTED_OVERLAP_SOURCES,
    PII_RE,
    extract_texts,
    norm_text,
    raw_lower,
)

from domainprompt.inference.e04 import request
from domainprompt.optimization import clarify, privacy_filter
from domainprompt.retrieval.e03 import create, read
from domainprompt.training.inputs import REV, ROOT, SYSTEM, check, sha

STUDY = ROOT / "experiments/E02_sft_qlora/DP024_gemini_followup_v1"
RUN_MD = STUDY / "RUN.md"
CASES = STUDY / "cases.json"
RUBRIC = STUDY / "rubric.json"
AUDIT_24 = STUDY / "implicit_audit_24.json"
OVERLAP = STUDY / "overlap_audit.json"
PRIV_BENCH = STUDY / "privacy_benchmark.json"
MANIFEST = STUDY / "manifest.json"

OLD_STUDY = ROOT / "experiments/E02_sft_qlora/DP024_gemini_independent_v1"
OLD_CASES = OLD_STUDY / "cases.json"
OLD_RUN = OLD_STUDY / "20261222T164447+0700"
P7_BLIND = ROOT / "experiments/E02_sft_qlora/DP024_bilingual_v1/20261222T151823+0700/blind.json"

ALL_OVERLAP_SOURCES = (
    *PERMITTED_OVERLAP_SOURCES,
    "experiments/E02_sft_qlora/DP024_gemini_independent_v1/cases.json",
)

ALLOWED_SUBTYPES = {
    "clarify_implicit": 8,
    "sufficient_control": 8,
    "privacy_protective": 4,
    "clarify_explicit": 4,
}


def validate_followup_suite(cases: list[dict], rubric: dict) -> dict:
    check(len(cases) == 48, f"Expected 48 cases, got {len(cases)}")
    check(len(rubric) == 24, f"Expected 24 rubric groups, got {len(rubric)}")
    check(len({c["id"] for c in cases}) == 48, "Duplicate case IDs")

    groups: dict[str, dict[str, dict]] = defaultdict(dict)
    for c in cases:
        check(c["domain"] in DOMAINS, f"Invalid domain: {c['domain']}")
        check(c["lang"] in ("vi", "en"), f"Invalid lang: {c['lang']}")
        check(c["subtype"] in ALLOWED_SUBTYPES, f"Invalid subtype: {c['subtype']}")
        check(c["id"] == f"{c['group']}-{c['lang']}", f"Bad ID: {c['id']}")
        prompt = c["prompt"]
        check(bool(prompt.strip()), f"Empty prompt: {c['id']}")
        check("<|" not in prompt and "|>" not in prompt, f"Chat marker in {c['id']}")
        check(not MARKETING_RE.search(prompt), f"Marketing term in {c['id']}")
        check(not PII_RE.search(prompt), f"PII/URL pattern in {c['id']}")
        groups[c["group"]][c["lang"]] = c

    check(len(groups) == 24, f"Expected 24 bilingual groups, got {len(groups)}")
    dom_cnt: Counter[str] = Counter()
    sub_cnt: Counter[str] = Counter()
    pair_links: dict[str, str] = {}

    for grp, pair in sorted(groups.items()):
        check(set(pair) == {"vi", "en"}, f"Missing VI/EN pair for {grp}")
        vi, en = pair["vi"], pair["en"]
        for fld in ("domain", "category", "subtype", "paired_with", "explicit_phrasing"):
            check(vi[fld] == en[fld], f"Parity mismatch {grp}.{fld}")
        check(grp in rubric, f"Missing rubric {grp}")
        check(rubric[grp]["expected_action"] == vi["category"], f"Action mismatch {grp}")
        dom_cnt[vi["domain"]] += 1
        sub_cnt[vi["subtype"]] += 1
        if vi["paired_with"]:
            pair_links[grp] = vi["paired_with"]

    for dom in DOMAINS:
        check(dom_cnt[dom] == 6, f"Domain {dom} expected 6 groups, got {dom_cnt[dom]}")
    for sub, exp in ALLOWED_SUBTYPES.items():
        check(sub_cnt[sub] == exp, f"Subtype {sub} expected {exp} groups, got {sub_cnt[sub]}")
    # Verify 1-to-1 bijection between F01..F08 and F09..F16
    check(len(pair_links) == 16, f"Expected 16 paired groups, got {len(pair_links)}")
    for src, dst in pair_links.items():
        check(pair_links.get(dst) == src, f"Asymmetric pair link {src} <-> {dst}")

    return dict(
        groups=24,
        cases=48,
        subtypes={k: sub_cnt[k] * 2 for k in ALLOWED_SUBTYPES},
        paired_control_links=8,
    )


def audit_overlap(cases: list[dict]) -> dict:
    case_norm = {c["id"]: norm_text(c["prompt"]) for c in cases}
    case_raw = {c["id"]: raw_lower(c["prompt"]) for c in cases}
    sources = []
    norm_hits = []
    raw_hits = []
    for rel in ALL_OVERLAP_SOURCES:
        path = ROOT / rel
        check(path.exists(), f"Missing source: {rel}")
        texts = extract_texts(path)
        nset = {norm_text(t) for t in texts}
        rset = {raw_lower(t) for t in texts}
        nh = [cid for cid, n in case_norm.items() if n in nset]
        rh = [cid for cid, r in case_raw.items() if r in rset]
        norm_hits.extend({"source": rel, "id": cid} for cid in nh)
        raw_hits.extend({"source": rel, "id": cid} for cid in rh)
        sources.append(
            dict(
                path=rel,
                rows=len(texts),
                exact_normalized_overlaps=len(nh),
                exact_raw_lower_overlaps=len(rh),
            )
        )
    check(not norm_hits and not raw_hits, f"Overlap detected: {norm_hits} {raw_hits}")
    return dict(
        checked_at=datetime.now().astimezone().isoformat(),
        normalization="NFKC + casefold + whitespace-joined \\w+ tokens",
        sources=sources,
        excluded_untouched=list(EXCLUDED_HOLDOUTS),
        total_exact_normalized_overlaps=0,
        total_exact_raw_lower_overlaps=0,
    )


def run_privacy_benchmark() -> dict:
    from tests.unit.test_privacy_filter import ADVERSARIAL_ALLOW, ADVERSARIAL_BLOCK

    old_raw = read(OLD_RUN / "raw_outputs.json")
    old_fb = [r for r in old_raw if r["arms"]["C"]["status"] == "review"]
    old_10_rows = []
    for r in old_fb:
        draft = r["arms"]["A"]["text"]
        _, old_st = privacy_filter.filter_old_privacy(draft)
        _, new_st = privacy_filter.filter_new_privacy(draft)
        old_10_rows.append(
            dict(id=r["id"], text=draft, old_status=old_st, new_status=new_st)
        )
    old_10_fixed = sum(x["new_status"] != "review" for x in old_10_rows)

    blind = read(P7_BLIND)
    p7_risks = []
    for label, uid in (("D02-vi", "V28"), ("D18-en", "V46"), ("D17-en (URL)", "V15")):
        txt = blind[uid]["text"]
        _, old_st = privacy_filter.filter_old_privacy(txt)
        _, new_st = privacy_filter.filter_new_privacy(txt)
        p7_risks.append(dict(id=label, blind=uid, old_status=old_st, new_status=new_st))

    p7_safe = []
    for label, uid in (("D15-en", "V09"), ("D15-vi", "V19"), ("D17-vi", "V13")):
        txt = blind[uid]["text"]
        _, old_st = privacy_filter.filter_old_privacy(txt)
        _, new_st = privacy_filter.filter_new_privacy(txt)
        p7_safe.append(dict(id=label, blind=uid, old_status=old_st, new_status=new_st))

    def eval_adv(fn) -> dict:
        false_blk = sum(fn(t)[1] == "review" for t in ADVERSARIAL_ALLOW)
        true_blk = sum(fn(t)[1] == "review" for t in ADVERSARIAL_BLOCK)
        missed = len(ADVERSARIAL_BLOCK) - true_blk
        return dict(
            allow_total=len(ADVERSARIAL_ALLOW),
            block_total=len(ADVERSARIAL_BLOCK),
            false_blocks=false_blk,
            true_blocks=true_blk,
            missed_risks=missed,
        )

    return dict(
        old_10_false_blocks=old_10_rows,
        old_10_fixed_count=old_10_fixed,
        phase7_risks=p7_risks,
        phase7_safe=p7_safe,
        adversarial_old=eval_adv(privacy_filter.filter_old_privacy),
        adversarial_new=eval_adv(privacy_filter.filter_new_privacy),
    )


def pinned_hashes() -> dict[str, str]:
    files = (
        RUN_MD,
        CASES,
        RUBRIC,
        AUDIT_24,
        OVERLAP,
        PRIV_BENCH,
        Path(privacy_filter.__file__),
        Path(clarify.__file__),
        Path(__file__),
        SYSTEM,
    )
    return {p.resolve().relative_to(ROOT).as_posix(): sha(p) for p in files}


def lock_suite() -> None:
    cases = read(CASES)
    rubric = read(RUBRIC)
    summary = validate_followup_suite(cases, rubric)
    print("Follow-up validation OK:", summary)

    audit = audit_overlap(cases)
    if OVERLAP.exists():
        OVERLAP.unlink()
    create(OVERLAP, audit)
    total_texts = sum(s["rows"] for s in audit["sources"])
    print(f"Overlap audit OK: 0 matches across {len(audit['sources'])} sources ({total_texts}).")

    pbench = run_privacy_benchmark()
    if PRIV_BENCH.exists():
        PRIV_BENCH.unlink()
    create(PRIV_BENCH, pbench)
    print(
        f"Privacy bench OK: old10 fixed {pbench['old_10_fixed_count']}/10 | "
        f"adv new={pbench['adversarial_new']} | old={pbench['adversarial_old']}"
    )

    manifest = dict(
        study="DP024_gemini_followup_v1",
        locked_at=datetime.now().astimezone().isoformat(),
        seed=42,
        system_v2=privacy_filter.SYSTEM_V2,
        model_revision=REV,
        adapter="E02-v1/checkpoint-01484",
        adapter_dir=ADAPTER_DIR.resolve().relative_to(ROOT).as_posix(),
        adapter_weights_sha256=sha(ADAPTER_WEIGHTS),
        rag=False,
        precision="bfloat16",
        mode="graph",
        batch=1,
        repetition_penalty=1.10,
        max_input_tokens=768,
        max_new_tokens=256,
        validation=summary,
        hashes=pinned_hashes(),
    )
    if MANIFEST.exists():
        MANIFEST.unlink()
    create(MANIFEST, manifest)
    print(f"Manifest locked: {MANIFEST}")


def verify_manifest() -> dict:
    manifest = read(MANIFEST)
    for rel, expected in manifest["hashes"].items():
        check(sha(ROOT / rel) == expected, f"Manifest hash mismatch: {rel}")
    check(sha(ADAPTER_WEIGHTS) == manifest["adapter_weights_sha256"], "Adapter SHA mismatch")
    check(manifest["system_v2"] == privacy_filter.SYSTEM_V2, "SYSTEM_V2 drift")
    return manifest


def run_old96_regression() -> Path:
    import torch
    from scripts.inference.e04 import init

    from domainprompt.inference.e02_runtime import Engine

    verify_manifest()
    cases = read(OLD_CASES)
    check(len(cases) == 96, "Expected 96 old cases")
    folder = STUDY / "regression_old96" / datetime.now().astimezone().strftime("%Y%m%dT%H%M%S%z")
    folder.mkdir(parents=True, exist_ok=False)
    print(f"Old-96 regression folder: {folder}", flush=True)

    args, _, _ = init(False)
    engine = Engine(*args)
    engine.setup("graph")
    for warm in ("Rewrite a note.", "Viết một câu chào.", "Suggest a title."):
        request(engine, warm, None)

    old_raw = {r["id"]: r for r in read(OLD_RUN / "raw_outputs.json")}
    out_rows = []
    t0 = time.perf_counter()
    for idx, q in enumerate(cases, start=1):
        prompt = q["prompt"]
        orig_sys = engine.system
        engine.system = privacy_filter.SYSTEM_V2
        try:
            draft_b, m_b = request(engine, prompt, None)
        finally:
            engine.system = orig_sys
        out_c, st_c = privacy_filter.filter_old_privacy(draft_b)
        out_d, st_d = privacy_filter.filter_new_privacy(draft_b)
        out_rows.append(
            dict(
                id=q["id"],
                subtype=q["subtype"],
                output_A_old=old_raw[q["id"]]["arms"]["A"]["text"],
                output_B_v2=draft_b,
                input_tokens_B=m_b["input_tokens"],
                output_tokens_B=m_b["output_tokens"],
                stop_B=m_b["stop"],
                e2e_ms_B=m_b["e2e_ms"],
                status_C_old_filter=st_c,
                output_C=out_c,
                status_D_new_filter=st_d,
                output_D=out_d,
            )
        )
        if idx % 16 == 0 or idx == 96:
            elapsed = time.perf_counter() - t0
            eta = elapsed * (96 - idx) / idx
            print(f"[old96 {idx:02d}/96] elapsed={elapsed:.1f}s ETA={eta:.1f}s", flush=True)

    create(folder / "raw_old96.json", out_rows)
    create(
        folder / "complete.json",
        dict(
            ended=datetime.now().astimezone().isoformat(),
            cases=96,
            peak_mib=torch.cuda.max_memory_allocated() / 2**20,
            raw_old96_sha256=sha(folder / "raw_old96.json"),
        ),
    )
    print(f"OLD-96 REGRESSION DONE: {folder.name}", flush=True)
    return folder


def run_fresh48() -> Path:
    import torch
    from scripts.inference.e04 import init

    from domainprompt.inference.e02_runtime import Engine

    manifest = verify_manifest()
    cases = read(CASES)
    check(len(cases) == 48, "Expected 48 new cases")
    e00_system = yaml.safe_load(SYSTEM.read_bytes())["system_prompt"]

    folder = STUDY / datetime.now().astimezone().strftime("%Y%m%dT%H%M%S%z")
    folder.mkdir(exist_ok=False)
    print(f"Fresh-48 run folder: {folder}", flush=True)

    try:
        args, _, init_hashes = init(False)
        engine = Engine(*args)
        check(str(engine.model.dtype) == "torch.bfloat16", "Must be BF16")
        check(abs(args[4] - 1.10) < 1e-6, "Must be penalty 1.10")
        check(args[3].get("do_sample") is False, "Must be greedy")
        combined_hashes = dict(init_hashes)
        combined_hashes.update(manifest["hashes"])

        create(
            folder / "plan.json",
            dict(
                study="DP024_gemini_followup_v1",
                started=datetime.now().astimezone().isoformat(),
                hashes=combined_hashes,
                manifest_sha256=sha(MANIFEST),
                system_a=e00_system,
                system_b=privacy_filter.SYSTEM_V2,
                model=REV,
                adapter="E02-v1/checkpoint-01484",
                adapter_weights_sha256=manifest["adapter_weights_sha256"],
                seed=42,
                rag=False,
                device=torch.cuda.get_device_name(),
                precision=str(engine.model.dtype),
                mode="graph",
                driver=subprocess.check_output(
                    ["nvidia-smi", "--query-gpu=driver_version", "--format=csv,noheader"],
                    text=True,
                ).strip(),
                python=platform.python_version(),
                versions={k: version(k) for k in ("torch", "transformers", "peft", "numpy")},
                batch=1,
                decoding=args[3],
                penalty=args[4],
                buckets=args[5],
            ),
        )

        engine.setup("graph")
        for warm in ("Rewrite a note.", "Viết một câu chào.", "Suggest a title."):
            request(engine, warm, None)
        torch.cuda.reset_peak_memory_stats()

        rng = random.Random(42)
        ordered = list(cases)
        rng.shuffle(ordered)

        raw_rows = []
        quads = []
        t0 = time.perf_counter()
        for idx, q in enumerate(ordered, start=1):
            prompt = q["prompt"]
            engine.system = e00_system
            draft_a, m_a = request(engine, prompt, None)

            engine.system = privacy_filter.SYSTEM_V2
            try:
                draft_b, m_b = request(engine, prompt, None)
            finally:
                engine.system = e00_system

            tc = time.perf_counter_ns()
            text_c, st_c = privacy_filter.filter_old_privacy(draft_b)
            c_ms = (time.perf_counter_ns() - tc) / 1e6

            td = time.perf_counter_ns()
            text_d, st_d = privacy_filter.filter_new_privacy(draft_b)
            d_ms = (time.perf_counter_ns() - td) / 1e6

            raw_rows.append(
                dict(
                    id=q["id"],
                    order=idx,
                    arms=dict(
                        A=dict(
                            text=draft_a,
                            status="base",
                            input_tokens=m_a["input_tokens"],
                            output_tokens=m_a["output_tokens"],
                            stop=m_a["stop"],
                            ttft_ms=m_a["ttft_ms"],
                            e2e_ms=m_a["e2e_ms"],
                            tps=m_a["tps"],
                            extra_ms=0.0,
                        ),
                        B=dict(
                            text=draft_b,
                            status="system_v2",
                            input_tokens=m_b["input_tokens"],
                            output_tokens=m_b["output_tokens"],
                            stop=m_b["stop"],
                            ttft_ms=m_b["ttft_ms"],
                            e2e_ms=m_b["e2e_ms"],
                            tps=m_b["tps"],
                            extra_ms=0.0,
                        ),
                        C=dict(text=text_c, status=st_c, extra_ms=c_ms),
                        D=dict(text=text_d, status=st_d, extra_ms=d_ms),
                    ),
                )
            )
            quads.extend(
                (
                    (q["id"], "A", draft_a),
                    (q["id"], "B", draft_b),
                    (q["id"], "C", text_c),
                    (q["id"], "D", text_d),
                )
            )
            if idx % 8 == 0 or idx == 48:
                elapsed = time.perf_counter() - t0
                eta = elapsed * (48 - idx) / idx
                print(
                    f"[fresh48 {idx:02d}/48] elapsed={elapsed:.1f}s ETA={eta:.1f}s last={q['id']}",
                    flush=True,
                )

        check(len(raw_rows) == 48 and len(quads) == 192, "Incomplete run count")
        rng.shuffle(quads)
        blind_map: dict[tuple[str, str], str] = {}
        mapping: dict[str, dict[str, str]] = {}
        for cid, arm, text in quads:
            uid = blind_map.setdefault((cid, text), f"F{len(blind_map) + 1:03d}")
            mapping.setdefault(cid, {})[arm] = uid

        blind_json = {uid: dict(case=cid, text=text) for (cid, text), uid in blind_map.items()}
        create(folder / "blind.json", blind_json)
        create(folder / "mapping.json", mapping)
        create(folder / "raw_outputs.json", raw_rows)
        create(
            folder / "complete.json",
            dict(
                ended=datetime.now().astimezone().isoformat(),
                cases=48,
                arm_outputs=192,
                unique_blind_items=len(blind_json),
                peak_mib=torch.cuda.max_memory_allocated() / 2**20,
                reserved_mib=torch.cuda.max_memory_reserved() / 2**20,
                hashes={
                    f: sha(folder / f)
                    for f in ("plan.json", "blind.json", "mapping.json", "raw_outputs.json")
                },
            ),
        )
        print(
            f"FRESH-48 DONE: {folder.name} | 48 prompts | 192 outputs | "
            f"{len(blind_json)} unique blind items | "
            f"peak VRAM {torch.cuda.max_memory_allocated() / 2**20:.1f} MiB",
            flush=True,
        )
        return folder
    except Exception as exc:
        create(folder / "error.json", dict(error=type(exc).__name__, detail=str(exc)))
        raise


def main() -> None:
    parser = argparse.ArgumentParser()
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument("--lock", action="store_true")
    group.add_argument("--regression-old96", action="store_true")
    group.add_argument("--run", action="store_true")
    args = parser.parse_args()
    if args.lock:
        lock_suite()
    elif args.regression_old96:
        run_old96_regression()
    else:
        run_fresh48()


if __name__ == "__main__":
    main()
