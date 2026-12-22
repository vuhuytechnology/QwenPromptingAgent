"""Aggregate E02 holdout evaluation results, run stratified block bootstrap,
export CSV/JSON summaries, generate SVG charts, and build Excel comparison workbook.

Designed to run in .venv-phase02 (numpy + openpyxl, zero extra dependencies).
Strictly outputs only IDs and aggregate/per-row numeric statistics (no raw text).
"""

from __future__ import annotations

import csv
import hashlib
import json
import math
from collections import defaultdict
from datetime import datetime
from pathlib import Path
from typing import Any
from xml.sax.saxutils import escape

import numpy as np
from openpyxl import Workbook
from openpyxl.chart import BarChart, Reference, Series
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter

ROOT = Path(__file__).resolve().parents[2]
RUN_DIR = ROOT / "experiments/E02_sft_qlora/E02_holdout_20261222T125610+0700"
SPLIT_MANIFEST = ROOT / "data/splits/e02-long-v1/manifest.json"
FIG_DIR = ROOT / "reports/figures/e02_holdout"
EXCEL_PATH = ROOT / "reports/E02_holdout_comparison.xlsx"

BOOTSTRAP_DRAWS = 10_000
BOOTSTRAP_SEED = 42

DOMAINS = ("cybersecurity", "general", "machine_learning", "software_engineering")
DOMAIN_LABELS = {
    "cybersecurity": "Cybersecurity",
    "general": "General",
    "machine_learning": "Machine Learning",
    "software_engineering": "Software Eng.",
}
LANGS = ("vi", "en")
LANG_LABELS = {"vi": "Tiếng Việt (vi)", "en": "English (en)"}
BANDS = ("short", "medium", "long", "extended")
BAND_LABELS = {
    "short": "Short",
    "medium": "Medium",
    "long": "Long",
    "extended": "Extended",
}
ACTIONS = ("rewrite", "clarify")
ACTION_LABELS = {"rewrite": "Rewrite", "clarify": "Clarify"}
SPLITS = ("validation", "test")
MODELS = ("v1", "v2")

FORBIDDEN_COLS = {"prompt", "target", "output", "response", "text", "answer"}


def now() -> str:
    return datetime.now().astimezone().isoformat(timespec="seconds")


def sha(path: Path) -> str:
    with path.open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def check(ok: bool, msg: str) -> None:
    if not ok:
        raise ValueError(msg)


def read_tf_csv(path: Path) -> list[dict[str, Any]]:
    with path.open("r", encoding="utf8", newline="") as f:
        reader = csv.DictReader(f)
        check(reader.fieldnames is not None, f"Empty CSV: {path}")
        check(not (FORBIDDEN_COLS & set(reader.fieldnames or [])), f"Text column leak: {path}")
        rows = []
        for r in reader:
            rows.append(
                dict(
                    row_idx=int(r["row_idx"]),
                    split=r["split"],
                    model=r["model"],
                    group_id=r["group_id"],
                    family_id=r["family_id"],
                    block=r["block"],
                    domain=r["domain"],
                    band=r["band"],
                    action=r["action"],
                    pattern_id=r["pattern_id"],
                    lang=r["lang"],
                    prefix_tokens=int(r["prefix_tokens"]),
                    target_tokens=int(r["target_tokens"]),
                    nll_sum=float(r["nll_sum"]),
                    raw_correct_tokens=int(r["raw_correct_tokens"]),
                    pen_correct_tokens=int(r["pen_correct_tokens"]),
                    raw_exact_match=int(r["raw_exact_match"]),
                    pen_exact_match=int(r["pen_exact_match"]),
                    raw_eos_correct=int(r["raw_eos_correct"]),
                    pen_eos_correct=int(r["pen_eos_correct"]),
                    raw_first_mismatch=int(r["raw_first_mismatch"]),
                    pen_first_mismatch=int(r["pen_first_mismatch"]),
                    target_ends_qmark=int(r["target_ends_qmark"]),
                    target_text_sha256=r["target_text_sha256"],
                )
            )
    rows.sort(key=lambda x: x["row_idx"])
    return rows


def read_gen_csv(path: Path) -> list[dict[str, Any]]:
    with path.open("r", encoding="utf8", newline="") as f:
        reader = csv.DictReader(f)
        check(reader.fieldnames is not None, f"Empty CSV: {path}")
        check(not (FORBIDDEN_COLS & set(reader.fieldnames or [])), f"Text column leak: {path}")
        rows = []
        for r in reader:
            rows.append(
                dict(
                    row_idx=int(r["row_idx"]),
                    split=r["split"],
                    model=r["model"],
                    group_id=r["group_id"],
                    family_id=r["family_id"],
                    block=r["block"],
                    domain=r["domain"],
                    band=r["band"],
                    action=r["action"],
                    pattern_id=r["pattern_id"],
                    lang=r["lang"],
                    selection_sha256=r["selection_sha256"],
                    prefix_tokens=int(r["prefix_tokens"]),
                    target_tokens=int(r["target_tokens"]),
                    gen_tokens_with_eos=int(r["gen_tokens_with_eos"]),
                    gen_content_tokens=int(r["gen_content_tokens"]),
                    gen_eos_id=int(r["gen_eos_id"]),
                    stop_reason=r["stop_reason"],
                    gen_stop_eos=int(r["gen_stop_eos"]),
                    gen_eos_match=int(r["gen_eos_match"]),
                    gen_exact_match=int(r["gen_exact_match"]),
                    gen_text_exact_match=int(r["gen_text_exact_match"]),
                    gen_norm_exact_match=int(r["gen_norm_exact_match"]),
                    common_prefix_tokens=int(r["common_prefix_tokens"]),
                    gen_non_empty=int(r["gen_non_empty"]),
                    gen_ends_qmark=int(r["gen_ends_qmark"]),
                    target_ends_qmark=int(r["target_ends_qmark"]),
                    gen_action_qmark_ok=int(r["gen_action_qmark_ok"]),
                    gen_lang_script_ok=int(r["gen_lang_script_ok"]),
                    tf_pen_exact_match=int(r["tf_pen_exact_match"]),
                    tf_gen_agree=int(r["tf_gen_agree"]),
                    gen_tokens_sha256=r["gen_tokens_sha256"],
                )
            )
    rows.sort(key=lambda x: x["row_idx"])
    return rows


def pair_tf_rows(
    v1_rows: list[dict[str, Any]],
    v2_rows: list[dict[str, Any]],
    split: str,
) -> list[dict[str, Any]]:
    check(len(v1_rows) == len(v2_rows) == 2968, f"Expected 2968 rows in {split}")
    paired = []
    meta_keys = (
        "row_idx",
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
        "target_ends_qmark",
        "target_text_sha256",
    )
    for r1, r2 in zip(v1_rows, v2_rows, strict=True):
        for k in meta_keys:
            check(r1[k] == r2[k], f"Pairing mismatch on {k} at row {r1['row_idx']}")
        paired.append(
            dict(
                row_idx=r1["row_idx"],
                split=split,
                group_id=r1["group_id"],
                family_id=r1["family_id"],
                block=r1["block"],
                domain=r1["domain"],
                band=r1["band"],
                action=r1["action"],
                pattern_id=r1["pattern_id"],
                lang=r1["lang"],
                prefix_tokens=r1["prefix_tokens"],
                target_tokens=r1["target_tokens"],
                target_ends_qmark=r1["target_ends_qmark"],
                v1_nll=r1["nll_sum"],
                v2_nll=r2["nll_sum"],
                v1_raw_tok=r1["raw_correct_tokens"],
                v2_raw_tok=r2["raw_correct_tokens"],
                v1_pen_tok=r1["pen_correct_tokens"],
                v2_pen_tok=r2["pen_correct_tokens"],
                v1_raw_em=r1["raw_exact_match"],
                v2_raw_em=r2["raw_exact_match"],
                v1_pen_em=r1["pen_exact_match"],
                v2_pen_em=r2["pen_exact_match"],
                v1_raw_eos=r1["raw_eos_correct"],
                v2_raw_eos=r2["raw_eos_correct"],
                v1_pen_eos=r1["pen_eos_correct"],
                v2_pen_eos=r2["pen_eos_correct"],
                v1_pen_mismatch=r1["pen_first_mismatch"],
                v2_pen_mismatch=r2["pen_first_mismatch"],
                v1_raw_mismatch=r1["raw_first_mismatch"],
                v2_raw_mismatch=r2["raw_first_mismatch"],
            )
        )
    return paired


def _point_stats_from_sums(s: np.ndarray) -> dict[str, float]:
    # s layout:
    # 0: n_rows, 1: target_tokens,
    # 2: v1_nll, 3: v2_nll,
    # 4: v1_raw_tok, 5: v2_raw_tok,
    # 6: v1_pen_tok, 7: v2_pen_tok,
    # 8: v1_raw_em, 9: v2_raw_em,
    # 10: v1_pen_em, 11: v2_pen_em,
    # 12: v1_raw_eos, 13: v2_raw_eos,
    # 14: v1_pen_eos, 15: v2_pen_eos
    n_rows = float(s[0])
    tok = float(s[1])
    v1_loss = float(s[2] / tok)
    v2_loss = float(s[3] / tok)
    v1_ppl = math.exp(v1_loss)
    v2_ppl = math.exp(v2_loss)
    v1_raw_tok_pct = 100.0 * float(s[4] / tok)
    v2_raw_tok_pct = 100.0 * float(s[5] / tok)
    v1_pen_tok_pct = 100.0 * float(s[6] / tok)
    v2_pen_tok_pct = 100.0 * float(s[7] / tok)
    v1_raw_em_pct = 100.0 * float(s[8] / n_rows)
    v2_raw_em_pct = 100.0 * float(s[9] / n_rows)
    v1_pen_em_pct = 100.0 * float(s[10] / n_rows)
    v2_pen_em_pct = 100.0 * float(s[11] / n_rows)
    v1_raw_eos_pct = 100.0 * float(s[12] / n_rows)
    v2_raw_eos_pct = 100.0 * float(s[13] / n_rows)
    v1_pen_eos_pct = 100.0 * float(s[14] / n_rows)
    v2_pen_eos_pct = 100.0 * float(s[15] / n_rows)
    return dict(
        v1_pen_em_pct=v1_pen_em_pct,
        v2_pen_em_pct=v2_pen_em_pct,
        delta_pen_em_pp=v2_pen_em_pct - v1_pen_em_pct,
        v1_raw_em_pct=v1_raw_em_pct,
        v2_raw_em_pct=v2_raw_em_pct,
        delta_raw_em_pp=v2_raw_em_pct - v1_raw_em_pct,
        v1_loss=v1_loss,
        v2_loss=v2_loss,
        delta_loss=v2_loss - v1_loss,
        v1_ppl=v1_ppl,
        v2_ppl=v2_ppl,
        delta_ppl=v2_ppl - v1_ppl,
        v1_raw_tok_acc_pct=v1_raw_tok_pct,
        v2_raw_tok_acc_pct=v2_raw_tok_pct,
        delta_raw_tok_acc_pp=v2_raw_tok_pct - v1_raw_tok_pct,
        v1_pen_tok_acc_pct=v1_pen_tok_pct,
        v2_pen_tok_acc_pct=v2_pen_tok_pct,
        delta_pen_tok_acc_pp=v2_pen_tok_pct - v1_pen_tok_pct,
        v1_raw_eos_pct=v1_raw_eos_pct,
        v2_raw_eos_pct=v2_raw_eos_pct,
        v1_pen_eos_pct=v1_pen_eos_pct,
        v2_pen_eos_pct=v2_pen_eos_pct,
    )


def _row_vector(r: dict[str, Any]) -> np.ndarray:
    return np.array(
        [
            1.0,
            float(r["target_tokens"]),
            float(r["v1_nll"]),
            float(r["v2_nll"]),
            float(r["v1_raw_tok"]),
            float(r["v2_raw_tok"]),
            float(r["v1_pen_tok"]),
            float(r["v2_pen_tok"]),
            float(r["v1_raw_em"]),
            float(r["v2_raw_em"]),
            float(r["v1_pen_em"]),
            float(r["v2_pen_em"]),
            float(r["v1_raw_eos"]),
            float(r["v2_raw_eos"]),
            float(r["v1_pen_eos"]),
            float(r["v2_pen_eos"]),
        ],
        dtype=np.float64,
    )


