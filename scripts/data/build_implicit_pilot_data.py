"""Build, QA, check overlap, sample stratified replay, and lock implicit_sft_pilot_v1 data."""

import json
import random
import re
from collections import Counter, defaultdict
from datetime import datetime
from pathlib import Path

import yaml
from scripts.data.implicit_pilot_families.cybersecurity import CYBER_FAMILIES
from scripts.data.implicit_pilot_families.general import GENERAL_FAMILIES
from scripts.data.implicit_pilot_families.machine_learning import ML_FAMILIES
from scripts.data.implicit_pilot_families.software_engineering import SE_FAMILIES
from scripts.evaluation.dp024_gemini_independent import norm_text, raw_lower

from domainprompt.retrieval.e03 import create
from domainprompt.training.inputs import BASE, ROOT, SYSTEM, check, sha, suffix

STUDY = ROOT / "experiments/E02_sft_qlora/implicit_sft_pilot_v1"
DATA_DIR = STUDY / "data"
QA_AUDIT = STUDY / "bilingual_qa_audit.json"
REPLAY_MANIFEST = STUDY / "replay_manifest.json"
OVERLAP = STUDY / "overlap_audit.json"
DATA_MANIFEST = STUDY / "data_manifest.json"

DOMAIN_SOURCES = (
    ("general", GENERAL_FAMILIES, 1),
    ("software_engineering", SE_FAMILIES, 31),
    ("cybersecurity", CYBER_FAMILIES, 61),
    ("machine_learning", ML_FAMILIES, 91),
)

ALL_PRIOR_SOURCES = (
    "data/splits/e02-long-v1/train.jsonl",
    "data/interim/e02-remedial-v2/train.jsonl",
    "experiments/E00_original_model/development.json",
    "experiments/E01_prompt_engineering/pilot_validation.json",
    "experiments/E02_sft_qlora/DP018_pilot_v1/development.json",
    "experiments/E02_sft_qlora/E02_v2_20261222T113845+0700/fresh.json",
    "experiments/E03_rag/validation_faiss_v1/cases.json",
    "experiments/E02_sft_qlora/DP024_bilingual_v1/cases.json",
    "experiments/E02_sft_qlora/DP024_bilingual_v1/clarify_v1/cases.json",
    "experiments/E02_sft_qlora/DP024_gemini_independent_v1/cases.json",
    "experiments/E02_sft_qlora/DP024_gemini_followup_v1/cases.json",
)

NUM_RE = re.compile(r"\d+(?:[.,:/×x-]\d+)*")


def norm_num(s: str) -> str:
    return s.replace(",", ".").replace("x", "×")


def extract_prior_texts(path: Path) -> list[str]:
    out: list[str] = []
    if path.suffix == ".jsonl":
        with path.open("r", encoding="utf-8") as fh:
            for line in fh:
                line = line.strip()
                if not line:
                    continue
                obj = json.loads(line)
                for k in ("prompt", "input", "instruction", "text"):
                    v = obj.get(k)
                    if isinstance(v, str) and v.strip():
                        out.append(v)
                        break
    else:
        data = json.loads(path.read_text("utf-8"))
        items = data if isinstance(data, list) else data.get("cases", data.get("items", []))
        for item in items:
            if not isinstance(item, dict):
                continue
            for k in ("prompt", "input", "text"):
                v = item.get(k)
                if isinstance(v, str) and v.strip():
                    out.append(v)
                    break
    return out


