"""Internal holdout evaluation for locked E02-v1 and E02-v2 adapters on e02-long-v1.

Strictly preserves test privacy: never prints or persists prompt, target, or generated text.
Reads validation and test splits in RAM without creating caches in the training directory.
"""

from __future__ import annotations

import argparse
import csv
import gc
import hashlib
import json
import math
import os
import platform
import re
import subprocess
import time
import unicodedata
from collections import defaultdict
from collections.abc import Iterable, Iterator
from datetime import datetime
from importlib.metadata import version
from pathlib import Path
from typing import Any

import torch
import yaml
from torch.nn import functional as F
from torch.nn.utils.rnn import pad_sequence

from domainprompt.training.inputs import (
    BASE,
    BASE_LOG,
    PIN,
    REV,
    ROOT,
    SPLIT,
    SYSTEM,
    check,
    sha,
    suffix,
    verify_split,
)

RUN_DIR = ROOT / "experiments/E02_sft_qlora/E02_holdout_20261222T125610+0700"
BASELINE_CFG = ROOT / "configs/inference/baseline.yaml"
REMEDIAL_TRAIN = ROOT / "data/interim/e02-remedial-v2/train.jsonl"
LOCK_FILE = ROOT / "requirements/phase04-win-py311.lock"

ADAPTERS: dict[str, Path] = {
    "v1": ROOT / "models/checkpoints/E02_fast_20261222T093756+0700/checkpoint-01484",
    "v2": ROOT / "models/checkpoints/E02_v2_20261222T113845+0700/checkpoint-00036",
}
EXPECTED_ADAPTER_SHA: dict[str, str] = {
    "v1": "359ad51a30a28d7eb6e44f2dec96762bc496ab723ff4ea87f0c693f6efd9713a",
    "v2": "4a74c87dc0d6fb5a3a161e807a5f2281fef83d4ba4d42759e00b9f9781329450",
}

SEED = 42
PENALTY = 1.1
MAX_INPUT_TOKENS = 768
MAX_NEW_TOKENS = 256
MAX_TOTAL_TOKENS = 1024
HEAD_CHUNK = 128
TF_MAX_ROWS = 8
TF_TOKEN_BUDGET = 4096
GEN_BATCH_SIZE = 8
EXPECTED_ROWS_PER_SPLIT = 2968
EXPECTED_GEN_ROWS_PER_SPLIT = 64

VIETNAMESE_RE = re.compile(r"[ăâêôơưđà-ÿạ-ỹ]", re.I)

TF_FIELDS = [
    "row_idx",
    "split",
    "model",
    "group_id",
    "family_id",
    "block",
    "domain",
    "band",
    "action",
    "pattern_id",
    "lang",
    "prefix_tokens",
    "target_tokens",
    "nll_sum",
    "raw_correct_tokens",
    "pen_correct_tokens",
    "raw_exact_match",
    "pen_exact_match",
    "raw_eos_correct",
    "pen_eos_correct",
    "raw_first_mismatch",
    "pen_first_mismatch",
    "target_ends_qmark",
    "target_text_sha256",
]

GEN_FIELDS = [
    "row_idx",
    "split",
    "model",
    "group_id",
    "family_id",
    "block",
    "domain",
    "band",
    "action",
    "pattern_id",
    "lang",
    "selection_sha256",
    "prefix_tokens",
    "target_tokens",
    "gen_tokens_with_eos",
    "gen_content_tokens",
    "gen_eos_id",
    "stop_reason",
    "gen_stop_eos",
    "gen_eos_match",
    "gen_exact_match",
    "gen_text_exact_match",
    "gen_norm_exact_match",
    "common_prefix_tokens",
    "gen_non_empty",
    "gen_ends_qmark",
    "target_ends_qmark",
    "gen_action_qmark_ok",
    "gen_lang_script_ok",
    "tf_pen_exact_match",
    "tf_gen_agree",
    "gen_tokens_sha256",
]


def now() -> str:
    return datetime.now().astimezone().isoformat(timespec="seconds")


def normalized(value: str) -> str:
    """Canonical normalization matching domainprompt.data.phase2.normalized."""
    folded = unicodedata.normalize("NFKC", value).casefold()
    return " ".join(re.findall(r"\w+", folded))


def write_json_atomic(path: Path, data: dict[str, Any]) -> None:
    tmp = path.with_suffix(path.suffix + ".tmp")
    tmp.write_text(
        json.dumps(data, ensure_ascii=False, indent=2, allow_nan=False) + "\n",
        encoding="utf8",
    )
    tmp.replace(path)


def write_csv_atomic(path: Path, fieldnames: list[str], rows: list[dict[str, Any]]) -> None:
    tmp = path.with_suffix(path.suffix + ".tmp")
    with tmp.open("w", encoding="utf8", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames, extrasaction="raise")
        writer.writeheader()
        writer.writerows(rows)
    tmp.replace(path)


def read_csv_rows(path: Path) -> list[dict[str, str]]:
    with path.open("r", encoding="utf8", newline="") as f:
        return list(csv.DictReader(f))


def fmt_duration(seconds: float) -> str:
    if not math.isfinite(seconds) or seconds < 0:
        return "--:--"
    total = int(round(seconds))
    mins, secs = divmod(total, 60)
    hrs, mins = divmod(mins, 60)
    if hrs > 0:
        return f"{hrs:02d}:{mins:02d}:{secs:02d}"
    return f"{mins:02d}:{secs:02d}"


def progress_bar(done: int, total: int, width: int = 22) -> str:
    ratio = min(max(done / total, 0.0), 1.0) if total else 1.0
    filled = int(round(ratio * width))
    return "[" + "#" * filled + "-" * (width - filled) + "]"