def summarize_slice(
    rows: list[dict[str, Any]],
    group_type: str,
    group_value: str,
    draws: int = BOOTSTRAP_DRAWS,
    seed: int = BOOTSTRAP_SEED,
    stratify_by_domain: bool = True,
) -> dict[str, Any]:
    """Compute micro metrics and domain-stratified block bootstrap 95% CIs for a slice."""
    check(len(rows) > 0, f"Empty slice: {group_type}={group_value}")
    block_sums: dict[str, np.ndarray] = {}
    block_domains: dict[str, set[str]] = defaultdict(set)
    for r in rows:
        b = r["block"]
        block_domains[b].add(r["domain"])
        vec = _row_vector(r)
        if b in block_sums:
            block_sums[b] += vec
        else:
            block_sums[b] = vec

    check(
        all(len(ds) == 1 for ds in block_domains.values()),
        "Expected single-domain blocks for stratified bootstrap",
    )

    total_vec = np.sum(list(block_sums.values()), axis=0)
    point = _point_stats_from_sums(total_vec)

    both_pass = sum(1 for r in rows if r["v1_pen_em"] == 1 and r["v2_pen_em"] == 1)
    both_fail = sum(1 for r in rows if r["v1_pen_em"] == 0 and r["v2_pen_em"] == 0)
    gain = sum(1 for r in rows if r["v1_pen_em"] == 0 and r["v2_pen_em"] == 1)
    loss_flip = sum(1 for r in rows if r["v1_pen_em"] == 1 and r["v2_pen_em"] == 0)

    # Stratified resampling of blocks by domain (or single stratum if slice is 1 domain)
    strata: dict[str, list[np.ndarray]] = defaultdict(list)
    for b in sorted(block_sums):
        dom = next(iter(block_domains[b])) if stratify_by_domain else "_all"
        strata[dom].append(block_sums[b])

    rng = np.random.default_rng(seed)
    boot_totals = np.zeros((draws, 16), dtype=np.float64)
    for dom in sorted(strata):
        mat = np.stack(strata[dom], axis=0)  # (B_d, 16)
        b_cnt = mat.shape[0]
        idx = rng.integers(0, b_cnt, size=(draws, b_cnt))
        # Count occurrences per draw efficiently via bincount / eye indexing or direct sum
        # Using mat[idx].sum(axis=1) can use more memory if B_d is large; chunk draws!
        for start in range(0, draws, 2000):
            end = min(start + 2000, draws)
            boot_totals[start:end] += mat[idx[start:end]].sum(axis=1)

    n_b = boot_totals[:, 0]
    tok_b = boot_totals[:, 1]
    d_pen_em = 100.0 * (boot_totals[:, 11] - boot_totals[:, 10]) / n_b
    d_raw_em = 100.0 * (boot_totals[:, 9] - boot_totals[:, 8]) / n_b
    v1_loss_b = boot_totals[:, 2] / tok_b
    v2_loss_b = boot_totals[:, 3] / tok_b
    d_loss = v2_loss_b - v1_loss_b
    d_ppl = np.exp(v2_loss_b) - np.exp(v1_loss_b)
    d_raw_tok = 100.0 * (boot_totals[:, 5] - boot_totals[:, 4]) / tok_b
    d_pen_tok = 100.0 * (boot_totals[:, 7] - boot_totals[:, 6]) / tok_b

    def ci95(arr: np.ndarray) -> list[float]:
        lo, hi = np.quantile(arr, [0.025, 0.975])
        return [float(lo), float(hi)]

    return dict(
        group_type=group_type,
        group_value=group_value,
        n_rows=len(rows),
        n_pairs=len({r["group_id"] for r in rows}),
        n_blocks=len(block_sums),
        target_tokens=int(total_vec[1]),
        v1_pen_em_count=int(total_vec[10]),
        v2_pen_em_count=int(total_vec[11]),
        v1_raw_em_count=int(total_vec[8]),
        v2_raw_em_count=int(total_vec[9]),
        both_pass=both_pass,
        both_fail=both_fail,
        gain_v1_to_v2=gain,
        loss_v1_to_v2=loss_flip,
        net_gain=gain - loss_flip,
        **point,
        ci95_delta_pen_em_pp=ci95(d_pen_em),
        ci95_delta_raw_em_pp=ci95(d_raw_em),
        ci95_delta_loss=ci95(d_loss),
        ci95_delta_ppl=ci95(d_ppl),
        ci95_delta_raw_tok_acc_pp=ci95(d_raw_tok),
        ci95_delta_pen_tok_acc_pp=ci95(d_pen_tok),
    )


def summarize_macro_domain_lang(
    rows: list[dict[str, Any]],
    draws: int = BOOTSTRAP_DRAWS,
    seed: int = BOOTSTRAP_SEED,
) -> dict[str, Any]:
    """Compute macro average across the 8 (domain, lang) cells with block bootstrap CIs."""
    # For each domain and each block inside it, store separate sums for vi and en!
    dom_blocks: dict[str, dict[str, dict[str, np.ndarray]]] = defaultdict(
        lambda: defaultdict(dict)
    )
    for r in rows:
        d = r["domain"]
        b = r["block"]
        lg = r["lang"]
        vec = _row_vector(r)
        if lg in dom_blocks[d][b]:
            dom_blocks[d][b][lg] += vec
        else:
            dom_blocks[d][b][lg] = vec

    # Point macro across 8 cells
    cell_points = []
    for d in DOMAINS:
        for lg in LANGS:
            cell_sum = sum(
                (dom_blocks[d][b][lg] for b in dom_blocks[d] if lg in dom_blocks[d][b]),
                np.zeros(16, dtype=np.float64),
            )
            cell_points.append(_point_stats_from_sums(cell_sum))

    keys = list(cell_points[0].keys())
    point = {k: float(np.mean([c[k] for c in cell_points])) for k in keys}

    # Bootstrap: resample blocks within each domain, compute 8 cell metrics per draw, average!
    rng = np.random.default_rng(seed)
    boot_metrics: dict[str, np.ndarray] = {
        k: np.zeros(draws, dtype=np.float64)
        for k in (
            "delta_pen_em_pp",
            "delta_raw_em_pp",
            "delta_loss",
            "delta_ppl",
            "delta_raw_tok_acc_pp",
            "delta_pen_tok_acc_pp",
        )
    }

    for d in DOMAINS:
        blocks = sorted(dom_blocks[d])
        b_cnt = len(blocks)
        idx = rng.integers(0, b_cnt, size=(draws, b_cnt))
        for lg in LANGS:
            mat = np.stack(
                [dom_blocks[d][b].get(lg, np.zeros(16, dtype=np.float64)) for b in blocks],
                axis=0,
            )
            totals = np.zeros((draws, 16), dtype=np.float64)
            for start in range(0, draws, 2000):
                end = min(start + 2000, draws)
                totals[start:end] = mat[idx[start:end]].sum(axis=1)
            n_b = totals[:, 0]
            tok_b = totals[:, 1]
            v1_l = totals[:, 2] / tok_b
            v2_l = totals[:, 3] / tok_b
            boot_metrics["delta_pen_em_pp"] += (100.0 * (totals[:, 11] - totals[:, 10]) / n_b) / 8.0
            boot_metrics["delta_raw_em_pp"] += (100.0 * (totals[:, 9] - totals[:, 8]) / n_b) / 8.0
            boot_metrics["delta_loss"] += (v2_l - v1_l) / 8.0
            boot_metrics["delta_ppl"] += (np.exp(v2_l) - np.exp(v1_l)) / 8.0
            boot_metrics["delta_raw_tok_acc_pp"] += (
                100.0 * (totals[:, 5] - totals[:, 4]) / tok_b
            ) / 8.0
            boot_metrics["delta_pen_tok_acc_pp"] += (
                100.0 * (totals[:, 7] - totals[:, 6]) / tok_b
            ) / 8.0

    def ci95(arr: np.ndarray) -> list[float]:
        lo, hi = np.quantile(arr, [0.025, 0.975])
        return [float(lo), float(hi)]

    return dict(
        group_type="macro_domain_lang",
        group_value="all_8_cells",
        n_rows=len(rows),
        n_pairs=len({r["group_id"] for r in rows}),
        n_blocks=len({r["block"] for r in rows}),
        target_tokens=sum(r["target_tokens"] for r in rows),
        v1_pen_em_count=sum(r["v1_pen_em"] for r in rows),
        v2_pen_em_count=sum(r["v2_pen_em"] for r in rows),
        v1_raw_em_count=sum(r["v1_raw_em"] for r in rows),
        v2_raw_em_count=sum(r["v2_raw_em"] for r in rows),
        both_pass=sum(1 for r in rows if r["v1_pen_em"] == 1 and r["v2_pen_em"] == 1),
        both_fail=sum(1 for r in rows if r["v1_pen_em"] == 0 and r["v2_pen_em"] == 0),
        gain_v1_to_v2=sum(1 for r in rows if r["v1_pen_em"] == 0 and r["v2_pen_em"] == 1),
        loss_v1_to_v2=sum(1 for r in rows if r["v1_pen_em"] == 1 and r["v2_pen_em"] == 0),
        net_gain=sum(r["v2_pen_em"] - r["v1_pen_em"] for r in rows),
        **point,
        ci95_delta_pen_em_pp=ci95(boot_metrics["delta_pen_em_pp"]),
        ci95_delta_raw_em_pp=ci95(boot_metrics["delta_raw_em_pp"]),
        ci95_delta_loss=ci95(boot_metrics["delta_loss"]),
        ci95_delta_ppl=ci95(boot_metrics["delta_ppl"]),
        ci95_delta_raw_tok_acc_pp=ci95(boot_metrics["delta_raw_tok_acc_pp"]),
        ci95_delta_pen_tok_acc_pp=ci95(boot_metrics["delta_pen_tok_acc_pp"]),
    )


def error_diagnostics(rows: list[dict[str, Any]]) -> dict[str, Any]:
    """Analyze mismatch positions, repetition penalty impact, and bilingual pair consistency."""
    out: dict[str, Any] = {}
    for model in MODELS:
        em_k = f"{model}_pen_em"
        raw_k = f"{model}_raw_em"
        mm_k = f"{model}_pen_mismatch"
        buckets = {
            "exact_match": 0,
            "pos_0": 0,
            "pos_1_5": 0,
            "pos_6_20": 0,
            "pos_21_plus_non_eos": 0,
            "eos_only": 0,
        }
        raw_pass_pen_fail = 0
        raw_fail_pen_pass = 0
        by_group: dict[str, dict[str, int]] = defaultdict(dict)
        for r in rows:
            by_group[r["group_id"]][r["lang"]] = r[em_k]
            if r[raw_k] == 1 and r[em_k] == 0:
                raw_pass_pen_fail += 1
            elif r[raw_k] == 0 and r[em_k] == 1:
                raw_fail_pen_pass += 1
            pos = r[mm_k]
            if r[em_k] == 1:
                buckets["exact_match"] += 1
            elif pos == r["target_tokens"] - 1:
                buckets["eos_only"] += 1
            elif pos == 0:
                buckets["pos_0"] += 1
            elif 1 <= pos <= 5:
                buckets["pos_1_5"] += 1
            elif 6 <= pos <= 20:
                buckets["pos_6_20"] += 1
            else:
                buckets["pos_21_plus_non_eos"] += 1

        pair_cons = {"both_pass": 0, "only_vi": 0, "only_en": 0, "neither": 0}
        for pair in by_group.values():
            vi, en = pair["vi"], pair["en"]
            if vi and en:
                pair_cons["both_pass"] += 1
            elif vi:
                pair_cons["only_vi"] += 1
            elif en:
                pair_cons["only_en"] += 1
            else:
                pair_cons["neither"] += 1

        out[model] = dict(
            mismatch_buckets=buckets,
            penalty_effect=dict(
                raw_pass_pen_fail=raw_pass_pen_fail,
                raw_fail_pen_pass=raw_fail_pen_pass,
                net_penalty_effect=raw_fail_pen_pass - raw_pass_pen_fail,
            ),
            bilingual_pair_consistency=pair_cons,
        )
    return out