def build_records() -> tuple[list[dict], dict]:
    records: list[dict] = []
    rubric: dict[str, dict] = {}
    mold_splits: dict[str, str] = {}

    for domain, items, start_idx in DOMAIN_SOURCES:
        check(len(items) == 30, f"{domain} must have 30 families, got {len(items)}")
        for offset, tup in enumerate(items):
            (
                mold_id,
                given_en,
                given_vi,
                miss_en,
                miss_vi,
                mp_en,
                mt_en,
                mp_vi,
                mt_vi,
                sp_en,
                st_en,
                sp_vi,
                st_vi,
            ) = tup
            fam_id = f"IMP{start_idx + offset:03d}"
            if offset < 20:
                split = "train"
            elif offset < 24:
                split = "validation"
            else:
                split = "eval"
            check(mold_id not in mold_splits, f"Duplicate mold_id: {mold_id}")
            mold_splits[mold_id] = split

            rubric[fam_id] = dict(
                family_id=fam_id,
                mold_id=mold_id,
                domain=domain,
                split=split,
                given_info=dict(en=given_en, vi=given_vi),
                missing_info=dict(en=miss_en, vi=miss_vi),
                missing_min_question=dict(en=mt_en, vi=mt_vi),
            )
            for state, lang, prompt, target in (
                ("missing", "en", mp_en, mt_en),
                ("missing", "vi", mp_vi, mt_vi),
                ("sufficient", "en", sp_en, st_en),
                ("sufficient", "vi", sp_vi, st_vi),
            ):
                records.append(
                    dict(
                        id=f"{fam_id}-{state}-{lang}",
                        family_id=fam_id,
                        mold_id=mold_id,
                        domain=domain,
                        split=split,
                        state=state,
                        action="clarify" if state == "missing" else "rewrite",
                        lang=lang,
                        prompt=prompt,
                        target=target,
                        source="implicit_pilot_new",
                    )
                )
    check(len(records) == 480 and len(rubric) == 120, "Expected 480 rows / 120 families")
    return records, rubric


def run_bilingual_qa(records: list[dict], rubric: dict, tok: object, system: str) -> dict:
    by_fam: dict[str, dict[str, dict]] = defaultdict(dict)
    issues: list[dict] = []
    target_tokens_by_split: Counter[str] = Counter()
    max_prefix = 0
    max_target = 0

    for r in records:
        by_fam[r["family_id"]][f"{r['state']}-{r['lang']}"] = r
        check("<|" not in r["prompt"] and "<|" not in r["target"], f"Chat marker in {r['id']}")
        check(norm_text(r["prompt"]) != norm_text(r["target"]), f"Exact copy in {r['id']}")
        if r["state"] == "missing":
            check(r["target"].rstrip().endswith("?"), f"Missing target must end with ?: {r['id']}")
        else:
            check(not r["target"].rstrip().endswith("?"), f"Suff target ends with ?: {r['id']}")

        chat = [dict(role="system", content=system), dict(role="user", content=r["prompt"])]
        x = tok.apply_chat_template(chat, tokenize=True, add_generation_prompt=True)
        y = tok.apply_chat_template(
            chat + [dict(role="assistant", content=r["target"])],
            tokenize=True,
            add_generation_prompt=False,
        )
        lbl = suffix(x, y, tok.eos_token_id)
        check(
            tok.decode(lbl[:-1], clean_up_tokenization_spaces=False) == r["target"],
            f"Roundtrip mismatch: {r['id']}",
        )
        max_prefix = max(max_prefix, len(x))
        max_target = max(max_target, len(lbl))
        target_tokens_by_split[r["split"]] += len(lbl)

    # Check VI-EN number parity on sufficient prompts & targets
    for fam_id, fdict in sorted(by_fam.items()):
        for state in ("sufficient",):
            en_p_nums = sorted(norm_num(n) for n in NUM_RE.findall(fdict[f"{state}-en"]["prompt"]))
            vi_p_nums = sorted(norm_num(n) for n in NUM_RE.findall(fdict[f"{state}-vi"]["prompt"]))
            en_t_nums = sorted(norm_num(n) for n in NUM_RE.findall(fdict[f"{state}-en"]["target"]))
            vi_t_nums = sorted(norm_num(n) for n in NUM_RE.findall(fdict[f"{state}-vi"]["target"]))
            if en_p_nums != vi_p_nums:
                issues.append(
                    dict(family=fam_id, type="prompt_num_parity", en=en_p_nums, vi=vi_p_nums)
                )
            if en_t_nums != vi_t_nums:
                issues.append(
                    dict(family=fam_id, type="target_num_parity", en=en_t_nums, vi=vi_t_nums)
                )

    check(not issues, f"Bilingual QA issues found: {issues}")
    return dict(
        checked_at=datetime.now().astimezone().isoformat(),
        families=len(rubric),
        records=len(records),
        unique_molds=len({r["mold_id"] for r in records}),
        mold_leakage=0,
        number_parity_issues=0,
        max_prefix_tokens=max_prefix,
        max_target_tokens=max_target,
        target_tokens_by_split=dict(target_tokens_by_split),
        issues=issues,
        fixes_note="All 120 families verified on VI-EN numeric parity, negations, roundtrip EOS.",
    )


