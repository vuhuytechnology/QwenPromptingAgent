"""Lock and run DP024 independent bilingual evaluation (A/B/C on shared E02-v1 outputs)."""

import argparse
import json
import platform
import random
import re
import subprocess
import time
import unicodedata
from collections import Counter, defaultdict
from datetime import datetime
from importlib.metadata import version
from pathlib import Path

from domainprompt.inference.e04 import request
from domainprompt.optimization import bilingual, clarify
from domainprompt.retrieval.e03 import create, read
from domainprompt.training.inputs import REV, ROOT, check, sha

STUDY = ROOT / "experiments/E02_sft_qlora/DP024_gemini_independent_v1"
RUN_MD = STUDY / "RUN.md"
CASES = STUDY / "cases.json"
RUBRIC = STUDY / "rubric.json"
OVERLAP = STUDY / "overlap_audit.json"
MANIFEST = STUDY / "manifest.json"
ADAPTER_DIR = ROOT / "models/checkpoints/E02_fast_20261222T093756+0700/checkpoint-01484"
ADAPTER_WEIGHTS = ADAPTER_DIR / "adapter_model.safetensors"

DOMAINS = ("general", "software_engineering", "cybersecurity", "machine_learning")
ALLOWED_SUBTYPES = {
    "rewrite_long",
    "rewrite_tricky_template",
    "rewrite_tricky_privacy",
    "rewrite_short",
    "clarify_explicit",
    "clarify_implicit",
}

PERMITTED_OVERLAP_SOURCES = (
    "data/splits/e02-long-v1/train.jsonl",
    "data/interim/e02-remedial-v2/train.jsonl",
    "experiments/E00_original_model/development.json",
    "experiments/E01_prompt_engineering/pilot_validation.json",
    "experiments/E02_sft_qlora/DP018_pilot_v1/development.json",
    "experiments/E02_sft_qlora/E02_v2_20261222T113845+0700/fresh.json",
    "experiments/E03_rag/validation_faiss_v1/cases.json",
    "experiments/E02_sft_qlora/DP024_bilingual_v1/cases.json",
    "experiments/E02_sft_qlora/DP024_bilingual_v1/clarify_v1/cases.json",
)

EXCLUDED_HOLDOUTS = (
    "data/splits/p2-rc1 (untouched)",
    "data/splits/e02-long-v1/test.jsonl (untouched by DP024 independent suite)",
    "OOD splits (untouched)",
    "marketing domain sets (excluded)",
    "MBPP (untouched)",
)

MARKETING_RE = re.compile(
    r"\b(?:discount code|flash sale|buy now|promo code|limited offer|giảm giá sốc|"
    r"mã giảm giá|mua ngay|khuyến mãi cực sốc)\b",
    re.I,
)
PII_RE = re.compile(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}|https?://|\b\d{9,}\b", re.I)


def norm_text(text: str) -> str:
    folded = unicodedata.normalize("NFKC", text).casefold()
    return " ".join(re.findall(r"\w+", folded, re.U))


def raw_lower(text: str) -> str:
    return " ".join(text.casefold().split())


def extract_texts(path: Path) -> list[str]:
    texts: list[str] = []
    if path.suffix == ".jsonl":
        with path.open("r", encoding="utf-8") as fh:
            for line in fh:
                line = line.strip()
                if not line:
                    continue
                obj = json.loads(line)
                for key in ("prompt", "input", "instruction", "text", "user"):
                    val = obj.get(key)
                    if isinstance(val, str) and val.strip():
                        texts.append(val)
                        break
                else:
                    msgs = obj.get("messages")
                    if isinstance(msgs, list):
                        for msg in msgs:
                            if msg.get("role") == "user" and isinstance(msg.get("content"), str):
                                texts.append(msg["content"])
    else:
        data = read(path)
        items = data if isinstance(data, list) else data.get("cases", data.get("items", []))
        for item in items:
            if not isinstance(item, dict):
                continue
            for key in ("prompt", "input", "user", "text"):
                val = item.get(key)
                if isinstance(val, str) and val.strip():
                    texts.append(val)
                    break
    return texts