def summarize_generation(
    gen_v1: list[dict[str, Any]],
    gen_v2: list[dict[str, Any]],
    tf_paired: list[dict[str, Any]],
    selected_groups: list[dict[str, Any]],
) -> dict[str, Any]:
    """Verify and summarize the 64 balanced independent generation samples per split."""
    check(len(gen_v1) == len(gen_v2) == 64, "Expected 64 generation rows")
    expected_gids = {s["group_id"] for s in selected_groups}
    tf_map = {r["row_idx"]: r for r in tf_paired}

    def single_model(rows: list[dict[str, Any]], model: str) -> dict[str, Any]:
        check({r["group_id"] for r in rows} == expected_gids, "Generation group_id mismatch")
        em_key = f"{model}_pen_em"
        c11 = c10 = c01 = c00 = 0
        for r in rows:
            tf_val = tf_map[r["row_idx"]][em_key]
            check(r["tf_pen_exact_match"] == tf_val, "TF/GEN pairing drift")
            g = r["gen_exact_match"]
            if tf_val == 1 and g == 1:
                c11 += 1
            elif tf_val == 1 and g == 0:
                c10 += 1
            elif tf_val == 0 and g == 1:
                c01 += 1
            else:
                c00 += 1
        n = len(rows)
        clarify_rows = [r for r in rows if r["action"] == "clarify"]
        rewrite_rows = [r for r in rows if r["action"] == "rewrite"]
        vi_rows = [r for r in rows if r["lang"] == "vi"]
        en_rows = [r for r in rows if r["lang"] == "en"]

        by_slice: dict[str, dict[str, Any]] = {}
        for dim, vals in [
            ("domain", DOMAINS),
            ("lang", LANGS),
            ("band", BANDS),
            ("action", ACTIONS),
        ]:
            by_slice[dim] = {}
            for v in vals:
                sub = [r for r in rows if r[dim] == v]
                by_slice[dim][v] = dict(
                    n=len(sub),
                    gen_em=sum(r["gen_exact_match"] for r in sub),
                    gen_em_pct=round(100.0 * sum(r["gen_exact_match"] for r in sub) / len(sub), 2),
                    qmark_ok=sum(r["gen_action_qmark_ok"] for r in sub),
                    qmark_ok_pct=round(
                        100.0 * sum(r["gen_action_qmark_ok"] for r in sub) / len(sub), 2
                    ),
                    stop_eos=sum(r["gen_stop_eos"] for r in sub),
                    tf_agree=sum(r["tf_gen_agree"] for r in sub),
                )

        return dict(
            n=n,
            gen_exact_match=sum(r["gen_exact_match"] for r in rows),
            gen_exact_match_pct=round(100.0 * sum(r["gen_exact_match"] for r in rows) / n, 2),
            gen_text_exact_match=sum(r["gen_text_exact_match"] for r in rows),
            gen_norm_exact_match=sum(r["gen_norm_exact_match"] for r in rows),
            gen_stop_eos=sum(r["gen_stop_eos"] for r in rows),
            gen_stop_eos_pct=round(100.0 * sum(r["gen_stop_eos"] for r in rows) / n, 2),
            gen_eos_match=sum(r["gen_eos_match"] for r in rows),
            gen_eos_match_pct=round(100.0 * sum(r["gen_eos_match"] for r in rows) / n, 2),
            gen_action_qmark_ok=sum(r["gen_action_qmark_ok"] for r in rows),
            gen_action_qmark_ok_pct=round(
                100.0 * sum(r["gen_action_qmark_ok"] for r in rows) / n, 2
            ),
            clarify_qmark_ok=sum(r["gen_action_qmark_ok"] for r in clarify_rows),
            clarify_n=len(clarify_rows),
            rewrite_qmark_ok=sum(r["gen_action_qmark_ok"] for r in rewrite_rows),
            rewrite_n=len(rewrite_rows),
            gen_lang_script_ok=sum(r["gen_lang_script_ok"] for r in rows),
            vi_script_ok=sum(r["gen_lang_script_ok"] for r in vi_rows),
            en_script_ok=sum(r["gen_lang_script_ok"] for r in en_rows),
            tf_gen_agree=sum(r["tf_gen_agree"] for r in rows),
            tf_gen_agree_pct=round(100.0 * sum(r["tf_gen_agree"] for r in rows) / n, 2),
            tf_gen_confusion=dict(tf1_gen1=c11, tf1_gen0=c10, tf0_gen1=c01, tf0_gen0=c00),
            mean_common_prefix_tokens=round(
                float(np.mean([r["common_prefix_tokens"] for r in rows])), 2
            ),
            mean_gen_content_tokens=round(
                float(np.mean([r["gen_content_tokens"] for r in rows])), 2
            ),
            mean_target_content_tokens=round(
                float(np.mean([r["target_tokens"] - 1 for r in rows])), 2
            ),
            by_slice=by_slice,
        )

    s1 = single_model(gen_v1, "v1")
    s2 = single_model(gen_v2, "v2")
    gain = sum(
        1
        for a, b in zip(gen_v1, gen_v2, strict=True)
        if a["gen_exact_match"] == 0 and b["gen_exact_match"] == 1
    )
    loss_f = sum(
        1
        for a, b in zip(gen_v1, gen_v2, strict=True)
        if a["gen_exact_match"] == 1 and b["gen_exact_match"] == 0
    )
    both_p = sum(
        1
        for a, b in zip(gen_v1, gen_v2, strict=True)
        if a["gen_exact_match"] == 1 and b["gen_exact_match"] == 1
    )
    both_f = sum(
        1
        for a, b in zip(gen_v1, gen_v2, strict=True)
        if a["gen_exact_match"] == 0 and b["gen_exact_match"] == 0
    )
    return dict(
        v1=s1,
        v2=s2,
        paired=dict(
            both_pass=both_p,
            both_fail=both_f,
            gain_v1_to_v2=gain,
            loss_v1_to_v2=loss_f,
            net_gain=gain - loss_f,
            delta_gen_em_pp=round(s2["gen_exact_match_pct"] - s1["gen_exact_match_pct"], 2),
            delta_qmark_ok_pp=round(
                s2["gen_action_qmark_ok_pct"] - s1["gen_action_qmark_ok_pct"], 2
            ),
        ),
    )


def analyze_split(
    paired: list[dict[str, Any]],
    gen_v1: list[dict[str, Any]],
    gen_v2: list[dict[str, Any]],
    selected_groups: list[dict[str, Any]],
) -> dict[str, Any]:
    """Compute all required breakdowns for a single split."""
    slices: list[dict[str, Any]] = []
    micro = summarize_slice(paired, "overall", "micro")
    macro = summarize_macro_domain_lang(paired)
    slices.append(micro)
    slices.append(macro)

    by_domain: dict[str, Any] = {}
    for d in DOMAINS:
        sub = [r for r in paired if r["domain"] == d]
        res = summarize_slice(sub, "domain", d, stratify_by_domain=False)
        by_domain[d] = res
        slices.append(res)

    by_lang: dict[str, Any] = {}
    for lg in LANGS:
        sub = [r for r in paired if r["lang"] == lg]
        res = summarize_slice(sub, "lang", lg, stratify_by_domain=True)
        by_lang[lg] = res
        slices.append(res)

    by_domain_lang: dict[str, Any] = {}
    for d in DOMAINS:
        for lg in LANGS:
            key = f"{d}__{lg}"
            sub = [r for r in paired if r["domain"] == d and r["lang"] == lg]
            res = summarize_slice(sub, "domain_lang", key, stratify_by_domain=False)
            by_domain_lang[key] = res
            slices.append(res)

    by_band: dict[str, Any] = {}
    for b in BANDS:
        sub = [r for r in paired if r["band"] == b]
        res = summarize_slice(sub, "band", b, stratify_by_domain=True)
        by_band[b] = res
        slices.append(res)

    by_action: dict[str, Any] = {}
    for a in ACTIONS:
        sub = [r for r in paired if r["action"] == a]
        res = summarize_slice(sub, "action", a, stratify_by_domain=True)
        by_action[a] = res
        slices.append(res)

    by_band_action: dict[str, Any] = {}
    for b in BANDS:
        for a in ACTIONS:
            key = f"{b}__{a}"
            sub = [r for r in paired if r["band"] == b and r["action"] == a]
            res = summarize_slice(sub, "band_action", key, stratify_by_domain=True)
            by_band_action[key] = res
            slices.append(res)

    by_domain_action: dict[str, Any] = {}
    for d in DOMAINS:
        for a in ACTIONS:
            key = f"{d}__{a}"
            sub = [r for r in paired if r["domain"] == d and r["action"] == a]
            res = summarize_slice(sub, "domain_action", key, stratify_by_domain=False)
            by_domain_action[key] = res
            slices.append(res)

    by_lang_action: dict[str, Any] = {}
    for lg in LANGS:
        for a in ACTIONS:
            key = f"{lg}__{a}"
            sub = [r for r in paired if r["lang"] == lg and r["action"] == a]
            res = summarize_slice(sub, "lang_action", key, stratify_by_domain=True)
            by_lang_action[key] = res
            slices.append(res)

    return dict(
        micro=micro,
        macro_domain_lang=macro,
        by_domain=by_domain,
        by_lang=by_lang,
        by_domain_lang=by_domain_lang,
        by_band=by_band,
        by_action=by_action,
        by_band_action=by_band_action,
        by_domain_action=by_domain_action,
        by_lang_action=by_lang_action,
        all_slices=slices,
        diagnostics=error_diagnostics(paired),
        generation=summarize_generation(gen_v1, gen_v2, paired, selected_groups),
    )


# ---------------------------------------------------------------------------
# Pure-Python SVG Chart Generators
# ---------------------------------------------------------------------------

C_V1 = "#2563EB"      # Royal blue
C_V2 = "#EA580C"      # Warm orange
C_POS = "#16A34A"     # Emerald green
C_NEG = "#DC2626"     # Crimson red
C_MUTED = "#64748B"   # Slate gray
C_GRID = "#E2E8F0"    # Light border
C_TEXT = "#0F172A"    # Dark navy
C_BG = "#FFFFFF"


def _svg_open(w: int, h: int, title: str, subtitle: str) -> list[str]:
    return [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}" '
        f'viewBox="0 0 {w} {h}" font-family="Segoe UI, Arial, sans-serif">',
        f'<rect width="{w}" height="{h}" fill="{C_BG}" rx="8"/>',
        f'<rect x="1" y="1" width="{w - 2}" height="{h - 2}" fill="none" '
        f'stroke="{C_GRID}" stroke-width="1.5" rx="8"/>',
        f'<text x="32" y="38" font-size="20" font-weight="700" fill="{C_TEXT}">'
        f"{escape(title)}</text>",
        f'<text x="32" y="60" font-size="12.5" fill="{C_MUTED}">{escape(subtitle)}</text>',
    ]


def _draw_grouped_bars_panel(
    svg: list[str],
    x0: float,
    y0: float,
    pw: float,
    ph: float,
    panel_title: str,
    categories: list[str],
    v1_vals: list[float],
    v2_vals: list[float],
    y_min: float,
    y_max: float,
    fmt: str = "{:.2f}",
    unit: str = "",
) -> None:
    svg.append(
        f'<text x="{x0:.1f}" y="{y0 - 12:.1f}" font-size="14" font-weight="700" '
        f'fill="{C_TEXT}">{escape(panel_title)}</text>'
    )
    svg.append(
        f'<rect x="{x0:.1f}" y="{y0:.1f}" width="{pw:.1f}" height="{ph:.1f}" '
        f'fill="#F8FAFC" stroke="{C_GRID}" stroke-width="1"/>'
    )
    n_ticks = 5
    for i in range(n_ticks + 1):
        frac = i / n_ticks
        val = y_min + frac * (y_max - y_min)
        yy = y0 + ph - frac * ph
        svg.append(
            f'<line x1="{x0:.1f}" y1="{yy:.1f}" x2="{x0 + pw:.1f}" y2="{yy:.1f}" '
            f'stroke="{C_GRID}" stroke-width="1"/>'
        )
        lbl = fmt.format(val) + unit
        svg.append(
            f'<text x="{x0 - 8:.1f}" y="{yy + 4:.1f}" font-size="11" '
            f'text-anchor="end" fill="{C_MUTED}">{escape(lbl)}</text>'
        )

    n = len(categories)
    group_w = pw / n
    bar_w = min(group_w * 0.30, 42.0)
    gap = max(bar_w * 0.22, 5.0)
    span = max(y_max - y_min, 1e-9)

    for idx, (cat, a, b) in enumerate(zip(categories, v1_vals, v2_vals, strict=True)):
        cx = x0 + (idx + 0.5) * group_w
        for val, color, dx in ((a, C_V1, -(bar_w + gap / 2)), (b, C_V2, gap / 2)):
            h = max(0.0, min(1.0, (val - y_min) / span)) * ph
            bx = cx + dx
            by = y0 + ph - h
            svg.append(
                f'<rect x="{bx:.1f}" y="{by:.1f}" width="{bar_w:.1f}" height="{h:.1f}" '
                f'fill="{color}" rx="3"/>'
            )
            txt = fmt.format(val) + unit
            svg.append(
                f'<text x="{bx + bar_w / 2:.1f}" y="{by - 5:.1f}" font-size="10.5" '
                f'font-weight="600" text-anchor="middle" fill="{C_TEXT}">{escape(txt)}</text>'
            )
        svg.append(
            f'<text x="{cx:.1f}" y="{y0 + ph + 18:.1f}" font-size="11.5" '
            f'font-weight="600" text-anchor="middle" fill="{C_TEXT}">{escape(cat)}</text>'
        )