def select_generation_groups(
    index: dict[str, dict[str, Any]],
    split: str,
    seed: int = SEED,
) -> list[dict[str, Any]]:
    """Deterministically select 1 group_id per (domain, band, action) via SHA-256."""
    buckets: dict[tuple[str, str, str], list[dict[str, Any]]] = defaultdict(list)
    for row in index.values():
        if row["split"] == split:
            key = (row["domain"], row["band"], row["action"])
            buckets[key].append(row)
    check(len(buckets) == 32, f"Expected 32 strata for {split}, got {len(buckets)}")
    selected: list[dict[str, Any]] = []
    for key in sorted(buckets):
        scored = [
            (
                hashlib.sha256(f"{seed}|{split}|{item['group_id']}".encode()).hexdigest(),
                item,
            )
            for item in buckets[key]
        ]
        scored.sort(key=lambda pair: (pair[0], pair[1]["group_id"]))
        digest, chosen = scored[0]
        selected.append(
            dict(
                group_id=chosen["group_id"],
                domain=chosen["domain"],
                band=chosen["band"],
                action=chosen["action"],
                family_id=chosen["family_id"],
                block=chosen["block"],
                selection_sha256=digest,
            )
        )
    check(len(selected) == 32, f"Expected 32 selected pairs for {split}")
    return selected


def verify_environment_and_inputs() -> tuple[
    dict[str, Any], dict[str, dict[str, Any]], dict[str, Any]
]:
    """Verify split manifest (including test SHA-256), base model, adapters, and configs."""
    index = verify_split()
    manifest = json.loads((SPLIT / "manifest.json").read_bytes())
    check(sha(SPLIT / "manifest.json") == PIN, "Manifest SHA mismatch")
    check(sha(SPLIT / "test.jsonl") == manifest["files"]["test.jsonl"], "test.jsonl SHA mismatch")
    check(REMEDIAL_TRAIN.exists(), "Missing remedial train file")

    base_log = json.loads(BASE_LOG.read_bytes())
    check(base_log["model"]["revision"] == REV, "Base model revision mismatch")
    for filename, info in base_log["files"].items():
        check(sha(BASE / filename) == info["sha256"], f"Base file drift: {filename}")

    pilot = yaml.safe_load(SYSTEM.read_bytes())
    baseline = yaml.safe_load(BASELINE_CFG.read_bytes())
    check(
        pilot["precision"] == "bfloat16"
        and abs(float(pilot["repetition_penalty"]) - PENALTY) < 1e-9
        and baseline["seed"] == SEED
        and baseline["max_input_tokens"] == MAX_INPUT_TOKENS
        and baseline["max_new_tokens"] == MAX_NEW_TOKENS
        and baseline["total_token_budget"] == MAX_TOTAL_TOKENS
        and not baseline["do_sample"]
        and baseline["num_beams"] == 1
        and baseline["add_generation_prompt"],
        "Inference config drift",
    )

    adapter_meta: dict[str, dict[str, Any]] = {}
    for label, folder in ADAPTERS.items():
        ckpt = json.loads((folder / "checkpoint.json").read_bytes())
        weights_sha = sha(folder / "adapter_model.safetensors")
        cfg_sha = sha(folder / "adapter_config.json")
        check(
            weights_sha == EXPECTED_ADAPTER_SHA[label]
            and weights_sha == ckpt["files"]["adapter_model.safetensors"],
            f"Adapter weight SHA mismatch for {label}",
        )
        check(
            cfg_sha == ckpt["files"]["adapter_config.json"],
            f"Adapter config SHA mismatch {label}",
        )
        acfg = json.loads((folder / "adapter_config.json").read_bytes())
        check(
            acfg["r"] == 16
            and acfg["lora_alpha"] == 32
            and set(acfg["target_modules"]) == {"q_proj", "k_proj", "v_proj", "o_proj"}
            and acfg["peft_type"] == "LORA",
            f"Unexpected LoRA config for {label}",
        )
        adapter_meta[label] = dict(
            path=folder.relative_to(ROOT).as_posix(),
            step=ckpt["state"]["step"],
            adapter_model_sha256=weights_sha,
            adapter_config_sha256=cfg_sha,
            checkpoint_json_sha256=sha(folder / "checkpoint.json"),
        )

    check((RUN_DIR / "RUN.md").exists(), "Missing RUN.md")
    return (
        manifest,
        index,
        dict(pilot=pilot, baseline=baseline, adapters=adapter_meta, base_log=base_log),
    )