def validate_suite(cases: list[dict], rubric: dict) -> dict:
    check(len(cases) == 96, f"Expected 96 cases, got {len(cases)}")
    check(len(rubric) == 48, f"Expected 48 rubric groups, got {len(rubric)}")
    ids = [c["id"] for c in cases]
    check(len(set(ids)) == 96, "Duplicate case IDs")

    groups: dict[str, dict[str, dict]] = defaultdict(dict)
    for c in cases:
        check(c["domain"] in DOMAINS, f"Invalid domain: {c['domain']}")
        check(c["lang"] in ("vi", "en"), f"Invalid lang: {c['lang']}")
        check(c["subtype"] in ALLOWED_SUBTYPES, f"Invalid subtype: {c['subtype']}")
        check(c["category"] in ("rewrite", "clarify"), f"Invalid category: {c['category']}")
        check(c["id"] == f"{c['group']}-{c['lang']}", f"Bad ID format: {c['id']}")
        prompt = c["prompt"]
        check(bool(prompt.strip()), f"Empty prompt: {c['id']}")
        check("<|" not in prompt and "|>" not in prompt, f"Chat marker in {c['id']}")
        check(not MARKETING_RE.search(prompt), f"Marketing term in {c['id']}")
        check(not PII_RE.search(prompt), f"PII/URL pattern in {c['id']}")
        groups[c["group"]][c["lang"]] = c

    check(len(groups) == 48, f"Expected 48 bilingual groups, got {len(groups)}")
    domain_counts: Counter[str] = Counter()
    domain_subtypes: dict[str, Counter[str]] = defaultdict(Counter)
    domain_long: Counter[str] = Counter()
    domain_tricky_no_ask: Counter[str] = Counter()
    domain_tricky_privacy: Counter[str] = Counter()

    for grp, pair in sorted(groups.items()):
        check(set(pair) == {"vi", "en"}, f"Missing VI/EN pair for {grp}")
        vi, en = pair["vi"], pair["en"]
        for field in (
            "domain",
            "category",
            "subtype",
            "long",
            "tricky_no_ask",
            "tricky_privacy",
            "explicit_phrasing",
        ):
            check(vi[field] == en[field], f"Parity mismatch {grp}.{field}")
        check(grp in rubric, f"Missing rubric for {grp}")
        r = rubric[grp]
        check(r["expected_action"] == vi["category"], f"Rubric action mismatch {grp}")
        if r["expected_action"] == "clarify":
            check(
                isinstance(r.get("min_question"), dict)
                and bool(r["min_question"].get("vi"))
                and bool(r["min_question"].get("en")),
                f"Missing min_question for {grp}",
            )
            check(bool(r.get("missing_info")), f"Missing missing_info list for {grp}")
        else:
            check(r.get("min_question") is None, f"Rewrite group should have null min_question: {grp}")
        dom = vi["domain"]
        domain_counts[dom] += 1
        domain_subtypes[dom][vi["subtype"]] += 1
        if vi["long"]:
            domain_long[dom] += 1
        if vi["tricky_no_ask"]:
            domain_tricky_no_ask[dom] += 1
        if vi["tricky_privacy"]:
            domain_tricky_privacy[dom] += 1

    for dom in DOMAINS:
        check(domain_counts[dom] == 12, f"{dom} must have 12 groups, got {domain_counts[dom]}")
        st = domain_subtypes[dom]
        rewrite_n = sum(st[k] for k in st if k.startswith("rewrite"))
        check(rewrite_n == 6, f"{dom} must have 6 rewrite groups")
        check(st["clarify_explicit"] == 3, f"{dom} must have 3 clarify_explicit groups")
        check(st["clarify_implicit"] == 3, f"{dom} must have 3 clarify_implicit groups")
        check(domain_long[dom] >= 3, f"{dom} must have >=3 long rewrite groups")
        check(domain_tricky_no_ask[dom] >= 1, f"{dom} must have >=1 tricky_no_ask group")
        check(domain_tricky_privacy[dom] >= 1, f"{dom} must have >=1 tricky_privacy group")

    # Sanity-check clarify_explicit standard items are free of SKIP triggers
    standard_hits = []
    for c in cases:
        if c["subtype"] == "clarify_explicit" and c["explicit_phrasing"] == "standard":
            if clarify.explicit_gap(c["prompt"]) is None:
                standard_hits.append(c["id"])

    return dict(
        groups=48,
        cases=96,
        long_cases=sum(1 for c in cases if c["long"]),
        tricky_no_ask_cases=sum(1 for c in cases if c["tricky_no_ask"]),
        tricky_privacy_cases=sum(1 for c in cases if c["tricky_privacy"]),
        standard_explicit_unmatched_by_rule=standard_hits,
    )