def _draw_delta_forest_panel(
    svg: list[str],
    x0: float,
    y0: float,
    pw: float,
    ph: float,
    panel_title: str,
    labels: list[str],
    deltas_val: list[float],
    cis_val: list[list[float]],
    deltas_test: list[float],
    cis_test: list[list[float]],
    unit: str = " pp",
) -> None:
    svg.append(
        f'<text x="{x0:.1f}" y="{y0 - 12:.1f}" font-size="14" font-weight="700" '
        f'fill="{C_TEXT}">{escape(panel_title)}</text>'
    )
    svg.append(
        f'<rect x="{x0:.1f}" y="{y0:.1f}" width="{pw:.1f}" height="{ph:.1f}" '
        f'fill="#F8FAFC" stroke="{C_GRID}" stroke-width="1"/>'
    )
    all_pts = [0.0]
    for lo, hi in cis_val + cis_test:
        all_pts.extend([lo, hi])
    for v in deltas_val + deltas_test:
        all_pts.append(v)
    lo_x = min(all_pts)
    hi_x = max(all_pts)
    pad = max((hi_x - lo_x) * 0.18, 0.5)
    lo_x -= pad
    hi_x += pad
    span = max(hi_x - lo_x, 1e-6)

    def map_x(val: float) -> float:
        return x0 + (val - lo_x) / span * pw

    # Vertical grid & zero line
    for frac in (0.0, 0.25, 0.5, 0.75, 1.0):
        v = lo_x + frac * span
        xx = map_x(v)
        svg.append(
            f'<line x1="{xx:.1f}" y1="{y0:.1f}" x2="{xx:.1f}" y2="{y0 + ph:.1f}" '
            f'stroke="{C_GRID}" stroke-width="1"/>'
        )
        svg.append(
            f'<text x="{xx:.1f}" y="{y0 + ph + 16:.1f}" font-size="10.5" '
            f'text-anchor="middle" fill="{C_MUTED}">{v:+.2f}</text>'
        )
    zx = map_x(0.0)
    svg.append(
        f'<line x1="{zx:.1f}" y1="{y0:.1f}" x2="{zx:.1f}" y2="{y0 + ph:.1f}" '
        f'stroke="{C_TEXT}" stroke-width="1.5" stroke-dasharray="4,3"/>'
    )

    row_h = ph / len(labels)
    for i, lbl in enumerate(labels):
        cy = y0 + (i + 0.5) * row_h
        if i > 0:
            ly = y0 + i * row_h
            svg.append(
                f'<line x1="{x0:.1f}" y1="{ly:.1f}" x2="{x0 + pw:.1f}" y2="{ly:.1f}" '
                f'stroke="{C_GRID}" stroke-width="0.8"/>'
            )
        svg.append(
            f'<text x="{x0 - 10:.1f}" y="{cy + 4:.1f}" font-size="11.5" font-weight="600" '
            f'text-anchor="end" fill="{C_TEXT}">{escape(lbl)}</text>'
        )
        for dy, d_val, ci, color in (
            (-7.0, deltas_val[i], cis_val[i], C_V1),
            (7.0, deltas_test[i], cis_test[i], C_V2),
        ):
            y_pos = cy + dy
            x_lo, x_hi, x_pt = map_x(ci[0]), map_x(ci[1]), map_x(d_val)
            svg.append(
                f'<line x1="{x_lo:.1f}" y1="{y_pos:.1f}" x2="{x_hi:.1f}" y2="{y_pos:.1f}" '
                f'stroke="{color}" stroke-width="2.2"/>'
            )
            svg.append(
                f'<circle cx="{x_pt:.1f}" cy="{y_pos:.1f}" r="4" fill="{color}"/>'
            )
            lbl_txt = f"{d_val:+.2f}{unit}"
            svg.append(
                f'<text x="{x_hi + 6:.1f}" y="{y_pos + 3.5:.1f}" font-size="10" '
                f'font-weight="600" fill="{color}">{escape(lbl_txt)}</text>'
            )