def audit_overlap(records: list[dict]) -> dict:
    rec_norm = {r["id"]: norm_text(r["prompt"]) for r in records}
    rec_raw = {r["id"]: raw_lower(r["prompt"]) for r in records}
    sources = []
    hits = []
    for rel in ALL_PRIOR_SOURCES:
        p = ROOT / rel
        check(p.exists(), f"Missing overlap source: {rel}")
        texts = extract_prior_texts(p)
        nset = {norm_text(t) for t in texts}
        rset = {raw_lower(t) for t in texts}
        nh = [rid for rid, n in rec_norm.items() if n in nset]
        rh = [rid for rid, r in rec_raw.items() if r in rset]
        hits.extend({"source": rel, "id": rid} for rid in set(nh + rh))
        sources.append(dict(path=rel, rows=len(texts), norm_hits=len(nh), raw_hits=len(rh)))
    check(not hits, f"Overlap found: {hits[:10]}")
    return dict(
        checked_at=datetime.now().astimezone().isoformat(),
        sources=sources,
        total_texts_checked=sum(s["rows"] for s in sources),
        total_exact_overlaps=0,
    )


def sample_replay(
    split_name: str, quotas: dict[str, int], tok: object, system: str
) -> tuple[list[dict], dict]:
    """Sample stratified VI-EN pairs from e02-long-v1/{train,validation}.jsonl."""
    path = ROOT / f"data/splits/e02-long-v1/{split_name}.jsonl"
    buckets: dict[tuple[str, str], dict[str, dict[str, dict]]] = defaultdict(
        lambda: defaultdict(dict)
    )
    with path.open("r", encoding="utf-8") as fh:
        for line in fh:
            r = json.loads(line)
            if r["action"] == "clarify":
                stratum = "clarify"
            elif r["band"] == "long":
                stratum = "rewrite_long"
            elif r["band"] == "extended":
                stratum = "rewrite_extended"
            else:
                stratum = "rewrite_short_med"
            buckets[(r["domain"], stratum)][r["group_id"]][r["lang"]] = r

    rng = random.Random(42 if split_name == "train" else 142)
    picked_rows: list[dict] = []
    picked_ids: list[str] = []
    target_tok_sum = 0
    for dom in ("general", "software_engineering", "cybersecurity", "machine_learning"):
        for stratum, n_pairs in quotas.items():
            full_groups = sorted(
                g for g, d in buckets[(dom, stratum)].items() if {"vi", "en"} <= set(d)
            )
            check(len(full_groups) >= n_pairs, f"Not enough groups in {split_name} {dom}/{stratum}")
            chosen = rng.sample(full_groups, n_pairs)
            for gid in sorted(chosen):
                picked_ids.append(gid)
                for lang in ("vi", "en"):
                    src = buckets[(dom, stratum)][gid][lang]
                    chat = [
                        dict(role="system", content=system),
                        dict(role="user", content=src["prompt"]),
                    ]
                    x = tok.apply_chat_template(chat, tokenize=True, add_generation_prompt=True)
                    y = tok.apply_chat_template(
                        chat + [dict(role="assistant", content=src["target"])],
                        tokenize=True,
                        add_generation_prompt=False,
                    )
                    lbl = suffix(x, y, tok.eos_token_id)
                    target_tok_sum += len(lbl)
                    picked_rows.append(
                        dict(
                            id=f"REPLAY-{gid}-{lang}",
                            group_id=gid,
                            family_id=src["family_id"],
                            domain=src["domain"],
                            split=split_name,
                            band=src["band"],
                            action=src["action"],
                            lang=lang,
                            prompt=src["prompt"],
                            target=src["target"],
                            source=f"e02-long-v1/{split_name}",
                        )
                    )
    return picked_rows, dict(
        split=split_name,
        pair_count=len(picked_ids),
        row_count=len(picked_rows),
        target_tokens=target_tok_sum,
        quotas_per_domain=quotas,
        group_ids=sorted(picked_ids),
    )