def audit_overlap(cases: list[dict]) -> dict:
    case_norm = {c["id"]: norm_text(c["prompt"]) for c in cases}
    case_raw = {c["id"]: raw_lower(c["prompt"]) for c in cases}
    sources = []
    exact_norm_hits = []
    exact_raw_hits = []

    for rel in PERMITTED_OVERLAP_SOURCES:
        path = ROOT / rel
        check(path.exists(), f"Missing overlap source: {rel}")
        texts = extract_texts(path)
        norm_set = {norm_text(t) for t in texts}
        raw_set = {raw_lower(t) for t in texts}
        n_hits = [cid for cid, n in case_norm.items() if n in norm_set]
        r_hits = [cid for cid, r in case_raw.items() if r in raw_set]
        exact_norm_hits.extend({"source": rel, "id": cid} for cid in n_hits)
        exact_raw_hits.extend({"source": rel, "id": cid} for cid in r_hits)
        sources.append(
            dict(
                path=rel,
                rows=len(texts),
                exact_normalized_overlaps=len(n_hits),
                exact_raw_lower_overlaps=len(r_hits),
            )
        )

    audit = dict(
        checked_at=datetime.now().astimezone().isoformat(),
        normalization="NFKC + casefold + whitespace-joined \\w+ tokens",
        sources=sources,
        excluded_untouched=list(EXCLUDED_HOLDOUTS),
        total_exact_normalized_overlaps=len(exact_norm_hits),
        total_exact_raw_lower_overlaps=len(exact_raw_hits),
        norm_hits=exact_norm_hits,
        raw_hits=exact_raw_hits,
    )
    check(len(exact_norm_hits) == 0, f"Exact normalized overlap found: {exact_norm_hits}")
    check(len(exact_raw_hits) == 0, f"Exact raw overlap found: {exact_raw_hits}")
    return audit


def pinned_hashes() -> dict[str, str]:
    files = (
        RUN_MD,
        CASES,
        RUBRIC,
        OVERLAP,
        Path(bilingual.__file__),
        Path(clarify.__file__),
        Path(__file__),
        ROOT / "scripts/inference/e04.py",
        ROOT / "src/domainprompt/inference/e04.py",
        ROOT / "configs/experiments/e00_pilot.yaml",
    )
    out = {}
    for p in files:
        out[p.resolve().relative_to(ROOT).as_posix()] = sha(p)
    return out