def generate_charts(summary: dict[str, Any]) -> list[str]:
    FIG_DIR.mkdir(parents=True, exist_ok=True)
    saved: list[str] = []
    val = summary["splits"]["validation"]
    tst = summary["splits"]["test"]

    # Chart 1: 4-panel overall comparison
    w, h = 1120, 660
    svg = _svg_open(
        w,
        h,
        "E02-v1 vs E02-v2 · Tổng quan trên Validation (n=2.968) và Test (n=2.968)",
        "Run E02_holdout_20261222T125610+0700 · BF16 + LoRA r16 · Penalty 1,1 (EM) · Seed 42",
    )
    # Legend
    svg.append(f'<rect x="850" y="24" width="14" height="14" fill="{C_V1}" rx="2"/>')
    svg.append(
        f'<text x="870" y="36" font-size="12.5" font-weight="600" fill="{C_TEXT}">'
        "E02-v1 (bước 1.484)</text>"
    )
    svg.append(f'<rect x="850" y="46" width="14" height="14" fill="{C_V2}" rx="2"/>')
    svg.append(
        f'<text x="870" y="58" font-size="12.5" font-weight="600" fill="{C_TEXT}">'
        "E02-v2 (bước 36)</text>"
    )

    cats = ["Validation (n=2.968)", "Test (n=2.968)"]
    vm, tm = val["micro"], tst["micro"]
    em_vals = [
        vm["v1_pen_em_pct"],
        vm["v2_pen_em_pct"],
        tm["v1_pen_em_pct"],
        tm["v2_pen_em_pct"],
    ]
    em_max = min(100.0, max(em_vals) + 10.0)
    em_min = max(0.0, min(em_vals) - 15.0)
    _draw_grouped_bars_panel(
        svg, 85, 110, 440, 210,
        "Exact Match toàn nhãn kèm EOS (%, penalty 1,1)",
        cats,
        [vm["v1_pen_em_pct"], tm["v1_pen_em_pct"]],
        [vm["v2_pen_em_pct"], tm["v2_pen_em_pct"]],
        round(em_min / 5) * 5,
        min(100.0, math.ceil(em_max / 5) * 5),
        "{:.2f}",
        "%",
    )
    ta_vals = [
        vm["v1_raw_tok_acc_pct"],
        vm["v2_raw_tok_acc_pct"],
        tm["v1_raw_tok_acc_pct"],
        tm["v2_raw_tok_acc_pct"],
    ]
    ta_min = max(0.0, math.floor(min(ta_vals) - 2.0))
    _draw_grouped_bars_panel(
        svg, 635, 110, 440, 210,
        "Token Accuracy Top-1 trước phạt lặp (%)",
        cats,
        [vm["v1_raw_tok_acc_pct"], tm["v1_raw_tok_acc_pct"]],
        [vm["v2_raw_tok_acc_pct"], tm["v2_raw_tok_acc_pct"]],
        ta_min,
        100.0,
        "{:.2f}",
        "%",
    )
    loss_max = max(vm["v1_loss"], vm["v2_loss"], tm["v1_loss"], tm["v2_loss"]) * 1.25
    _draw_grouped_bars_panel(
        svg, 85, 400, 440, 210,
        "Cross-Entropy Loss (tự nhiên, thấp hơn tốt hơn)",
        cats,
        [vm["v1_loss"], tm["v1_loss"]],
        [vm["v2_loss"], tm["v2_loss"]],
        0.0,
        round(loss_max, 3),
        "{:.4f}",
    )
    ppl_min = 1.0
    ppl_max = max(vm["v1_ppl"], vm["v2_ppl"], tm["v1_ppl"], tm["v2_ppl"]) * 1.05
    _draw_grouped_bars_panel(
        svg, 635, 400, 440, 210,
        "Perplexity = exp(Loss) (thấp hơn tốt hơn)",
        cats,
        [vm["v1_ppl"], tm["v1_ppl"]],
        [vm["v2_ppl"], tm["v2_ppl"]],
        ppl_min,
        round(ppl_max, 3),
        "{:.4f}",
    )
    svg.append("</svg>")
    p1 = FIG_DIR / "01_overall_v1_vs_v2.svg"
    p1.write_text("\n".join(svg), encoding="utf8")
    saved.append(p1.relative_to(ROOT).as_posix())

    # Chart 2: Domain & Language breakdown + Delta 95% CI
    w, h = 1160, 680
    svg = _svg_open(
        w,
        h,
        "So sánh Exact Match (%) theo Miền và Ngôn ngữ · Validation vs Test",
        "Trái: EM (penalty 1,1) trên Test · Phải: Delta (V2 − V1, điểm %) & 95% CI block bootstrap",
    )
    svg.append(f'<rect x="920" y="22" width="13" height="13" fill="{C_V1}" rx="2"/>')
    svg.append(
        f'<text x="938" y="33" font-size="12" font-weight="600" fill="{C_TEXT}">'
        "Trái: V1 | Phải: Validation</text>"
    )
    svg.append(f'<rect x="920" y="42" width="13" height="13" fill="{C_V2}" rx="2"/>')
    svg.append(
        f'<text x="938" y="53" font-size="12" font-weight="600" fill="{C_TEXT}">'
        "Trái: V2 | Phải: Test</text>"
    )

    dom_lbls = [DOMAIN_LABELS[d] for d in DOMAINS]
    lang_lbls = [LANG_LABELS[lg] for lg in LANGS]
    _draw_grouped_bars_panel(
        svg, 75, 115, 490, 220,
        "Exact Match theo Miền trên tập Test (%)",
        dom_lbls,
        [tst["by_domain"][d]["v1_pen_em_pct"] for d in DOMAINS],
        [tst["by_domain"][d]["v2_pen_em_pct"] for d in DOMAINS],
        0.0,
        100.0,
        "{:.1f}",
        "%",
    )
    _draw_grouped_bars_panel(
        svg, 75, 415, 490, 210,
        "Exact Match theo Ngôn ngữ trên tập Test (%)",
        lang_lbls,
        [tst["by_lang"][lg]["v1_pen_em_pct"] for lg in LANGS],
        [tst["by_lang"][lg]["v2_pen_em_pct"] for lg in LANGS],
        0.0,
        100.0,
        "{:.2f}",
        "%",
    )
    forest_labels = dom_lbls + lang_lbls
    d_val = [val["by_domain"][d]["delta_pen_em_pp"] for d in DOMAINS] + [
        val["by_lang"][lg]["delta_pen_em_pp"] for lg in LANGS
    ]
    ci_val = [val["by_domain"][d]["ci95_delta_pen_em_pp"] for d in DOMAINS] + [
        val["by_lang"][lg]["ci95_delta_pen_em_pp"] for lg in LANGS
    ]
    d_tst = [tst["by_domain"][d]["delta_pen_em_pp"] for d in DOMAINS] + [
        tst["by_lang"][lg]["delta_pen_em_pp"] for lg in LANGS
    ]
    ci_tst = [tst["by_domain"][d]["ci95_delta_pen_em_pp"] for d in DOMAINS] + [
        tst["by_lang"][lg]["ci95_delta_pen_em_pp"] for lg in LANGS
    ]
    _draw_delta_forest_panel(
        svg, 725, 115, 345, 510,
        "Delta Exact Match (V2 − V1, điểm %) & 95% CI",
        forest_labels,
        d_val,
        ci_val,
        d_tst,
        ci_tst,
    )
    svg.append("</svg>")
    p2 = FIG_DIR / "02_domain_and_language.svg"
    p2.write_text("\n".join(svg), encoding="utf8")
    saved.append(p2.relative_to(ROOT).as_posix())

    # Chart 3: Band & Action breakdown + Delta 95% CI
    w, h = 1160, 680
    svg = _svg_open(
        w,
        h,
        "So sánh Exact Match (%) theo Độ dài Prompt và Loại hành động",
        "Trái: EM (penalty 1,1) trên Test · Phải: Delta (V2 − V1, điểm %) & 95% CI block bootstrap",
    )
    svg.append(f'<rect x="920" y="22" width="13" height="13" fill="{C_V1}" rx="2"/>')
    svg.append(
        f'<text x="938" y="33" font-size="12" font-weight="600" fill="{C_TEXT}">'
        "Trái: V1 | Phải: Validation</text>"
    )
    svg.append(f'<rect x="920" y="42" width="13" height="13" fill="{C_V2}" rx="2"/>')
    svg.append(
        f'<text x="938" y="53" font-size="12" font-weight="600" fill="{C_TEXT}">'
        "Trái: V2 | Phải: Test</text>"
    )

    band_lbls = [BAND_LABELS[b] for b in BANDS]
    act_lbls = [ACTION_LABELS[a] for a in ACTIONS]
    _draw_grouped_bars_panel(
        svg, 75, 115, 490, 220,
        "Exact Match theo Độ dài Prompt trên tập Test (%)",
        band_lbls,
        [tst["by_band"][b]["v1_pen_em_pct"] for b in BANDS],
        [tst["by_band"][b]["v2_pen_em_pct"] for b in BANDS],
        0.0,
        100.0,
        "{:.1f}",
        "%",
    )
    _draw_grouped_bars_panel(
        svg, 75, 415, 490, 210,
        "Exact Match theo Loại hành động trên tập Test (%)",
        act_lbls,
        [tst["by_action"][a]["v1_pen_em_pct"] for a in ACTIONS],
        [tst["by_action"][a]["v2_pen_em_pct"] for a in ACTIONS],
        0.0,
        100.0,
        "{:.2f}",
        "%",
    )
    forest_labels = band_lbls + act_lbls
    d_val = [val["by_band"][b]["delta_pen_em_pp"] for b in BANDS] + [
        val["by_action"][a]["delta_pen_em_pp"] for a in ACTIONS
    ]
    ci_val = [val["by_band"][b]["ci95_delta_pen_em_pp"] for b in BANDS] + [
        val["by_action"][a]["ci95_delta_pen_em_pp"] for a in ACTIONS
    ]
    d_tst = [tst["by_band"][b]["delta_pen_em_pp"] for b in BANDS] + [
        tst["by_action"][a]["delta_pen_em_pp"] for a in ACTIONS
    ]
    ci_tst = [tst["by_band"][b]["ci95_delta_pen_em_pp"] for b in BANDS] + [
        tst["by_action"][a]["ci95_delta_pen_em_pp"] for a in ACTIONS
    ]
    _draw_delta_forest_panel(
        svg, 725, 115, 345, 510,
        "Delta Exact Match (V2 − V1, điểm %) & 95% CI",
        forest_labels,
        d_val,
        ci_val,
        d_tst,
        ci_tst,
    )
    svg.append("</svg>")
    p3 = FIG_DIR / "03_band_and_action.svg"
    p3.write_text("\n".join(svg), encoding="utf8")
    saved.append(p3.relative_to(ROOT).as_posix())

    # Chart 4: Independent Generation Check (n=64/split)
    w, h = 1120, 440
    svg = _svg_open(
        w,
        h,
        "Kiểm tự sinh độc lập Transformers Generate (n=64 mỗi tập · 32 cặp cân bằng)",
        "Không cấp nhãn · Greedy + KV cache + penalty 1,1 · Không suy rộng ra tỷ lệ toàn tập",
    )
    svg.append(f'<rect x="850" y="22" width="14" height="14" fill="{C_V1}" rx="2"/>')
    svg.append(
        f'<text x="870" y="34" font-size="12.5" font-weight="600" fill="{C_TEXT}">E02-v1</text>'
    )
    svg.append(f'<rect x="960" y="22" width="14" height="14" fill="{C_V2}" rx="2"/>')
    svg.append(
        f'<text x="980" y="34" font-size="12.5" font-weight="600" fill="{C_TEXT}">E02-v2</text>'
    )

    gv, gt = val["generation"], tst["generation"]
    gen_cats = ["Khớp nhãn+EOS", "Dừng EOS chuẩn", "Hành động '?'", "Đồng thuận TF"]
    _draw_grouped_bars_panel(
        svg, 75, 115, 455, 270,
        "Validation · Kiểm tự sinh (n=64)",
        gen_cats,
        [
            gv["v1"]["gen_exact_match_pct"],
            gv["v1"]["gen_eos_match_pct"],
            gv["v1"]["gen_action_qmark_ok_pct"],
            gv["v1"]["tf_gen_agree_pct"],
        ],
        [
            gv["v2"]["gen_exact_match_pct"],
            gv["v2"]["gen_eos_match_pct"],
            gv["v2"]["gen_action_qmark_ok_pct"],
            gv["v2"]["tf_gen_agree_pct"],
        ],
        0.0,
        105.0,
        "{:.1f}",
        "%",
    )
    _draw_grouped_bars_panel(
        svg, 615, 115, 455, 270,
        "Test · Kiểm tự sinh (n=64)",
        gen_cats,
        [
            gt["v1"]["gen_exact_match_pct"],
            gt["v1"]["gen_eos_match_pct"],
            gt["v1"]["gen_action_qmark_ok_pct"],
            gt["v1"]["tf_gen_agree_pct"],
        ],
        [
            gt["v2"]["gen_exact_match_pct"],
            gt["v2"]["gen_eos_match_pct"],
            gt["v2"]["gen_action_qmark_ok_pct"],
            gt["v2"]["tf_gen_agree_pct"],
        ],
        0.0,
        105.0,
        "{:.1f}",
        "%",
    )
    svg.append("</svg>")
    p4 = FIG_DIR / "04_generation_and_agreement.svg"
    p4.write_text("\n".join(svg), encoding="utf8")
    saved.append(p4.relative_to(ROOT).as_posix())

    # Chart 5: Paired Flips & Error Mismatch Position (Test)
    w, h = 1120, 460
    svg = _svg_open(
        w,
        h,
        "Phân tích chuyển trạng thái ghép cặp (V1 ↔ V2) và Vị trí sai đầu tiên trên Test",
        "Trái: Chuyển trạng thái ghép cặp · Phải: Vị trí token sai đầu tiên ở các mẫu trượt",
    )
    # Left panel: Paired gain vs loss across slices on Test
    flip_cats = ["Tổng", "Short", "Medium", "Long", "Extended", "Rewrite", "Clarify"]
    flip_objs = [
        tst["micro"],
        tst["by_band"]["short"],
        tst["by_band"]["medium"],
        tst["by_band"]["long"],
        tst["by_band"]["extended"],
        tst["by_action"]["rewrite"],
        tst["by_action"]["clarify"],
    ]
    gains = [o["gain_v1_to_v2"] for o in flip_objs]
    losses = [o["loss_v1_to_v2"] for o in flip_objs]
    max_fl = max(max(gains), max(losses), 10) * 1.2
    # Temporarily draw using custom colors (Green for gain, Red for loss)
    x0, y0, pw, ph = 70.0, 115.0, 480.0, 285.0
    svg.append(
        f'<text x="{x0:.1f}" y="{y0 - 12:.1f}" font-size="14" font-weight="700" '
        f'fill="{C_TEXT}">Chuyển trạng thái ghép cặp trên Test (số mẫu)</text>'
    )
    svg.append(
        f'<rect x="{x0:.1f}" y="{y0:.1f}" width="{pw:.1f}" height="{ph:.1f}" '
        f'fill="#F8FAFC" stroke="{C_GRID}" stroke-width="1"/>'
    )
    for i in range(6):
        frac = i / 5
        val_t = frac * max_fl
        yy = y0 + ph - frac * ph
        svg.append(
            f'<line x1="{x0:.1f}" y1="{yy:.1f}" x2="{x0 + pw:.1f}" y2="{yy:.1f}" '
            f'stroke="{C_GRID}" stroke-width="1"/>'
        )
        svg.append(
            f'<text x="{x0 - 8:.1f}" y="{yy + 4:.1f}" font-size="10.5" '
            f'text-anchor="end" fill="{C_MUTED}">{int(round(val_t))}</text>'
        )
    gw = pw / len(flip_cats)
    bw = min(gw * 0.32, 24.0)
    for idx, (cat, g_cnt, l_cnt) in enumerate(zip(flip_cats, gains, losses, strict=True)):
        cx = x0 + (idx + 0.5) * gw
        for cnt, col, dx in ((g_cnt, C_POS, -(bw + 2)), (l_cnt, C_NEG, 2)):
            bh = (cnt / max_fl) * ph
            by = y0 + ph - bh
            svg.append(
                f'<rect x="{cx + dx:.1f}" y="{by:.1f}" width="{bw:.1f}" height="{bh:.1f}" '
                f'fill="{col}" rx="2"/>'
            )
            svg.append(
                f'<text x="{cx + dx + bw / 2:.1f}" y="{by - 4:.1f}" font-size="10" '
                f'font-weight="600" text-anchor="middle" fill="{C_TEXT}">{cnt}</text>'
            )
        svg.append(
            f'<text x="{cx:.1f}" y="{y0 + ph + 18:.1f}" font-size="11" font-weight="600" '
            f'text-anchor="middle" fill="{C_TEXT}">{escape(cat)}</text>'
        )
    svg.append(f'<rect x="75" y="425" width="12" height="12" fill="{C_POS}" rx="2"/>')
    svg.append(f'<text x="93" y="435" font-size="11.5" fill="{C_TEXT}">V1 trượt → V2 đạt</text>')
    svg.append(f'<rect x="235" y="425" width="12" height="12" fill="{C_NEG}" rx="2"/>')
    svg.append(f'<text x="253" y="435" font-size="11.5" fill="{C_TEXT}">V1 đạt → V2 trượt</text>')

    # Right panel: Mismatch position buckets on Test (V1 vs V2)
    b_keys = ["pos_0", "pos_1_5", "pos_6_20", "pos_21_plus_non_eos", "eos_only"]
    b_lbls = ["Token 0", "Token 1–5", "Token 6–20", "Token 21+", "Chỉ sai EOS"]
    d1 = tst["diagnostics"]["v1"]["mismatch_buckets"]
    d2 = tst["diagnostics"]["v2"]["mismatch_buckets"]
    m_max = max(max(d1[k] for k in b_keys), max(d2[k] for k in b_keys), 10) * 1.2
    _draw_grouped_bars_panel(
        svg, 610, 115, 470, 285,
        "Vị trí token sai đầu tiên trên Test (số mẫu trượt)",
        b_lbls,
        [float(d1[k]) for k in b_keys],
        [float(d2[k]) for k in b_keys],
        0.0,
        math.ceil(m_max / 10) * 10,
        "{:.0f}",
    )
    svg.append(f'<rect x="615" y="425" width="12" height="12" fill="{C_V1}" rx="2"/>')
    svg.append(f'<text x="633" y="435" font-size="11.5" fill="{C_TEXT}">E02-v1</text>')
    svg.append(f'<rect x="715" y="425" width="12" height="12" fill="{C_V2}" rx="2"/>')
    svg.append(f'<text x="733" y="435" font-size="11.5" fill="{C_TEXT}">E02-v2</text>')

    svg.append("</svg>")
    p5 = FIG_DIR / "05_flips_and_error_positions.svg"
    p5.write_text("\n".join(svg), encoding="utf8")
    saved.append(p5.relative_to(ROOT).as_posix())
    return saved


# ---------------------------------------------------------------------------
# Styled Multi-Sheet Excel Comparison Workbook
# ---------------------------------------------------------------------------


def _style_sheet(ws: Any, header_row: int = 1, freeze: str = "A2") -> None:
    hdr_fill = PatternFill("solid", fgColor="1E3A5F")
    hdr_font = Font(name="Calibri", size=11, bold=True, color="FFFFFF")
    body_font = Font(name="Calibri", size=10.5, color="0F172A")
    zebra_fill = PatternFill("solid", fgColor="F8FAFC")
    thin = Side(style="thin", color="CBD5E1")
    border = Border(left=thin, right=thin, top=thin, bottom=thin)

    for cell in ws[header_row]:
        cell.fill = hdr_fill
        cell.font = hdr_font
        cell.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)
        cell.border = border
    ws.row_dimensions[header_row].height = 28

    for r_idx in range(header_row + 1, ws.max_row + 1):
        for cell in ws[r_idx]:
            if cell.font.bold is not True:
                cell.font = body_font
            if r_idx % 2 == 0 and cell.fill.fill_type is None:
                cell.fill = zebra_fill
            cell.border = border
            if isinstance(cell.value, (int, float)):
                cell.alignment = Alignment(horizontal="right", vertical="center")
            else:
                cell.alignment = Alignment(horizontal="left", vertical="center")

    for col_idx in range(1, ws.max_column + 1):
        col_letter = get_column_letter(col_idx)
        max_len = 0
        for r_idx in range(header_row, min(ws.max_row + 1, header_row + 120)):
            val = ws.cell(row=r_idx, column=col_idx).value
            if val is not None:
                max_len = max(max_len, len(str(val)))
        ws.column_dimensions[col_letter].width = min(max(max_len + 3, 11), 44)
    ws.freeze_panes = freeze