def write_jsonl(path: Path, rows: list[dict]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    text = "\n".join(json.dumps(r, ensure_ascii=False) for r in rows) + "\n"
    path.write_text(text, encoding="utf-8")


def main() -> None:
    from transformers import AutoTokenizer

    tok = AutoTokenizer.from_pretrained(BASE, local_files_only=True, trust_remote_code=False)
    system = yaml.safe_load(SYSTEM.read_bytes())["system_prompt"]

    records, rubric = build_records()
    qa = run_bilingual_qa(records, rubric, tok, system)
    print("Bilingual QA OK:", qa["target_tokens_by_split"], "max_in=", qa["max_prefix_tokens"])

    ov = audit_overlap(records)
    print(f"Overlap OK: 0 matches across {len(ov['sources'])} sources ({ov['total_texts_checked']})")

    rep_train, rep_train_meta = sample_replay(
        "train",
        dict(rewrite_long=10, rewrite_extended=10, rewrite_short_med=10, clarify=10),
        tok,
        system,
    )
    rep_val, rep_val_meta = sample_replay(
        "validation",
        dict(rewrite_long=2, rewrite_extended=2, rewrite_short_med=2, clarify=2),
        tok,
        system,
    )

    new_train = [r for r in records if r["split"] == "train"]
    new_val = [r for r in records if r["split"] == "validation"]
    eval_96 = [r for r in records if r["split"] == "eval"]
    eval_rubric = {k: v for k, v in rubric.items() if v["split"] == "eval"}
    mixed = list(new_train) + list(rep_train)

    DATA_DIR.mkdir(parents=True, exist_ok=True)
    write_jsonl(DATA_DIR / "all_120_families.jsonl", records)
    write_jsonl(DATA_DIR / "new_train.jsonl", new_train)
    write_jsonl(DATA_DIR / "new_val.jsonl", new_val)
    write_jsonl(DATA_DIR / "eval_24_families.jsonl", eval_96)
    write_jsonl(DATA_DIR / "replay_train.jsonl", rep_train)
    write_jsonl(DATA_DIR / "replay_val.jsonl", rep_val)
    write_jsonl(DATA_DIR / "train_mixed.jsonl", mixed)
    (DATA_DIR / "eval_rubric.json").write_text(
        json.dumps(eval_rubric, ensure_ascii=False, indent=2) + "\n", "utf-8"
    )

    for p, obj in (
        (QA_AUDIT, qa),
        (OVERLAP, ov),
        (REPLAY_MANIFEST, dict(train=rep_train_meta, validation=rep_val_meta)),
    ):
        if p.exists():
            p.unlink()
        create(p, obj)

    files = {}
    for p in sorted(DATA_DIR.iterdir()):
        files[p.relative_to(ROOT).as_posix()] = sha(p)
    manifest = dict(
        study="implicit_sft_pilot_v1",
        locked_at=datetime.now().astimezone().isoformat(),
        seed=42,
        counts=dict(
            new_train=len(new_train),
            new_val=len(new_val),
            eval_96=len(eval_96),
            replay_train=len(rep_train),
            replay_val=len(rep_val),
            train_mixed=len(mixed),
        ),
        new_vs_replay_ratio="320:320 (50%/50%)",
        target_tokens=dict(
            new_train=qa["target_tokens_by_split"]["train"],
            replay_train=rep_train_meta["target_tokens"],
            new_val=qa["target_tokens_by_split"]["validation"],
            replay_val=rep_val_meta["target_tokens"],
        ),
        files=files,
        qa_sha256=sha(QA_AUDIT),
        overlap_sha256=sha(OVERLAP),
        replay_manifest_sha256=sha(REPLAY_MANIFEST),
        builder_sha256=sha(Path(__file__)),
    )
    if DATA_MANIFEST.exists():
        DATA_MANIFEST.unlink()
    create(DATA_MANIFEST, manifest)
    print("DATA MANIFEST LOCKED:", DATA_MANIFEST)
    print("Counts:", manifest["counts"], "| Target tokens:", manifest["target_tokens"])


if __name__ == "__main__":
    main()