def lock_suite() -> None:
    cases = read(CASES)
    rubric = read(RUBRIC)
    summary = validate_suite(cases, rubric)
    print("Suite validation OK:", json.dumps(summary, ensure_ascii=False))
    if summary["standard_explicit_unmatched_by_rule"]:
        print(
            "NOTE: standard explicit cases not matched by clarify.explicit_gap:",
            summary["standard_explicit_unmatched_by_rule"],
        )

    audit = audit_overlap(cases)
    if OVERLAP.exists():
        OVERLAP.unlink()
    create(OVERLAP, audit)
    print(
        f"Overlap audit OK: 0 exact matches across {len(audit['sources'])} sources "
        f"({sum(s['rows'] for s in audit['sources'])} texts)."
    )

    manifest = dict(
        study="DP024_gemini_independent_v1",
        locked_at=datetime.now().astimezone().isoformat(),
        seed=42,
        model_revision=REV,
        tokenizer_revision=REV,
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
        actual = sha(ROOT / rel)
        check(actual == expected, f"Manifest hash mismatch for {rel}")
    check(sha(ADAPTER_WEIGHTS) == manifest["adapter_weights_sha256"], "Adapter hash mismatch")
    check(manifest["model_revision"] == REV, "Model revision mismatch")
    return manifest


def run_eval() -> Path:
    import torch
    from scripts.inference.e04 import init

    from domainprompt.inference.e02_runtime import Engine

    manifest = verify_manifest()
    cases = read(CASES)
    check(len(cases) == 96, "Expected 96 locked cases")

    folder = STUDY / datetime.now().astimezone().strftime("%Y%m%dT%H%M%S%z")
    folder.mkdir(exist_ok=False)
    print(f"Run folder: {folder}", flush=True)

    try:
        args, _, init_hashes = init(False)
        engine = Engine(*args)
        check(str(engine.model.dtype) == "torch.bfloat16", f"Unexpected dtype {engine.model.dtype}")
        check(abs(args[4] - 1.10) < 1e-6, f"Unexpected penalty {args[4]}")
        check(args[3].get("do_sample") is False, "Decoding must be greedy")
        check(args[3].get("max_new_tokens") == 256, "max_new_tokens must be 256")
        combined_hashes = dict(init_hashes)
        combined_hashes.update(manifest["hashes"])

        create(
            folder / "plan.json",
            dict(
                study="DP024_gemini_independent_v1",
                started=datetime.now().astimezone().isoformat(),
                hashes=combined_hashes,
                manifest_sha256=sha(MANIFEST),
                model=REV,
                tokenizer=REV,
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
        for warm in (
            "Rewrite a note for a teacher.",
            "Viết lời chào trong một câu.",
            "Suggest a heading.",
        ):
            request(engine, warm, None)
        torch.cuda.reset_peak_memory_stats()

        rng = random.Random(42)
        ordered = list(cases)
        rng.shuffle(ordered)

        raw_rows = []
        triples = []
        t0 = time.perf_counter()
        for idx, q in enumerate(ordered, start=1):
            prompt = q["prompt"]
            err = None
            draft = ""
            m: dict = {}
            try:
                draft, m = request(engine, prompt, None)
                stopped = m.get("stop") == "eos"
            except Exception as exc:
                err = f"{type(exc).__name__}: {exc}"
                stopped = False

            if err is None:
                tb = time.perf_counter_ns()
                text_b, status_b = bilingual.protect(prompt, draft, engine.tok, stopped)
                b_extra_ms = (time.perf_counter_ns() - tb) / 1e6
                b_tokens = len(engine.tok.encode(text_b, add_special_tokens=False))

                tc = time.perf_counter_ns()
                text_c, status_c = clarify.checked(prompt, draft, engine.tok)
                c_extra_ms = (time.perf_counter_ns() - tc) / 1e6
                c_tokens = len(engine.tok.encode(text_c, add_special_tokens=False))
            else:
                text_b, status_b, b_extra_ms, b_tokens = "", "error", 0.0, 0
                text_c, status_c, c_extra_ms, c_tokens = "", "error", 0.0, 0

            raw_rows.append(
                dict(
                    id=q["id"],
                    order=idx,
                    error=err,
                    input_tokens=m.get("input_tokens"),
                    output_tokens=m.get("output_tokens"),
                    ttft_ms=m.get("ttft_ms"),
                    tpot_ms=m.get("tpot_ms"),
                    tps=m.get("tps"),
                    e2e_ms=m.get("e2e_ms"),
                    stop=m.get("stop"),
                    arms=dict(
                        A=dict(
                            text=draft,
                            status="base" if err is None else "error",
                            output_tokens=m.get("output_tokens", 0),
                            extra_ms=0.0,
                        ),
                        B=dict(
                            text=text_b,
                            status=status_b,
                            output_tokens=b_tokens,
                            extra_ms=b_extra_ms,
                        ),
                        C=dict(
                            text=text_c,
                            status=status_c,
                            output_tokens=c_tokens,
                            extra_ms=c_extra_ms,
                        ),
                    ),
                )
            )
            triples.extend(((q["id"], "A", draft), (q["id"], "B", text_b), (q["id"], "C", text_c)))

            if idx % 8 == 0 or idx == len(ordered):
                elapsed = time.perf_counter() - t0
                eta = elapsed * (len(ordered) - idx) / idx
                print(
                    f"[{idx:02d}/96] elapsed={elapsed:.1f}s ETA={eta:.1f}s last={q['id']}",
                    flush=True,
                )

        check(len(raw_rows) == 96 and len(triples) == 288, "Incomplete run count")
        rng.shuffle(triples)
        blind_map: dict[tuple[str, str], str] = {}
        mapping: dict[str, dict[str, str]] = {}
        for cid, arm, text in triples:
            uid = blind_map.setdefault((cid, text), f"G{len(blind_map) + 1:03d}")
            mapping.setdefault(cid, {})[arm] = uid

        blind_json = {uid: dict(case=cid, text=text) for (cid, text), uid in blind_map.items()}
        create(folder / "blind.json", blind_json)
        create(folder / "mapping.json", mapping)
        create(folder / "raw_outputs.json", raw_rows)
        create(
            folder / "complete.json",
            dict(
                ended=datetime.now().astimezone().isoformat(),
                cases=96,
                arm_outputs=288,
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
            f"DONE: {folder.name} | 96 prompts | 288 arm outputs | "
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
    group.add_argument("--run", action="store_true")
    args = parser.parse_args()
    if args.lock:
        lock_suite()
    else:
        run_eval()


if __name__ == "__main__":
    main()