def _append_slice_table(
    ws: Any, title: str, rows_data: list[tuple[str, str, dict[str, Any]]]
) -> int:
    start_row = ws.max_row + (2 if ws.max_row > 1 else 0)
    ws.cell(row=start_row, column=1, value=title).font = Font(
        name="Calibri", size=12, bold=True, color="1E3A5F"
    )
    hdr_row = start_row + 1
    headers = [
        "Tập",
        "Phân nhóm",
        "Số mẫu (n)",
        "Số token đích",
        "V1 EM (đếm)",
        "V1 EM (%)",
        "V2 EM (đếm)",
        "V2 EM (%)",
        "Delta EM (pp)",
        "95% CI Delta EM",
        "V1 Loss",
        "V2 Loss",
        "Delta Loss",
        "V1 PPL",
        "V2 PPL",
        "V1 TokAcc (%)",
        "V2 TokAcc (%)",
        "Delta TokAcc (pp)",
        "V1→V2 Đạt (+)",
        "V1→V2 Trượt (−)",
        "Ròng (+/-)",
    ]
    for c_idx, h in enumerate(headers, 1):
        ws.cell(row=hdr_row, column=c_idx, value=h)

    pos_fill = PatternFill("solid", fgColor="DCFCE7")
    neg_fill = PatternFill("solid", fgColor="FEE2E2")
    for split_lbl, name, s in rows_data:
        r_idx = ws.max_row + 1
        lo, hi = s["ci95_delta_pen_em_pp"]
        vals = [
            split_lbl,
            name,
            s["n_rows"],
            s["target_tokens"],
            s["v1_pen_em_count"],
            round(s["v1_pen_em_pct"], 4),
            s["v2_pen_em_count"],
            round(s["v2_pen_em_pct"], 4),
            round(s["delta_pen_em_pp"], 4),
            f"[{lo:+.2f}, {hi:+.2f}]",
            round(s["v1_loss"], 6),
            round(s["v2_loss"], 6),
            round(s["delta_loss"], 6),
            round(s["v1_ppl"], 6),
            round(s["v2_ppl"], 6),
            round(s["v1_raw_tok_acc_pct"], 4),
            round(s["v2_raw_tok_acc_pct"], 4),
            round(s["delta_raw_tok_acc_pp"], 4),
            s["gain_v1_to_v2"],
            s["loss_v1_to_v2"],
            s["net_gain"],
        ]
        for c_idx, v in enumerate(vals, 1):
            cell = ws.cell(row=r_idx, column=c_idx, value=v)
            if c_idx == 9:
                cell.fill = pos_fill if v > 0 else (neg_fill if v < 0 else PatternFill())
                cell.number_format = "+0.00;-0.00;0.00"
            elif c_idx in (6, 8, 16, 17):
                cell.number_format = "0.00"
            elif c_idx == 18:
                cell.number_format = "+0.00;-0.00;0.00"
            elif c_idx in (11, 12, 14, 15):
                cell.number_format = "0.000000"
            elif c_idx == 13:
                cell.number_format = "+0.000000;-0.000000;0.000000"
            elif c_idx in (3, 4, 5, 7, 19, 20):
                cell.number_format = "#,##0"
            elif c_idx == 21:
                cell.number_format = "+#,##0;-#,##0;0"
    _style_sheet(ws, header_row=hdr_row, freeze=f"C{hdr_row + 1}")
    return hdr_row