def build_length_batches(
    lengths: list[int],
    max_rows: int = TF_MAX_ROWS,
    token_budget: int = TF_TOKEN_BUDGET,
) -> Iterator[list[int]]:
    """Group row indices sorted descending by sequence length under a padded token budget."""
    pending = sorted(range(len(lengths)), key=lambda idx: lengths[idx], reverse=True)
    start = 0
    while start < len(pending):
        longest = lengths[pending[start]]
        size = min(max_rows, token_budget // longest)
        check(size > 0, f"Token budget {token_budget} below sequence length {longest}")
        yield pending[start : start + size]
        start += size


def score_sample_hidden(
    head: torch.nn.Module,
    hidden: torch.Tensor,
    prefix_ids: list[int],
    target_ids: list[int],
    penalty: float = PENALTY,
    chunk: int = HEAD_CHUNK,
) -> dict[str, int | float]:
    """Compute exact NLL, raw accuracy, and repetition-penalized exact match in vocab chunks.

    Repetition penalty follows HuggingFace Transformers RepetitionPenaltyLogitsProcessor:
    for each target position k, every unique token in prefix_ids + target_ids[:k] (excluding
    any padding) is penalized once: negative logits multiplied by penalty, positive divided.
    """
    target_len = len(target_ids)
    check(
        hidden.ndim == 2
        and hidden.shape[0] == target_len
        and target_len >= 2
        and len(prefix_ids) > 0,
        "Invalid hidden or token lengths",
    )
    device = hidden.device
    prefix_unique = torch.tensor(sorted(set(prefix_ids)), dtype=torch.long, device=device)
    seen = set(prefix_ids)
    first_occ: list[tuple[int, int]] = []
    for pos, tok_id in enumerate(target_ids[:-1]):
        if tok_id not in seen:
            seen.add(tok_id)
            first_occ.append((pos + 1, tok_id))
    target_tensor = torch.tensor(target_ids, dtype=torch.long, device=device)

    nll_sum = 0.0
    raw_correct = 0
    pen_correct = 0
    raw_first_mismatch = -1
    pen_first_mismatch = -1
    raw_eos_correct = False
    pen_eos_correct = False

    head_dtype = head.weight.dtype
    for start in range(0, target_len, chunk):
        end = min(start + chunk, target_len)
        sl = slice(start, end)
        logits = head(hidden[sl].to(head_dtype)).float()
        t_chunk = target_tensor[sl]

        nll_sum += float(F.cross_entropy(logits, t_chunk, reduction="sum").item())
        raw_eq = logits.argmax(dim=-1) == t_chunk
        raw_correct += int(raw_eq.sum().item())
        if raw_first_mismatch == -1 and not bool(raw_eq.all().item()):
            raw_first_mismatch = start + int((~raw_eq).nonzero(as_tuple=False)[0].item())
        if end == target_len:
            raw_eos_correct = bool(raw_eq[-1].item())

        if penalty != 1.0:
            if prefix_unique.numel() > 0:
                selected = logits[:, prefix_unique]
                logits[:, prefix_unique] = torch.where(
                    selected < 0, selected * penalty, selected / penalty
                )
            rows_idx: list[int] = []
            cols_idx: list[int] = []
            for start_k, tok_id in first_occ:
                if start_k < end:
                    k0 = max(start, start_k)
                    for k in range(k0, end):
                        rows_idx.append(k - start)
                        cols_idx.append(tok_id)
            if rows_idx:
                r_t = torch.tensor(rows_idx, dtype=torch.long, device=device)
                c_t = torch.tensor(cols_idx, dtype=torch.long, device=device)
                selected = logits[r_t, c_t]
                logits[r_t, c_t] = torch.where(
                    selected < 0, selected * penalty, selected / penalty
                )

        pen_eq = logits.argmax(dim=-1) == t_chunk
        pen_correct += int(pen_eq.sum().item())
        if pen_first_mismatch == -1 and not bool(pen_eq.all().item()):
            pen_first_mismatch = start + int((~pen_eq).nonzero(as_tuple=False)[0].item())
        if end == target_len:
            pen_eos_correct = bool(pen_eq[-1].item())
        del logits

    return dict(
        prefix_tokens=len(prefix_ids),
        target_tokens=target_len,
        nll_sum=nll_sum,
        raw_correct_tokens=raw_correct,
        pen_correct_tokens=pen_correct,
        raw_exact_match=int(raw_correct == target_len),
        pen_exact_match=int(pen_correct == target_len),
        raw_eos_correct=int(raw_eos_correct),
        pen_eos_correct=int(pen_eos_correct),
        raw_first_mismatch=raw_first_mismatch,
        pen_first_mismatch=pen_first_mismatch,
    )


def parse_generated_sequence(
    gen_raw: list[int],
    eos_ids: set[int],
    target_ids: list[int],
    expected_eos_id: int,
) -> dict[str, Any]:
    """Trim generated IDs at first stop token and compute token/EOS match metrics."""
    stop_pos: int | None = None
    for idx, tok_id in enumerate(gen_raw):
        if tok_id in eos_ids:
            stop_pos = idx
            break
    if stop_pos is not None:
        gen_no_eos = gen_raw[:stop_pos]
        gen_with_eos = gen_raw[: stop_pos + 1]
        gen_eos_id = gen_raw[stop_pos]
        stop_reason = "eos"
    else:
        gen_no_eos = gen_raw
        gen_with_eos = gen_raw
        gen_eos_id = -1
        stop_reason = "length"

    common = 0
    for a, b in zip(gen_with_eos, target_ids, strict=False):
        if a == b:
            common += 1
        else:
            break

    return dict(
        gen_no_eos=gen_no_eos,
        gen_with_eos=gen_with_eos,
        gen_tokens_with_eos=len(gen_with_eos),
        gen_content_tokens=len(gen_no_eos),
        gen_eos_id=gen_eos_id,
        stop_reason=stop_reason,
        gen_stop_eos=int(stop_reason == "eos"),
        gen_eos_match=int(gen_eos_id == expected_eos_id),
        gen_exact_match=int(gen_with_eos == target_ids),
        common_prefix_tokens=common,
        gen_tokens_sha256=hashlib.sha256(json.dumps(gen_with_eos).encode()).hexdigest(),
    )


def action_qmark_ok(text: str, action: str) -> tuple[int, int]:
    """Return (ends_with_qmark, matches_expected_action)."""
    ends_q = int(text.strip().endswith("?"))
    check(action in {"clarify", "rewrite"}, f"Unknown action: {action}")
    ok = int(ends_q == (1 if action == "clarify" else 0))
    return ends_q, ok


def load_train_normalized_sets() -> dict[str, dict[str, set[str]]]:
    """Load normalized prompt and target sets from original train and remedial v2 train."""
    result: dict[str, dict[str, set[str]]] = {}
    for name, path in [
        ("e02_long_v1_train", SPLIT / "train.jsonl"),
        ("e02_remedial_v2_train", REMEDIAL_TRAIN),
    ]:
        prompts: set[str] = set()
        targets: set[str] = set()
        with path.open("r", encoding="utf8") as f:
            for line in f:
                row = json.loads(line)
                prompts.add(normalized(row["prompt"]))
                targets.add(normalized(row["target"]))
        result[name] = {"prompts": prompts, "targets": targets}
    return result


def load_split_in_ram(
    split: str,
    index: dict[str, dict[str, Any]],
    tok: Any,
    system: str,
    train_sets: dict[str, dict[str, set[str]]],
) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    """Load and rigorously verify a split in RAM without saving any text or cache."""
    check(split in {"validation", "test"}, f"Unexpected split: {split}")
    t0 = time.perf_counter()
    with (SPLIT / f"{split}.jsonl").open("r", encoding="utf8") as f:
        raw_rows = [json.loads(line) for line in f]
    expected_rows = 2 * sum(1 for v in index.values() if v["split"] == split)
    check(len(raw_rows) == expected_rows == EXPECTED_ROWS_PER_SPLIT, f"Row count mismatch {split}")

    records: list[dict[str, Any]] = []
    seen: set[tuple[str, str]] = set()
    overlaps = {
        "e02_long_v1_train_prompt": 0,
        "e02_long_v1_train_target": 0,
        "e02_remedial_v2_train_prompt": 0,
        "e02_remedial_v2_train_target": 0,
        "either_train_prompt": 0,
        "either_train_target": 0,
    }
    max_input = 0
    max_target = 0
    max_total = 0
    total_target_tokens = 0

    for start in range(0, len(raw_rows), 128):
        batch = raw_rows[start : start + 128]
        chats = []
        full_chats = []
        for r in batch:
            gid = r["group_id"]
            lang = r["lang"]
            check(
                r["split"] == split and (gid, lang) not in seen and lang in {"vi", "en"},
                f"Duplicate or invalid split/lang for {gid}",
            )
            assign = index[gid]
            check(
                all(r[k] == v for k, v in assign.items() if k != "block"),
                f"Assignment mismatch for {gid}",
            )
            seen.add((gid, lang))
            check(
                all(
                    isinstance(r[k], str) and r[k].strip() and "<|" not in r[k]
                    for k in ("prompt", "target")
                ),
                f"Blank or special token in {gid}",
            )
            chat = [
                {"role": "system", "content": system},
                {"role": "user", "content": r["prompt"]},
            ]
            chats.append(chat)
            full_chats.append(chat + [{"role": "assistant", "content": r["target"]}])

        left_batch = tok.apply_chat_template(
            chats, tokenize=True, add_generation_prompt=True, truncation=False
        )
        full_batch = tok.apply_chat_template(
            full_chats, tokenize=True, add_generation_prompt=False, truncation=False
        )

        for offset, (x, y, r) in enumerate(zip(left_batch, full_batch, batch, strict=True)):
            row_idx = start + offset
            label = suffix(x, y, tok.eos_token_id)
            check(
                tok.decode(label[:-1], clean_up_tokenization_spaces=False) == r["target"],
                f"Round-trip mismatch at row {row_idx}",
            )
            check(
                not tok.decode(y[len(x) + len(label) :]).strip(),
                f"Unexpected tail after EOS at row {row_idx}",
            )

            norm_p = normalized(r["prompt"])
            norm_t = normalized(r["target"])
            p_orig = norm_p in train_sets["e02_long_v1_train"]["prompts"]
            t_orig = norm_t in train_sets["e02_long_v1_train"]["targets"]
            p_rem = norm_p in train_sets["e02_remedial_v2_train"]["prompts"]
            t_rem = norm_t in train_sets["e02_remedial_v2_train"]["targets"]
            overlaps["e02_long_v1_train_prompt"] += int(p_orig)
            overlaps["e02_long_v1_train_target"] += int(t_orig)
            overlaps["e02_remedial_v2_train_prompt"] += int(p_rem)
            overlaps["e02_remedial_v2_train_target"] += int(t_rem)
            overlaps["either_train_prompt"] += int(p_orig or p_rem)
            overlaps["either_train_target"] += int(t_orig or t_rem)

            p_len = len(x)
            t_len = len(label)
            max_input = max(max_input, p_len)
            max_target = max(max_target, t_len)
            max_total = max(max_total, p_len + t_len)
            total_target_tokens += t_len

            gid = r["group_id"]
            records.append(
                dict(
                    row_idx=row_idx,
                    split=split,
                    group_id=gid,
                    family_id=r["family_id"],
                    block=index[gid]["block"],
                    domain=r["domain"],
                    band=r["band"],
                    action=r["action"],
                    pattern_id=r["pattern_id"],
                    lang=r["lang"],
                    prefix_ids=x,
                    target_ids=label,
                    target_text=r["target"],
                    target_ends_qmark=int(r["target"].strip().endswith("?")),
                    target_text_sha256=hashlib.sha256(r["target"].encode("utf8")).hexdigest(),
                )
            )

    check(len(seen) == expected_rows, f"Incomplete bilingual pairs in {split}")
    stats = dict(
        split=split,
        rows=len(records),
        pairs=len(records) // 2,
        families=len({r["family_id"] for r in records}),
        blocks=len({r["block"] for r in records}),
        max_input_tokens=max_input,
        max_target_tokens=max_target,
        max_total_tokens=max_total,
        total_target_tokens=total_target_tokens,
        overlaps=overlaps,
        load_seconds=round(time.perf_counter() - t0, 3),
    )
    print(
        f"[{split}|load] Verified {stats['rows']} rows ({stats['pairs']} pairs, "
        f"{stats['total_target_tokens']:,} target tok, max={max_input}+{max_target}={max_total}) "
        f"in {stats['load_seconds']:.2f}s | exact prompt overlap "
        f"orig={overlaps['e02_long_v1_train_prompt']}, "
        f"remedial={overlaps['e02_remedial_v2_train_prompt']}",
        flush=True,
    )
    return records, stats


@torch.inference_mode()
def evaluate_teacher_forced(
    model: Any,
    records: list[dict[str, Any]],
    split: str,
    model_name: str,
    max_rows: int = TF_MAX_ROWS,
    token_budget: int = TF_TOKEN_BUDGET,
    head_chunk: int = HEAD_CHUNK,
    penalty: float = PENALTY,
) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    """Run causal parallel teacher-forced evaluation across all rows of a split."""
    device = next(model.parameters()).device
    head = model.get_output_embeddings()
    base_decoder = model.get_base_model().model
    lengths = [len(r["prefix_ids"]) + len(r["target_ids"]) - 1 for r in records]
    batches = list(build_length_batches(lengths, max_rows=max_rows, token_budget=token_budget))
    total_rows = len(records)

    if device.type == "cuda":
        torch.cuda.synchronize()
        torch.cuda.reset_peak_memory_stats()

    results: list[dict[str, Any] | None] = [None] * total_rows
    done_rows = 0
    done_target_tokens = 0
    cum_nll = 0.0
    cum_raw_correct = 0
    cum_pen_em = 0
    t_start = time.perf_counter()
    last_print = t_start

    for batch_idx, idxs in enumerate(batches, 1):
        seqs = [
            torch.tensor(
                records[i]["prefix_ids"] + records[i]["target_ids"][:-1],
                dtype=torch.long,
                device=device,
            )
            for i in idxs
        ]
        inputs = pad_sequence(seqs, batch_first=True, padding_value=0)
        states = base_decoder(
            input_ids=inputs,
            use_cache=False,
            return_dict=True,
        ).last_hidden_state

        for pos_in_batch, rec_idx in enumerate(idxs):
            rec = records[rec_idx]
            p_len = len(rec["prefix_ids"])
            t_len = len(rec["target_ids"])
            hidden = states[pos_in_batch, p_len - 1 : p_len + t_len - 1]
            metrics = score_sample_hidden(
                head=head,
                hidden=hidden,
                prefix_ids=rec["prefix_ids"],
                target_ids=rec["target_ids"],
                penalty=penalty,
                chunk=head_chunk,
            )
            row_out = dict(
                row_idx=rec["row_idx"],
                split=split,
                model=model_name,
                group_id=rec["group_id"],
                family_id=rec["family_id"],
                block=rec["block"],
                domain=rec["domain"],
                band=rec["band"],
                action=rec["action"],
                pattern_id=rec["pattern_id"],
                lang=rec["lang"],
                target_ends_qmark=rec["target_ends_qmark"],
                target_text_sha256=rec["target_text_sha256"],
                **metrics,
            )
            results[rec_idx] = row_out
            done_rows += 1
            done_target_tokens += metrics["target_tokens"]
            cum_nll += metrics["nll_sum"]
            cum_raw_correct += metrics["raw_correct_tokens"]
            cum_pen_em += metrics["pen_exact_match"]

        del inputs, states, seqs

        now_t = time.perf_counter()
        if now_t - last_print >= 3.0 or batch_idx == len(batches):
            elapsed = now_t - t_start
            rate = done_rows / elapsed if elapsed > 0 else 0.0
            eta = (total_rows - done_rows) / rate if rate > 0 else 0.0
            loss_cur = cum_nll / done_target_tokens
            tok_acc = 100.0 * cum_raw_correct / done_target_tokens
            em_pct = 100.0 * cum_pen_em / done_rows
            vram_mib = (
                torch.cuda.max_memory_allocated() / (1024**2) if device.type == "cuda" else 0.0
            )
            print(
                f"[{split}|{model_name}|tf] {progress_bar(done_rows, total_rows)} "
                f"{done_rows:4d}/{total_rows} ({100*done_rows/total_rows:5.1f}%) | "
                f"EM={em_pct:5.2f}% Loss={loss_cur:.4f} TokAcc={tok_acc:5.2f}% | "
                f"{rate:5.1f} r/s | VRAM={vram_mib:6.1f} MiB | "
                f"Elap={fmt_duration(elapsed)} ETA={fmt_duration(eta)}",
                flush=True,
            )
            last_print = now_t

    if device.type == "cuda":
        torch.cuda.synchronize()
    total_sec = time.perf_counter() - t_start
    final_rows = [r for r in results if r is not None]
    check(len(final_rows) == total_rows, "Missing teacher-forced rows")
    peak_mib = torch.cuda.max_memory_allocated() / (1024**2) if device.type == "cuda" else 0.0
    summary = dict(
        rows=total_rows,
        target_tokens=done_target_tokens,
        pen_exact_matches=cum_pen_em,
        pen_exact_match_pct=round(100.0 * cum_pen_em / total_rows, 4),
        loss=cum_nll / done_target_tokens,
        perplexity=math.exp(cum_nll / done_target_tokens),
        raw_token_accuracy_pct=round(100.0 * cum_raw_correct / done_target_tokens, 4),
        seconds=round(total_sec, 3),
        rows_per_sec=round(total_rows / total_sec, 3),
        peak_allocated_mib=round(peak_mib, 2),
        batches=len(batches),
        max_rows=max_rows,
        token_budget=token_budget,
    )
    return final_rows, summary


@torch.inference_mode()
def evaluate_generation(
    model: Any,
    tok: Any,
    records: list[dict[str, Any]],
    tf_rows: list[dict[str, Any]],
    selected_groups: list[dict[str, Any]],
    split: str,
    model_name: str,
    batch_size: int = GEN_BATCH_SIZE,
    penalty: float = PENALTY,
) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    """Run independent batched Transformers greedy generation on the 64 balanced samples."""
    from transformers import GenerationConfig

    sel_map = {item["group_id"]: item["selection_sha256"] for item in selected_groups}
    tf_by_idx = {int(r["row_idx"]): int(r["pen_exact_match"]) for r in tf_rows}
    subset = [r for r in records if r["group_id"] in sel_map]
    check(len(subset) == EXPECTED_GEN_ROWS_PER_SPLIT, f"Expected 64 gen rows, got {len(subset)}")

    # Sort descending by prompt length for minimal left-padding waste.
    ordered = sorted(subset, key=lambda r: (len(r["prefix_ids"]), r["row_idx"]), reverse=True)
    device = next(model.parameters()).device
    eos_ids = model.generation_config.eos_token_id
    eos_list = list(eos_ids) if isinstance(eos_ids, list) else [int(eos_ids)]
    eos_set = set(eos_list)
    check(tok.eos_token_id in eos_set, "Tokenizer EOS not in generation stop IDs")

    opts = GenerationConfig(
        do_sample=False,
        num_beams=1,
        use_cache=True,
        pad_token_id=tok.pad_token_id,
        eos_token_id=eos_list,
        max_new_tokens=MAX_NEW_TOKENS,
        repetition_penalty=penalty,
    )

    if device.type == "cuda":
        torch.cuda.synchronize()
        torch.cuda.reset_peak_memory_stats()

    out_rows: list[dict[str, Any]] = []
    done = 0
    cum_em = 0
    cum_qmark_ok = 0
    cum_agree = 0
    t_start = time.perf_counter()

    orig_padding_side = tok.padding_side
    tok.padding_side = "left"
    try:
        for start in range(0, len(ordered), batch_size):
            batch = ordered[start : start + batch_size]
            max_len = max(len(r["prefix_ids"]) for r in batch)
            pad_id = tok.pad_token_id
            input_ids = torch.full((len(batch), max_len), pad_id, dtype=torch.long, device=device)
            attn_mask = torch.zeros((len(batch), max_len), dtype=torch.long, device=device)
            for j, rec in enumerate(batch):
                p_len = len(rec["prefix_ids"])
                input_ids[j, max_len - p_len :] = torch.tensor(
                    rec["prefix_ids"], dtype=torch.long, device=device
                )
                attn_mask[j, max_len - p_len :] = 1

            generated = model.generate(
                input_ids=input_ids,
                attention_mask=attn_mask,
                generation_config=opts,
            )

            for j, rec in enumerate(batch):
                gen_raw = generated[j, max_len:].tolist()
                parsed = parse_generated_sequence(
                    gen_raw=gen_raw,
                    eos_ids=eos_set,
                    target_ids=rec["target_ids"],
                    expected_eos_id=tok.eos_token_id,
                )
                gen_text = tok.decode(
                    parsed["gen_no_eos"],
                    skip_special_tokens=True,
                    clean_up_tokenization_spaces=False,
                )
                ends_q, q_ok = action_qmark_ok(gen_text, rec["action"])
                lang_ok = int(bool(VIETNAMESE_RE.search(gen_text)) == (rec["lang"] == "vi"))
                tf_em = tf_by_idx[rec["row_idx"]]
                agree = int(parsed["gen_exact_match"] == tf_em)

                row_out = dict(
                    row_idx=rec["row_idx"],
                    split=split,
                    model=model_name,
                    group_id=rec["group_id"],
                    family_id=rec["family_id"],
                    block=rec["block"],
                    domain=rec["domain"],
                    band=rec["band"],
                    action=rec["action"],
                    pattern_id=rec["pattern_id"],
                    lang=rec["lang"],
                    selection_sha256=sel_map[rec["group_id"]],
                    prefix_tokens=len(rec["prefix_ids"]),
                    target_tokens=len(rec["target_ids"]),
                    gen_tokens_with_eos=parsed["gen_tokens_with_eos"],
                    gen_content_tokens=parsed["gen_content_tokens"],
                    gen_eos_id=parsed["gen_eos_id"],
                    stop_reason=parsed["stop_reason"],
                    gen_stop_eos=parsed["gen_stop_eos"],
                    gen_eos_match=parsed["gen_eos_match"],
                    gen_exact_match=parsed["gen_exact_match"],
                    gen_text_exact_match=int(gen_text == rec["target_text"]),
                    gen_norm_exact_match=int(
                        normalized(gen_text) == normalized(rec["target_text"])
                    ),
                    common_prefix_tokens=parsed["common_prefix_tokens"],
                    gen_non_empty=int(bool(gen_text.strip())),
                    gen_ends_qmark=ends_q,
                    target_ends_qmark=rec["target_ends_qmark"],
                    gen_action_qmark_ok=q_ok,
                    gen_lang_script_ok=lang_ok,
                    tf_pen_exact_match=tf_em,
                    tf_gen_agree=agree,
                    gen_tokens_sha256=parsed["gen_tokens_sha256"],
                )
                out_rows.append(row_out)
                done += 1
                cum_em += parsed["gen_exact_match"]
                cum_qmark_ok += q_ok
                cum_agree += agree

            del input_ids, attn_mask, generated
            elapsed = time.perf_counter() - t_start
            rate = done / elapsed if elapsed > 0 else 0.0
            eta = (len(ordered) - done) / rate if rate > 0 else 0.0
            vram_mib = (
                torch.cuda.max_memory_allocated() / (1024**2) if device.type == "cuda" else 0.0
            )
            print(
                f"[{split}|{model_name}|gen] {progress_bar(done, len(ordered))} "
                f"{done:2d}/{len(ordered)} ({100*done/len(ordered):5.1f}%) | "
                f"EM={cum_em}/{done} ({100*cum_em/done:5.1f}%) "
                f"QMarkOK={cum_qmark_ok}/{done} AgreeTF={cum_agree}/{done} | "
                f"VRAM={vram_mib:6.1f} MiB | Elap={fmt_duration(elapsed)} ETA={fmt_duration(eta)}",
                flush=True,
            )
    finally:
        tok.padding_side = orig_padding_side

    if device.type == "cuda":
        torch.cuda.synchronize()
    out_rows.sort(key=lambda r: int(r["row_idx"]))
    total_sec = time.perf_counter() - t_start
    peak_mib = torch.cuda.max_memory_allocated() / (1024**2) if device.type == "cuda" else 0.0
    summary = dict(
        rows=len(out_rows),
        gen_exact_matches=cum_em,
        gen_exact_match_pct=round(100.0 * cum_em / len(out_rows), 4),
        gen_stop_eos=sum(int(r["gen_stop_eos"]) for r in out_rows),
        gen_eos_match=sum(int(r["gen_eos_match"]) for r in out_rows),
        gen_action_qmark_ok=cum_qmark_ok,
        gen_lang_script_ok=sum(int(r["gen_lang_script_ok"]) for r in out_rows),
        tf_gen_agree=cum_agree,
        seconds=round(total_sec, 3),
        peak_allocated_mib=round(peak_mib, 2),
        batch_size=batch_size,
    )
    return out_rows, summary


def stage_is_done(status: dict[str, Any], stage_key: str, expected_rows: int) -> bool:
    info = status.get("stages", {}).get(stage_key)
    if not info or info.get("status") != "completed":
        return False
    path = RUN_DIR / info["file"]
    if not path.exists():
        return False
    return sha(path) == info["sha256"] and info.get("rows") == expected_rows


def load_status() -> dict[str, Any]:
    path = RUN_DIR / "status.json"
    if path.exists():
        return json.loads(path.read_bytes())
    return dict(
        run_id=RUN_DIR.name,
        created_at=now(),
        test_opened=False,
        test_opened_at=None,
        stages={},
        errors=[],
    )


def save_status(status: dict[str, Any]) -> None:
    status["updated_at"] = now()
    write_json_atomic(RUN_DIR / "status.json", status)


def unload_model(model: Any) -> None:
    del model
    gc.collect()
    if torch.cuda.is_available():
        torch.cuda.empty_cache()
        torch.cuda.synchronize()


def gather_hardware_info() -> dict[str, Any]:
    gpu_csv = subprocess.check_output(
        [
            "nvidia-smi",
            "--query-gpu=name,driver_version,memory.total,temperature.gpu,power.limit",
            "--format=csv,noheader",
        ],
        text=True,
    ).strip()
    return dict(
        os=platform.platform(),
        python=platform.python_version(),
        device=torch.cuda.get_device_name(0),
        cuda=torch.version.cuda,
        gpu_query=gpu_csv,
        packages={k: version(k) for k in ("torch", "transformers", "peft", "accelerate", "numpy")},
    )


def run_splits(splits: Iterable[str]) -> None:
    from transformers import AutoTokenizer

    from domainprompt.inference.e02_runtime import load

    check(torch.cuda.is_available() and torch.cuda.is_bf16_supported(), "CUDA BF16 required")
    torch.manual_seed(SEED)
    torch.cuda.manual_seed_all(SEED)

    manifest, index, meta = verify_environment_and_inputs()
    status = load_status()

    # Pre-select the 32 balanced pairs per split from assignment.jsonl BEFORE opening test.jsonl.
    selected_by_split = {
        "validation": select_generation_groups(index, "validation", SEED),
        "test": select_generation_groups(index, "test", SEED),
    }

    tok = AutoTokenizer.from_pretrained(BASE, local_files_only=True, trust_remote_code=False)
    template_sha = hashlib.sha256(tok.chat_template.encode()).hexdigest()
    check(
        template_sha == meta["base_log"]["chat"]["template_sha256"] and tok.eos_token_id == 151645,
        "Tokenizer chat template or EOS mismatch",
    )

    plan_path = RUN_DIR / "plan.json"
    plan = json.loads(plan_path.read_bytes()) if plan_path.exists() else {}
    plan.update(
        run_id=RUN_DIR.name,
        updated_at=now(),
        seed=SEED,
        precision="bfloat16 base + fp32 lora (unmerged)",
        attention="sdpa",
        repetition_penalty=PENALTY,
        max_input_tokens=MAX_INPUT_TOKENS,
        max_new_tokens=MAX_NEW_TOKENS,
        max_total_tokens=MAX_TOTAL_TOKENS,
        head_chunk=HEAD_CHUNK,
        tf_max_rows=TF_MAX_ROWS,
        tf_token_budget=TF_TOKEN_BUDGET,
        gen_batch_size=GEN_BATCH_SIZE,
        model_revision=REV,
        tokenizer_revision=REV,
        chat_template_sha256=template_sha,
        split_revision=manifest["revision"],
        split_manifest_sha256=PIN,
        split_file_sha256=manifest["files"],
        adapters=meta["adapters"],
        hardware=gather_hardware_info(),
        code_and_config_sha256={
            p.relative_to(ROOT).as_posix(): sha(p)
            for p in (
                Path(__file__).resolve(),
                ROOT / "src/domainprompt/training/inputs.py",
                ROOT / "src/domainprompt/inference/e02_runtime.py",
                SYSTEM,
                BASELINE_CFG,
                LOCK_FILE,
                RUN_DIR / "RUN.md",
                REMEDIAL_TRAIN,
            )
        },
        selected_generation_groups=selected_by_split,
    )
    if "created_at" not in plan:
        plan["created_at"] = now()
    if "split_stats" not in plan:
        plan["split_stats"] = {}
    write_json_atomic(plan_path, plan)

    train_sets = load_train_normalized_sets()

    for split in splits:
        needed_stages = [
            (f"tf_{split}_v1", EXPECTED_ROWS_PER_SPLIT),
            (f"gen_{split}_v1", EXPECTED_GEN_ROWS_PER_SPLIT),
            (f"tf_{split}_v2", EXPECTED_ROWS_PER_SPLIT),
            (f"gen_{split}_v2", EXPECTED_GEN_ROWS_PER_SPLIT),
        ]
        if (
            all(stage_is_done(status, key, n) for key, n in needed_stages)
            and split in plan["split_stats"]
        ):
            print(f"[{split}] All stages already completed and verified; skipping.", flush=True)
            continue

        if split == "test" and not status.get("test_opened"):
            status["test_opened"] = True
            status["test_opened_at"] = now()
            status["test_sha256"] = manifest["files"]["test.jsonl"]
            status["test_open_basis"] = "project_owner_explicit_internal_e02_holdout_20261222"
            save_status(status)
            print(
                f"[test] Recorded first-open timestamp in status.json: {status['test_opened_at']}",
                flush=True,
            )

        records, split_stats = load_split_in_ram(
            split=split,
            index=index,
            tok=tok,
            system=meta["pilot"]["system_prompt"],
            train_sets=train_sets,
        )
        plan["split_stats"][split] = split_stats
        write_json_atomic(plan_path, plan)

        for model_name in ("v1", "v2"):
            tf_key = f"tf_{split}_{model_name}"
            gen_key = f"gen_{split}_{model_name}"
            tf_done = stage_is_done(status, tf_key, EXPECTED_ROWS_PER_SPLIT)
            gen_done = stage_is_done(status, gen_key, EXPECTED_GEN_ROWS_PER_SPLIT)
            if tf_done and gen_done:
                print(f"[{split}|{model_name}] TF and GEN already verified; skipping.", flush=True)
                continue

            print(
                f"[{split}|{model_name}] Loading BF16 base + LoRA adapter "
                f"{ADAPTERS[model_name].name}...",
                flush=True,
            )
            t_load = time.perf_counter()
            torch.manual_seed(SEED)
            torch.cuda.manual_seed_all(SEED)
            _, model = load(ADAPTERS[model_name])
            print(
                f"[{split}|{model_name}] Loaded in {time.perf_counter() - t_load:.2f}s.",
                flush=True,
            )

            try:
                tf_path = RUN_DIR / f"{tf_key}.csv"
                if not tf_done:
                    tf_rows, tf_summary = evaluate_teacher_forced(
                        model=model,
                        records=records,
                        split=split,
                        model_name=model_name,
                    )
                    write_csv_atomic(tf_path, TF_FIELDS, tf_rows)
                    status["stages"][tf_key] = dict(
                        status="completed",
                        completed_at=now(),
                        file=tf_path.name,
                        rows=len(tf_rows),
                        sha256=sha(tf_path),
                        summary=tf_summary,
                    )
                    save_status(status)
                else:
                    tf_rows = read_csv_rows(tf_path)

                gen_path = RUN_DIR / f"{gen_key}.csv"
                if not gen_done:
                    gen_rows, gen_summary = evaluate_generation(
                        model=model,
                        tok=tok,
                        records=records,
                        tf_rows=tf_rows,
                        selected_groups=selected_by_split[split],
                        split=split,
                        model_name=model_name,
                    )
                    write_csv_atomic(gen_path, GEN_FIELDS, gen_rows)
                    status["stages"][gen_key] = dict(
                        status="completed",
                        completed_at=now(),
                        file=gen_path.name,
                        rows=len(gen_rows),
                        sha256=sha(gen_path),
                        summary=gen_summary,
                    )
                    save_status(status)
            except Exception as exc:
                status["errors"].append(
                    dict(
                        at=now(),
                        split=split,
                        model=model_name,
                        error=f"{type(exc).__name__}: {exc}",
                    )
                )
                save_status(status)
                raise
            finally:
                unload_model(model)

        # Explicitly clear split texts from RAM before moving to next split.
        del records
        gc.collect()

    print("[done] Requested evaluation stages finished cleanly.", flush=True)


def main() -> None:
    os.environ.update(
        HF_HUB_OFFLINE="1",
        TRANSFORMERS_OFFLINE="1",
        HF_HUB_DISABLE_TELEMETRY="1",
        OMP_NUM_THREADS="1",
    )
    parser = argparse.ArgumentParser(description="E02 holdout internal evaluation runner")
    parser.add_argument(
        "--splits",
        nargs="+",
        choices=["validation", "test"],
        default=["validation", "test"],
        help="Splits to evaluate in order (default: validation test)",
    )
    args = parser.parse_args()
    # Enforce validation before test whenever both are requested.
    ordered_splits = [s for s in ("validation", "test") if s in args.splits]
    run_splits(ordered_splits)


if __name__ == "__main__":
    main()