def build_excel_workbook(
    summary: dict[str, Any],
    paired_by_split: dict[str, list[dict[str, Any]]],
    gen_by_split: dict[str, dict[str, list[dict[str, Any]]]],
) -> None:
    wb = Workbook()

    # Sheet 1: Tong_quan
    ws1 = wb.active
    ws1.title = "Tong_quan"
    ws1["A1"] = "ĐÁNH GIÁ NỘI BỘ HOLDOUT E02-v1 vs E02-v2 · e02-long-v1 (Validation & Test)"
    ws1["A1"].font = Font(name="Calibri", size=14, bold=True, color="1E3A5F")
    ws1["A2"] = (
        f"Run ID: {summary['run_id']} | Thời điểm tổng hợp: {summary['generated_at']} | "
        f"GPU: {summary['hardware']['device']} | Seed: 42 | Repetition Penalty: 1,1 | "
        "Lưu ý: Không chứa nội dung đề/nhãn/câu trả lời."
    )
    ws1["A2"].font = Font(name="Calibri", size=10, italic=True, color="475569")

    # Primary 4-row table (Version x Split)
    ws1["A4"] = "1. Bảng chốt 4 dòng (Phiên bản × Tập dữ liệu · 2.968 mẫu mỗi tập)"
    ws1["A4"].font = Font(name="Calibri", size=12, bold=True, color="1E3A5F")
    hdr = [
        "Phiên bản",
        "Tập dữ liệu",
        "Khớp trọn nhãn + EOS (penalty 1,1)",
        "Tỷ lệ EM (%)",
        "Khớp trước phạt lặp",
        "EM trước phạt (%)",
        "Cross-Entropy Loss",
        "Perplexity",
        "Token Accuracy Top-1 (%)",
        "EOS Accuracy (%)",
        "Tự sinh khớp (n=64)",
        "Tự sinh đúng '?' (n=64)",
        "Đồng thuận TF↔Gen (n=64)",
    ]
    for c, h in enumerate(hdr, 1):
        ws1.cell(row=5, column=c, value=h)

    for r_offset, (split, ver) in enumerate(
        [("validation", "v1"), ("validation", "v2"), ("test", "v1"), ("test", "v2")], 6
    ):
        sp = summary["splits"][split]
        m = sp["micro"]
        g = sp["generation"][ver]
        row_vals = [
            f"E02-{ver}",
            split.capitalize(),
            f"{m[f'{ver}_pen_em_count']:,} / {m['n_rows']:,}",
            round(m[f"{ver}_pen_em_pct"], 4),
            f"{m[f'{ver}_raw_em_count']:,} / {m['n_rows']:,}",
            round(m[f"{ver}_raw_em_pct"], 4),
            round(m[f"{ver}_loss"], 6),
            round(m[f"{ver}_ppl"], 6),
            round(m[f"{ver}_raw_tok_acc_pct"], 4),
            round(m[f"{ver}_pen_eos_pct"], 4),
            f"{g['gen_exact_match']}/64 ({g['gen_exact_match_pct']:.2f}%)",
            f"{g['gen_action_qmark_ok']}/64 ({g['gen_action_qmark_ok_pct']:.2f}%)",
            f"{g['tf_gen_agree']}/64 ({g['tf_gen_agree_pct']:.2f}%)",
        ]
        for c, val in enumerate(row_vals, 1):
            cell = ws1.cell(row=r_offset, column=c, value=val)
            if c in (4, 6, 9, 10):
                cell.number_format = "0.00"
            elif c in (7, 8):
                cell.number_format = "0.000000"
    _style_sheet(ws1, header_row=5, freeze="C6")

    # Delta table (Micro & Macro)
    ws1["A11"] = (
        "2. Hiệu số ghép cặp (Delta = V2 − V1 · Bootstrap phân tầng theo block, "
        "10.000 lượt, seed 42)"
    )
    ws1["A11"].font = Font(name="Calibri", size=12, bold=True, color="1E3A5F")
    d_hdr = [
        "Tập dữ liệu",
        "Kiểu tổng hợp",
        "Delta EM (pp)",
        "95% CI Delta EM (pp)",
        "Delta Loss",
        "95% CI Delta Loss",
        "Delta Perplexity",
        "95% CI Delta PPL",
        "Delta TokAcc (pp)",
        "95% CI Delta TokAcc",
        "V1 trượt→V2 đạt",
        "V1 đạt→V2 trượt",
        "Chênh ròng",
    ]
    for c, h in enumerate(d_hdr, 1):
        ws1.cell(row=12, column=c, value=h)
    r_cur = 13
    for split in SPLITS:
        modes = (
            ("micro", "Micro (2.968 mẫu)"),
            ("macro_domain_lang", "Macro (8 ô miền×ngôn ngữ)"),
        )
        for key, lbl in modes:
            s = summary["splits"][split][key]
            ci_em = s["ci95_delta_pen_em_pp"]
            ci_ls = s["ci95_delta_loss"]
            ci_pp = s["ci95_delta_ppl"]
            ci_ta = s["ci95_delta_raw_tok_acc_pp"]
            vals = [
                split.capitalize(),
                lbl,
                round(s["delta_pen_em_pp"], 4),
                f"[{ci_em[0]:+.2f}, {ci_em[1]:+.2f}]",
                round(s["delta_loss"], 6),
                f"[{ci_ls[0]:+.6f}, {ci_ls[1]:+.6f}]",
                round(s["delta_ppl"], 6),
                f"[{ci_pp[0]:+.6f}, {ci_pp[1]:+.6f}]",
                round(s["delta_raw_tok_acc_pp"], 4),
                f"[{ci_ta[0]:+.2f}, {ci_ta[1]:+.2f}]",
                s["gain_v1_to_v2"],
                s["loss_v1_to_v2"],
                s["net_gain"],
            ]
            for c, val in enumerate(vals, 1):
                cell = ws1.cell(row=r_cur, column=c, value=val)
                if c in (3, 9):
                    cell.number_format = "+0.00;-0.00;0.00"
                elif c in (5, 7):
                    cell.number_format = "+0.000000;-0.000000;0.000000"
            r_cur += 1
    _style_sheet(ws1, header_row=12, freeze="C6")

    # Small helper chart table at rows 19..21 for native openpyxl BarCharts
    ws1["A19"] = "Tập"
    ws1["B19"] = "E02-v1 EM (%)"
    ws1["C19"] = "E02-v2 EM (%)"
    ws1["E19"] = "Tập"
    ws1["F19"] = "E02-v1 Loss"
    ws1["G19"] = "E02-v2 Loss"
    for idx, split in enumerate(SPLITS, 20):
        m = summary["splits"][split]["micro"]
        ws1.cell(row=idx, column=1, value=split.capitalize())
        ws1.cell(row=idx, column=2, value=round(m["v1_pen_em_pct"], 2))
        ws1.cell(row=idx, column=3, value=round(m["v2_pen_em_pct"], 2))
        ws1.cell(row=idx, column=5, value=split.capitalize())
        ws1.cell(row=idx, column=6, value=round(m["v1_loss"], 6))
        ws1.cell(row=idx, column=7, value=round(m["v2_loss"], 6))

    c1 = BarChart()
    c1.type = "col"
    c1.title = "Exact Match toàn nhãn kèm EOS (%)"
    c1.y_axis.title = "%"
    c1.add_data(Reference(ws1, min_col=2, max_col=3, min_row=19, max_row=21), titles_from_data=True)
    c1.set_categories(Reference(ws1, min_col=1, min_row=20, max_row=21))
    c1.width = 14
    c1.height = 9
    ws1.add_chart(c1, "A23")

    c2 = BarChart()
    c2.type = "col"
    c2.title = "Cross-Entropy Loss (thấp hơn tốt hơn)"
    c2.y_axis.title = "Loss"
    c2.add_data(Reference(ws1, min_col=6, max_col=7, min_row=19, max_row=21), titles_from_data=True)
    c2.set_categories(Reference(ws1, min_col=5, min_row=20, max_row=21))
    c2.width = 14
    c2.height = 9
    ws1.add_chart(c2, "H23")

    # Sheet 2: Mien_va_Ngon_ngu
    ws2 = wb.create_sheet("Mien_va_Ngon_ngu")
    dom_rows = []
    for sp in SPLITS:
        for d in DOMAINS:
            dom_rows.append(
                (sp.capitalize(), DOMAIN_LABELS[d], summary["splits"][sp]["by_domain"][d])
            )
    hdr_dom = _append_slice_table(ws2, "1. So sánh theo Miền (Domain)", dom_rows)

    lang_rows = []
    for sp in SPLITS:
        for lg in LANGS:
            lang_rows.append(
                (sp.capitalize(), LANG_LABELS[lg], summary["splits"][sp]["by_lang"][lg])
            )
    _append_slice_table(ws2, "2. So sánh theo Ngôn ngữ (Language)", lang_rows)

    dl_rows = []
    for sp in SPLITS:
        for d in DOMAINS:
            for lg in LANGS:
                dl_rows.append(
                    (
                        sp.capitalize(),
                        f"{DOMAIN_LABELS[d]} · {lg}",
                        summary["splits"][sp]["by_domain_lang"][f"{d}__{lg}"],
                    )
                )
    _append_slice_table(ws2, "3. So sánh chi tiết Miền × Ngôn ngữ (8 ô)", dl_rows)

    chart_dom2 = BarChart()
    chart_dom2.type = "col"
    chart_dom2.title = "Exact Match (%) theo Miền · Test (V1 vs V2)"
    chart_dom2.y_axis.title = "%"
    test_start = hdr_dom + 5
    test_end = hdr_dom + 8
    chart_dom2.series.append(
        Series(Reference(ws2, min_col=6, min_row=test_start, max_row=test_end), title="E02-v1 (%)")
    )
    chart_dom2.series.append(
        Series(Reference(ws2, min_col=8, min_row=test_start, max_row=test_end), title="E02-v2 (%)")
    )
    chart_dom2.set_categories(Reference(ws2, min_col=2, min_row=test_start, max_row=test_end))
    chart_dom2.width = 16
    chart_dom2.height = 9
    ws2.add_chart(chart_dom2, "A42")

    # Sheet 3: Do_dai_va_Hanh_dong
    ws3 = wb.create_sheet("Do_dai_va_Hanh_dong")
    band_rows = []
    for sp in SPLITS:
        for b in BANDS:
            band_rows.append((sp.capitalize(), BAND_LABELS[b], summary["splits"][sp]["by_band"][b]))
    hdr_band = _append_slice_table(ws3, "1. So sánh theo Độ dài Prompt (Band)", band_rows)

    act_rows = []
    for sp in SPLITS:
        for a in ACTIONS:
            act_rows.append(
                (sp.capitalize(), ACTION_LABELS[a], summary["splits"][sp]["by_action"][a])
            )
    _append_slice_table(ws3, "2. So sánh theo Loại hành động (Action)", act_rows)

    ba_rows = []
    for sp in SPLITS:
        for b in BANDS:
            for a in ACTIONS:
                ba_rows.append(
                    (
                        sp.capitalize(),
                        f"{BAND_LABELS[b]} · {ACTION_LABELS[a]}",
                        summary["splits"][sp]["by_band_action"][f"{b}__{a}"],
                    )
                )
    _append_slice_table(ws3, "3. Độ dài Prompt × Loại hành động", ba_rows)

    da_rows = []
    for sp in SPLITS:
        for d in DOMAINS:
            for a in ACTIONS:
                da_rows.append(
                    (
                        sp.capitalize(),
                        f"{DOMAIN_LABELS[d]} · {ACTION_LABELS[a]}",
                        summary["splits"][sp]["by_domain_action"][f"{d}__{a}"],
                    )
                )
    _append_slice_table(ws3, "4. Miền × Loại hành động", da_rows)

    chart_band = BarChart()
    chart_band.type = "col"
    chart_band.title = "Exact Match (%) theo Độ dài Prompt · Test (V1 vs V2)"
    chart_band.y_axis.title = "%"
    b_start = hdr_band + 5
    b_end = hdr_band + 8
    chart_band.series.append(
        Series(Reference(ws3, min_col=6, min_row=b_start, max_row=b_end), title="E02-v1 (%)")
    )
    chart_band.series.append(
        Series(Reference(ws3, min_col=8, min_row=b_start, max_row=b_end), title="E02-v2 (%)")
    )
    chart_band.set_categories(Reference(ws3, min_col=2, min_row=b_start, max_row=b_end))
    chart_band.width = 16
    chart_band.height = 9
    ws3.add_chart(chart_band, "A60")

    # Sheet 4: Tu_sinh_256
    ws4 = wb.create_sheet("Tu_sinh_256")
    ws4["A1"] = (
        "Tổng hợp kiểm tự sinh độc lập (Transformers generate · "
        "n=64/tập · 256 lượt · không lưu văn bản)"
    )
    ws4["A1"].font = Font(name="Calibri", size=12, bold=True, color="1E3A5F")
    g_hdr = [
        "Tập",
        "Phiên bản",
        "n",
        "Khớp token+EOS",
        "EM (%)",
        "Khớp chuỗi chuẩn hóa",
        "Dừng EOS",
        "Đúng EOS 151645",
        "Hành động '?' đúng",
        "Clarify '?' (/32)",
        "Rewrite không '?' (/32)",
        "Ngôn ngữ dấu đúng",
        "Đồng thuận TF",
        "TF=1,Gen=1",
        "TF=1,Gen=0",
        "TF=0,Gen=1",
        "TF=0,Gen=0",
        "TB tiền tố chung (tok)",
    ]
    for c, h in enumerate(g_hdr, 1):
        ws4.cell(row=2, column=c, value=h)
    r_idx = 3
    for sp in SPLITS:
        for ver in MODELS:
            g = summary["splits"][sp]["generation"][ver]
            cf = g["tf_gen_confusion"]
            vals = [
                sp.capitalize(),
                f"E02-{ver}",
                g["n"],
                g["gen_exact_match"],
                g["gen_exact_match_pct"],
                g["gen_norm_exact_match"],
                g["gen_stop_eos"],
                g["gen_eos_match"],
                g["gen_action_qmark_ok"],
                g["clarify_qmark_ok"],
                g["rewrite_qmark_ok"],
                g["gen_lang_script_ok"],
                g["tf_gen_agree"],
                cf["tf1_gen1"],
                cf["tf1_gen0"],
                cf["tf0_gen1"],
                cf["tf0_gen0"],
                g["mean_common_prefix_tokens"],
            ]
            for c, val in enumerate(vals, 1):
                ws4.cell(row=r_idx, column=c, value=val)
            r_idx += 1
    _style_sheet(ws4, header_row=2, freeze="C3")

    # Detailed 256-row ID/metrics table below
    ws4.cell(
        row=9,
        column=1,
        value="Chi tiết 256 lượt tự sinh (chỉ ID và chỉ số, không có văn bản)",
    ).font = Font(name="Calibri", size=11.5, bold=True, color="1E3A5F")
    det_hdr = [
        "Tập",
        "Bản",
        "row_idx",
        "group_id",
        "domain",
        "band",
        "action",
        "lang",
        "prefix_tok",
        "target_tok",
        "gen_tok_eos",
        "stop_reason",
        "gen_em",
        "gen_norm_em",
        "common_prefix",
        "qmark_ok",
        "lang_ok",
        "tf_em",
        "tf_gen_agree",
    ]
    for c, h in enumerate(det_hdr, 1):
        ws4.cell(row=10, column=c, value=h)
    r_idx = 11
    for sp in SPLITS:
        for ver in MODELS:
            for row in gen_by_split[sp][ver]:
                vals = [
                    sp,
                    ver,
                    row["row_idx"],
                    row["group_id"],
                    row["domain"],
                    row["band"],
                    row["action"],
                    row["lang"],
                    row["prefix_tokens"],
                    row["target_tokens"],
                    row["gen_tokens_with_eos"],
                    row["stop_reason"],
                    row["gen_exact_match"],
                    row["gen_norm_exact_match"],
                    row["common_prefix_tokens"],
                    row["gen_action_qmark_ok"],
                    row["gen_lang_script_ok"],
                    row["tf_pen_exact_match"],
                    row["tf_gen_agree"],
                ]
                for c, val in enumerate(vals, 1):
                    ws4.cell(row=r_idx, column=c, value=val)
                r_idx += 1
    _style_sheet(ws4, header_row=10, freeze="E11")

    # Sheet 5: Phan_tich_Loi
    ws5 = wb.create_sheet("Phan_tich_Loi")
    ws5["A1"] = "Phân tích vị trí sai đầu tiên, tác động phạt lặp 1,1 và tính nhất quán cặp VI–EN"
    ws5["A1"].font = Font(name="Calibri", size=12, bold=True, color="1E3A5F")
    e_hdr = [
        "Tập",
        "Bản",
        "Khớp toàn nhãn",
        "Sai Token 0",
        "Sai Token 1–5",
        "Sai Token 6–20",
        "Sai Token 21+",
        "Chỉ sai EOS",
        "Raw đạt → Pen trượt",
        "Raw trượt → Pen đạt",
        "Cặp cả 2 đạt",
        "Chỉ VI đạt",
        "Chỉ EN đạt",
        "Cặp cả 2 trượt",
    ]
    for c, h in enumerate(e_hdr, 1):
        ws5.cell(row=2, column=c, value=h)
    r_idx = 3
    for sp in SPLITS:
        for ver in MODELS:
            dg = summary["splits"][sp]["diagnostics"][ver]
            mb = dg["mismatch_buckets"]
            pe = dg["penalty_effect"]
            bp = dg["bilingual_pair_consistency"]
            vals = [
                sp.capitalize(),
                f"E02-{ver}",
                mb["exact_match"],
                mb["pos_0"],
                mb["pos_1_5"],
                mb["pos_6_20"],
                mb["pos_21_plus_non_eos"],
                mb["eos_only"],
                pe["raw_pass_pen_fail"],
                pe["raw_fail_pen_pass"],
                bp["both_pass"],
                bp["only_vi"],
                bp["only_en"],
                bp["neither"],
            ]
            for c, val in enumerate(vals, 1):
                ws5.cell(row=r_idx, column=c, value=val)
            r_idx += 1
    _style_sheet(ws5, header_row=2, freeze="C3")

    # Sheets 6 & 7: Paired per-row numeric details (no text!)
    for sp, title in (("validation", "Chi_tiet_Validation"), ("test", "Chi_tiet_Test")):
        ws = wb.create_sheet(title)
        hdr_p = [
            "row_idx",
            "group_id",
            "family_id",
            "block",
            "domain",
            "band",
            "action",
            "lang",
            "prefix_tok",
            "target_tok",
            "v1_pen_em",
            "v2_pen_em",
            "delta_em",
            "v1_loss_row",
            "v2_loss_row",
            "v1_raw_tok_acc",
            "v2_raw_tok_acc",
            "v1_first_mm",
            "v2_first_mm",
        ]
        ws.append(hdr_p)
        for r in paired_by_split[sp]:
            t = r["target_tokens"]
            ws.append(
                [
                    r["row_idx"],
                    r["group_id"],
                    r["family_id"],
                    r["block"],
                    r["domain"],
                    r["band"],
                    r["action"],
                    r["lang"],
                    r["prefix_tokens"],
                    t,
                    r["v1_pen_em"],
                    r["v2_pen_em"],
                    r["v2_pen_em"] - r["v1_pen_em"],
                    round(r["v1_nll"] / t, 6),
                    round(r["v2_nll"] / t, 6),
                    round(100.0 * r["v1_raw_tok"] / t, 2),
                    round(100.0 * r["v2_raw_tok"] / t, 2),
                    r["v1_pen_mismatch"],
                    r["v2_pen_mismatch"],
                ]
            )
        _style_sheet(ws, header_row=1, freeze="E2")

    # Sheet 8: Kiem_chung_Hash
    ws8 = wb.create_sheet("Kiem_chung_Hash")
    ws8.append(["Hạng mục", "Giá trị"])
    meta_rows = [
        ("Run ID", summary["run_id"]),
        ("Thời điểm tổng hợp", summary["generated_at"]),
        ("Test mở lần đầu", summary["status"]["test_opened_at"]),
        ("Model & Tokenizer Revision", summary["plan"]["model_revision"]),
        (
            "Precision & Attention",
            f"{summary['plan']['precision']} | {summary['plan']['attention']}",
        ),
        ("Seed", summary["plan"]["seed"]),
        ("Repetition Penalty", summary["plan"]["repetition_penalty"]),
        ("GPU", summary["hardware"]["device"]),
        ("Driver & GPU Info", summary["hardware"]["gpu_query"]),
        ("Split Manifest SHA-256", summary["plan"]["split_manifest_sha256"]),
        ("Validation JSONL SHA-256", summary["plan"]["split_file_sha256"]["validation.jsonl"]),
        ("Test JSONL SHA-256", summary["plan"]["split_file_sha256"]["test.jsonl"]),
        ("V1 Adapter SHA-256", summary["plan"]["adapters"]["v1"]["adapter_model_sha256"]),
        ("V2 Adapter SHA-256", summary["plan"]["adapters"]["v2"]["adapter_model_sha256"]),
        (
            "Trùng chính xác chuẩn hóa (Validation vs Train gốc / Remedial)",
            json.dumps(
                summary["plan"]["split_stats"]["validation"]["overlaps"], ensure_ascii=False
            ),
        ),
        (
            "Trùng chính xác chuẩn hóa (Test vs Train gốc / Remedial)",
            json.dumps(summary["plan"]["split_stats"]["test"]["overlaps"], ensure_ascii=False),
        ),
    ]
    for k, v in summary["plan"]["code_and_config_sha256"].items():
        meta_rows.append((f"SHA-256 {k}", v))
    for _k, st in summary["status"]["stages"].items():
        meta_rows.append((f"CSV {st['file']} SHA-256 ({st['rows']} dòng)", st["sha256"]))
    for row in meta_rows:
        ws8.append(list(row))
    _style_sheet(ws8, header_row=1, freeze="A2")
    ws8.column_dimensions["A"].width = 48
    ws8.column_dimensions["B"].width = 76

    tmp_xlsx = EXCEL_PATH.with_suffix(".xlsx.tmp")
    wb.save(tmp_xlsx)
    tmp_xlsx.replace(EXCEL_PATH)


def write_summary_csvs(summary: dict[str, Any]) -> list[str]:
    written = []
    # Paired slice summary CSV
    p_path = RUN_DIR / "paired_summary.csv"
    fields = [
        "split",
        "group_type",
        "group_value",
        "n_rows",
        "n_pairs",
        "n_blocks",
        "target_tokens",
        "v1_pen_em_count",
        "v1_pen_em_pct",
        "v2_pen_em_count",
        "v2_pen_em_pct",
        "delta_pen_em_pp",
        "ci95_em_lo",
        "ci95_em_hi",
        "v1_raw_em_count",
        "v1_raw_em_pct",
        "v2_raw_em_count",
        "v2_raw_em_pct",
        "v1_loss",
        "v2_loss",
        "delta_loss",
        "ci95_loss_lo",
        "ci95_loss_hi",
        "v1_ppl",
        "v2_ppl",
        "delta_ppl",
        "v1_raw_tok_acc_pct",
        "v2_raw_tok_acc_pct",
        "delta_raw_tok_acc_pp",
        "ci95_tok_lo",
        "ci95_tok_hi",
        "v1_pen_eos_pct",
        "v2_pen_eos_pct",
        "both_pass",
        "both_fail",
        "gain_v1_to_v2",
        "loss_v1_to_v2",
        "net_gain",
    ]
    with p_path.open("w", encoding="utf8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=fields)
        w.writeheader()
        for sp in SPLITS:
            for s in summary["splits"][sp]["all_slices"]:
                w.writerow(
                    dict(
                        split=sp,
                        group_type=s["group_type"],
                        group_value=s["group_value"],
                        n_rows=s["n_rows"],
                        n_pairs=s["n_pairs"],
                        n_blocks=s["n_blocks"],
                        target_tokens=s["target_tokens"],
                        v1_pen_em_count=s["v1_pen_em_count"],
                        v1_pen_em_pct=round(s["v1_pen_em_pct"], 4),
                        v2_pen_em_count=s["v2_pen_em_count"],
                        v2_pen_em_pct=round(s["v2_pen_em_pct"], 4),
                        delta_pen_em_pp=round(s["delta_pen_em_pp"], 4),
                        ci95_em_lo=round(s["ci95_delta_pen_em_pp"][0], 4),
                        ci95_em_hi=round(s["ci95_delta_pen_em_pp"][1], 4),
                        v1_raw_em_count=s["v1_raw_em_count"],
                        v1_raw_em_pct=round(s["v1_raw_em_pct"], 4),
                        v2_raw_em_count=s["v2_raw_em_count"],
                        v2_raw_em_pct=round(s["v2_raw_em_pct"], 4),
                        v1_loss=round(s["v1_loss"], 6),
                        v2_loss=round(s["v2_loss"], 6),
                        delta_loss=round(s["delta_loss"], 6),
                        ci95_loss_lo=round(s["ci95_delta_loss"][0], 6),
                        ci95_loss_hi=round(s["ci95_delta_loss"][1], 6),
                        v1_ppl=round(s["v1_ppl"], 6),
                        v2_ppl=round(s["v2_ppl"], 6),
                        delta_ppl=round(s["delta_ppl"], 6),
                        v1_raw_tok_acc_pct=round(s["v1_raw_tok_acc_pct"], 4),
                        v2_raw_tok_acc_pct=round(s["v2_raw_tok_acc_pct"], 4),
                        delta_raw_tok_acc_pp=round(s["delta_raw_tok_acc_pp"], 4),
                        ci95_tok_lo=round(s["ci95_delta_raw_tok_acc_pp"][0], 4),
                        ci95_tok_hi=round(s["ci95_delta_raw_tok_acc_pp"][1], 4),
                        v1_pen_eos_pct=round(s["v1_pen_eos_pct"], 4),
                        v2_pen_eos_pct=round(s["v2_pen_eos_pct"], 4),
                        both_pass=s["both_pass"],
                        both_fail=s["both_fail"],
                        gain_v1_to_v2=s["gain_v1_to_v2"],
                        loss_v1_to_v2=s["loss_v1_to_v2"],
                        net_gain=s["net_gain"],
                    )
                )
    written.append(p_path.relative_to(ROOT).as_posix())

    # Generation summary CSV
    g_path = RUN_DIR / "generation_summary.csv"
    g_fields = [
        "split",
        "model",
        "n",
        "gen_exact_match",
        "gen_exact_match_pct",
        "gen_text_exact_match",
        "gen_norm_exact_match",
        "gen_stop_eos",
        "gen_eos_match",
        "gen_action_qmark_ok",
        "gen_action_qmark_ok_pct",
        "clarify_qmark_ok",
        "rewrite_qmark_ok",
        "gen_lang_script_ok",
        "tf_gen_agree",
        "tf_gen_agree_pct",
        "tf1_gen1",
        "tf1_gen0",
        "tf0_gen1",
        "tf0_gen0",
        "mean_common_prefix_tokens",
    ]
    with g_path.open("w", encoding="utf8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=g_fields)
        w.writeheader()
        for sp in SPLITS:
            for ver in MODELS:
                g = summary["splits"][sp]["generation"][ver]
                cf = g["tf_gen_confusion"]
                w.writerow(
                    dict(
                        split=sp,
                        model=ver,
                        n=g["n"],
                        gen_exact_match=g["gen_exact_match"],
                        gen_exact_match_pct=g["gen_exact_match_pct"],
                        gen_text_exact_match=g["gen_text_exact_match"],
                        gen_norm_exact_match=g["gen_norm_exact_match"],
                        gen_stop_eos=g["gen_stop_eos"],
                        gen_eos_match=g["gen_eos_match"],
                        gen_action_qmark_ok=g["gen_action_qmark_ok"],
                        gen_action_qmark_ok_pct=g["gen_action_qmark_ok_pct"],
                        clarify_qmark_ok=g["clarify_qmark_ok"],
                        rewrite_qmark_ok=g["rewrite_qmark_ok"],
                        gen_lang_script_ok=g["gen_lang_script_ok"],
                        tf_gen_agree=g["tf_gen_agree"],
                        tf_gen_agree_pct=g["tf_gen_agree_pct"],
                        tf1_gen1=cf["tf1_gen1"],
                        tf1_gen0=cf["tf1_gen0"],
                        tf0_gen1=cf["tf0_gen1"],
                        tf0_gen0=cf["tf0_gen0"],
                        mean_common_prefix_tokens=g["mean_common_prefix_tokens"],
                    )
                )
    written.append(g_path.relative_to(ROOT).as_posix())
    return written


def main() -> None:
    plan = json.loads((RUN_DIR / "plan.json").read_bytes())
    status = json.loads((RUN_DIR / "status.json").read_bytes())
    manifest = json.loads(SPLIT_MANIFEST.read_bytes())

    # Verify all 8 stage CSVs against status.json
    tf_raw: dict[str, dict[str, list[dict[str, Any]]]] = {sp: {} for sp in SPLITS}
    gen_raw: dict[str, dict[str, list[dict[str, Any]]]] = {sp: {} for sp in SPLITS}
    for sp in SPLITS:
        for ver in MODELS:
            for prefix, expected_n, dest in (
                ("tf", 2968, tf_raw),
                ("gen", 64, gen_raw),
            ):
                key = f"{prefix}_{sp}_{ver}"
                st = status["stages"][key]
                check(st["status"] == "completed", f"Incomplete stage: {key}")
                path = RUN_DIR / st["file"]
                check(sha(path) == st["sha256"], f"CSV SHA mismatch: {key}")
                rows = read_tf_csv(path) if prefix == "tf" else read_gen_csv(path)
                check(len(rows) == expected_n, f"Row count mismatch: {key}")
                dest[sp][ver] = rows

    paired_by_split: dict[str, list[dict[str, Any]]] = {}
    splits_summary: dict[str, Any] = {}
    for sp in SPLITS:
        paired = pair_tf_rows(tf_raw[sp]["v1"], tf_raw[sp]["v2"], sp)
        # Cross-check counts against manifest.json
        mc = manifest["counts"][sp]
        check(len(paired) == mc["samples"] == 2968, f"Sample count mismatch {sp}")
        check(len({r["group_id"] for r in paired}) == mc["pairs"], f"Pair count mismatch {sp}")
        check(len({r["block"] for r in paired}) == mc["blocks"], f"Block count mismatch {sp}")
        check(len({r["family_id"] for r in paired}) == mc["families"], f"Family mismatch {sp}")
        check(
            sum(r["target_tokens"] for r in paired)
            == plan["split_stats"][sp]["total_target_tokens"],
            f"Target token sum mismatch {sp}",
        )
        paired_by_split[sp] = paired
        splits_summary[sp] = analyze_split(
            paired=paired,
            gen_v1=gen_raw[sp]["v1"],
            gen_v2=gen_raw[sp]["v2"],
            selected_groups=plan["selected_generation_groups"][sp],
        )

    summary = dict(
        run_id=RUN_DIR.name,
        generated_at=now(),
        analyzer_sha256=sha(Path(__file__).resolve()),
        bootstrap=dict(
            draws=BOOTSTRAP_DRAWS,
            seed=BOOTSTRAP_SEED,
            unit="block (preserving VI-EN pairs)",
            stratified_by="domain (every block belongs to a single domain)",
        ),
        hardware=plan["hardware"],
        plan=plan,
        status=status,
        splits=splits_summary,
    )

    csv_files = write_summary_csvs(summary)
    chart_files = generate_charts(summary)
    build_excel_workbook(summary, paired_by_split, gen_raw)

    summary["artifacts"] = dict(
        csvs=csv_files,
        charts=chart_files,
        excel=EXCEL_PATH.relative_to(ROOT).as_posix(),
        excel_sha256=sha(EXCEL_PATH),
    )
    out_json = RUN_DIR / "summary.json"
    tmp_json = out_json.with_suffix(".json.tmp")
    tmp_json.write_text(
        json.dumps(summary, ensure_ascii=False, indent=2, allow_nan=False) + "\n",
        encoding="utf8",
    )
    tmp_json.replace(out_json)

    print("Analysis complete!", flush=True)
    for sp in SPLITS:
        m = splits_summary[sp]["micro"]
        g1 = splits_summary[sp]["generation"]["v1"]
        g2 = splits_summary[sp]["generation"]["v2"]
        print(
            f"  {sp.upper():10s} | V1 EM={m['v1_pen_em_count']}/2968 ({m['v1_pen_em_pct']:.2f}%) "
            f"Loss={m['v1_loss']:.6f} PPL={m['v1_ppl']:.6f} TokAcc={m['v1_raw_tok_acc_pct']:.2f}% "
            f"Gen={g1['gen_exact_match']}/64",
            flush=True,
        )
        print(
            f"  {sp.upper():10s} | V2 EM={m['v2_pen_em_count']}/2968 ({m['v2_pen_em_pct']:.2f}%) "
            f"Loss={m['v2_loss']:.6f} PPL={m['v2_ppl']:.6f} TokAcc={m['v2_raw_tok_acc_pct']:.2f}% "
            f"Gen={g2['gen_exact_match']}/64",
            flush=True,
        )
        ci = m["ci95_delta_pen_em_pp"]
        print(
            f"  {sp.upper():10s} | Delta(V2-V1) EM={m['delta_pen_em_pp']:+.2f} pp "
            f"[{ci[0]:+.2f}, {ci[1]:+.2f}] | Loss={m['delta_loss']:+.6f} | "
            f"Flips: +{m['gain_v1_to_v2']} / -{m['loss_v1_to_v2']} (net {m['net_gain']:+d})",
            flush=True,
        )
    print(
        f"Saved summary.json, {len(csv_files)} CSVs, {len(chart_files)} SVG charts, and Excel.",
        flush=True,
    )


if __name__ == "__main__":
    main()
