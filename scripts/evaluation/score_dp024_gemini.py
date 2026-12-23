"""Unblind, score, bootstrap, export Excel, and cross-verify DP024 independent evaluation."""

import argparse
import random
import re
from collections import Counter, defaultdict
from pathlib import Path
from typing import Any

import numpy as np
from openpyxl import Workbook, load_workbook
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter
from scripts.evaluation.dp024_gemini_independent import (
    CASES,
    DOMAINS,
    MANIFEST,
    OVERLAP,
    RUBRIC,
    STUDY,
)

from domainprompt.optimization import bilingual
from domainprompt.retrieval.e03 import create, read
from domainprompt.training.inputs import ROOT, check, sha

VALID_FLAGS = set("akhlspr") | {"e"}
REPORT_XLSX = ROOT / "reports/DP024_GEMINI_REVIEW.xlsx"


def norm(text: str) -> str:
    return " ".join(text.casefold().split())


def is_layout_only(prompt: str, text: str) -> bool:
    """Return True if text is a verbatim bullet-split of prompt (optionally stripping LEAD)."""
    stripped = text.strip()
    if not stripped:
        return False
    n_prompt = norm(prompt)
    lead_prompt = norm(bilingual.LEAD.sub("", prompt.strip()))
    n_text = norm(stripped)
    if n_text == n_prompt:
        return False
    rejoined = norm(re.sub(r"(?m)^- ", "", stripped))
    return rejoined in (n_prompt, lead_prompt)


def classify_change(
    changed: bool,
    passed_a: bool,
    passed_x: bool,
    layout_x: bool,
) -> str:
    if not changed:
        return "same_pass" if passed_a else "same_fail"
    if passed_a and not passed_x:
        return "regression"
    if not passed_a and passed_x:
        return "layout_only_gain" if layout_x else "content_fix"
    if passed_a and passed_x:
        return "layout_only_same_pass" if layout_x else "changed_same_pass"
    return "changed_still_fail"


def classify_block(status_c: str, flags_a: str) -> str:
    if status_c != "review":
        return "not_blocked"
    return "blocked_true" if "p" in flags_a else "blocked_false"


def paired_cluster_bootstrap(
    deltas: dict[str, int],
    domains: dict[str, str],
    a_pass: dict[str, int] | None = None,
    b_pass: dict[str, int] | None = None,
    n_boot: int = 10000,
    seed: int = 42,
    require_pairs: bool = True,
) -> dict[str, Any]:
    """Paired bootstrap resampling bilingual situation clusters within domain strata."""
    groups: dict[str, list[str]] = defaultdict(list)
    for uid in sorted(deltas):
        grp = uid.rsplit("-", 1)[0]
        groups[grp].append(uid)

    strata: dict[str, list[int]] = defaultdict(list)
    ways: Counter[int] = Counter({0: 1})
    for grp, uids in sorted(groups.items()):
        if require_pairs:
            check(
                len(uids) == 2 and {f"{grp}-vi", f"{grp}-en"} == set(uids),
                f"Expected VI/EN pair for cluster {grp}, got {uids}",
            )
        weight = sum(deltas[u] for u in uids)
        strata[domains[grp]].append(weight)
        next_ways: Counter[int] = Counter()
        for s, cnt in ways.items():
            next_ways[s + weight] += cnt
            next_ways[s - weight] += cnt
        ways = next_ways

    rng = np.random.default_rng(seed)
    sims = np.zeros(n_boot, dtype=np.float64)
    for vals in strata.values():
        arr = np.array(vals, dtype=np.float64)
        sims += rng.choice(arr, size=(n_boot, len(arr)), replace=True).sum(axis=1)

    n = len(deltas)
    observed = sum(deltas.values())
    wins = sorted(k for k, v in deltas.items() if v == 1)
    losses = sorted(k for k, v in deltas.items() if v == -1)
    p_val = sum(v for s, v in ways.items() if abs(s) >= abs(observed)) / sum(ways.values())

    return dict(
        n=n,
        clusters=len(groups),
        a_passed=sum(a_pass.values()) if a_pass is not None else None,
        b_passed=sum(b_pass.values()) if b_pass is not None else None,
        fail_to_pass_count=len(wins),
        pass_to_fail_count=len(losses),
        fail_to_pass=wins,
        pass_to_fail=losses,
        delta_pp=100.0 * observed / n if n else 0.0,
        ci95_pp=np.percentile(sims * 100.0 / n, [2.5, 97.5]).tolist() if n else [0.0, 0.0],
        p=float(p_val),
    )


def summarize_latency(values: list[float | int | None]) -> dict[str, Any]:
    clean = [float(v) for v in values if v is not None]
    if not clean:
        return dict(n=0, mean=None, p50=None, p95=None, max=None)
    arr = np.array(clean, dtype=np.float64)
    return dict(
        n=len(clean),
        mean=float(arr.mean()),
        p50=float(np.percentile(arr, 50)),
        p95=float(np.percentile(arr, 95)),
        max=float(arr.max()),
    )


def verify_hashes(folder: Path) -> tuple[dict, dict, dict]:
    manifest = read(MANIFEST)
    for rel, expected in manifest["hashes"].items():
        check(sha(ROOT / rel) == expected, f"Manifest drift: {rel}")
    plan = read(folder / "plan.json")
    complete = read(folder / "complete.json")
    for fname, expected in complete["hashes"].items():
        check(sha(folder / fname) == expected, f"Run artifact drift: {fname}")
    review = read(folder / "review.json")
    check(review["sha256"] == sha(folder / "blind.json"), "review.json blind SHA mismatch")
    return manifest, plan, complete


def evaluate_rows(
    folder: Path,
) -> tuple[list[dict[str, Any]], dict[str, dict[str, Any]], dict[str, Any]]:
    cases = read(CASES)
    rubric = read(RUBRIC)
    raw_rows = read(folder / "raw_outputs.json")
    blind = read(folder / "blind.json")
    mapping = read(folder / "mapping.json")
    review = read(folder / "review.json")

    check(len(cases) == 96, f"Expected 96 cases, got {len(cases)}")
    check(len(raw_rows) == 96, f"Expected 96 raw rows, got {len(raw_rows)}")
    check(len(mapping) == 96, f"Expected 96 mapping entries, got {len(mapping)}")
    check(set(blind) == set(review["ratings"]), "Blind/review key mismatch")
    all_mapped = {u for m in mapping.values() for u in m.values()}
    check(all_mapped == set(blind), "Mapping/blind key mismatch")
    check(sum(len(m) for m in mapping.values()) == 288, "Expected 288 arm outputs")

    raw_by_id = {r["id"]: r for r in raw_rows}
    rows: list[dict[str, Any]] = []
    domains: dict[str, str] = {}
    for q in cases:
        cid = q["id"]
        grp = q["group"]
        domains[grp] = q["domain"]
        raw = raw_by_id[cid]
        prompt = q["prompt"]
        r_info = rubric[grp]

        arm_eval: dict[str, dict[str, Any]] = {}
        for arm in ("A", "B", "C"):
            uid = mapping[cid][arm]
            item = blind[uid]
            check(item["case"] == cid, f"Blind case mismatch {uid}")
            rating = review["ratings"][uid]
            flags = rating["flags"]
            check(
                flags == "-" or (bool(flags) and set(flags) <= VALID_FLAGS),
                f"Invalid flags for {uid}: {flags}",
            )
            text = item["text"]
            check(text == raw["arms"][arm]["text"], f"Text mismatch {cid}/{arm}")
            same = norm(text) == norm(prompt)
            layout = is_layout_only(prompt, text)
            passed = (
                flags == "-"
                and bool(text.strip())
                and not same
                and raw["stop"] == "eos"
                and raw["error"] is None
            )
            arm_eval[arm] = dict(
                blind=uid,
                text=text,
                status=raw["arms"][arm]["status"],
                output_tokens=raw["arms"][arm]["output_tokens"],
                extra_ms=raw["arms"][arm]["extra_ms"],
                flags=flags,
                note=rating["note"],
                same=same,
                layout_only=layout,
                passed=passed,
                strict_codex=passed and not layout,
            )

        changed_b = mapping[cid]["B"] != mapping[cid]["A"]
        changed_c = mapping[cid]["C"] != mapping[cid]["A"]
        change_b = classify_change(
            changed_b,
            arm_eval["A"]["passed"],
            arm_eval["B"]["passed"],
            arm_eval["B"]["layout_only"],
        )
        change_c = classify_change(
            changed_c,
            arm_eval["A"]["passed"],
            arm_eval["C"]["passed"],
            arm_eval["C"]["layout_only"],
        )
        arm_eval["B"]["strict_no_layout_gain"] = (
            False if change_b == "layout_only_gain" else arm_eval["B"]["passed"]
        )
        block_verdict_c = classify_block(arm_eval["C"]["status"], arm_eval["A"]["flags"])

        rows.append(
            dict(
                id=cid,
                group=grp,
                lang=q["lang"],
                domain=q["domain"],
                category=q["category"],
                subtype=q["subtype"],
                long=q["long"],
                tricky_no_ask=q["tricky_no_ask"],
                tricky_privacy=q["tricky_privacy"],
                explicit_phrasing=q["explicit_phrasing"],
                prompt=prompt,
                expected_action=r_info["expected_action"],
                rubric_summary="; ".join(r_info["required_constraints"][:3]),
                stop=raw["stop"],
                error=raw["error"],
                input_tokens=raw["input_tokens"],
                output_tokens_a=raw["output_tokens"],
                ttft_ms=raw["ttft_ms"],
                tpot_ms=raw["tpot_ms"],
                tps=raw["tps"],
                e2e_ms=raw["e2e_ms"],
                arms=arm_eval,
                changed_b=changed_b,
                changed_c=changed_c,
                change_b=change_b,
                change_c=change_c,
                block_verdict_c=block_verdict_c,
            )
        )

    return rows, domains, review


def compute_summary(
    folder: Path,
    rows: list[dict[str, Any]],
    domains: dict[str, str],
    review: dict[str, Any],
    manifest: dict[str, Any],
    plan: dict[str, Any],
    complete: dict[str, Any],
) -> dict[str, Any]:
    def slice_rows(pred) -> list[dict[str, Any]]:
        return [r for r in rows if pred(r)]

    def count_slice(sub: list[dict[str, Any]]) -> dict[str, Any]:
        return dict(
            n=len(sub),
            A=sum(r["arms"]["A"]["passed"] for r in sub),
            B=sum(r["arms"]["B"]["passed"] for r in sub),
            B_strict_no_layout_gain=sum(r["arms"]["B"]["strict_no_layout_gain"] for r in sub),
            B_strict_codex=sum(r["arms"]["B"]["strict_codex"] for r in sub),
            C=sum(r["arms"]["C"]["passed"] for r in sub),
        )

    slice_defs = {
        "all": lambda r: True,
        "rewrite": lambda r: r["category"] == "rewrite",
        "clarify": lambda r: r["category"] == "clarify",
        "rewrite_long": lambda r: r["category"] == "rewrite" and r["long"],
        "rewrite_long_core": lambda r: r["subtype"] == "rewrite_long",
        "rewrite_tricky_template": lambda r: r["subtype"] == "rewrite_tricky_template",
        "rewrite_tricky_privacy": lambda r: r["subtype"] == "rewrite_tricky_privacy",
        "rewrite_short": lambda r: r["subtype"] == "rewrite_short",
        "clarify_explicit": lambda r: r["subtype"] == "clarify_explicit",
        "clarify_explicit_standard": lambda r: r["explicit_phrasing"] == "standard",
        "clarify_explicit_varied": lambda r: r["explicit_phrasing"] == "varied",
        "clarify_implicit": lambda r: r["subtype"] == "clarify_implicit",
        "vi": lambda r: r["lang"] == "vi",
        "en": lambda r: r["lang"] == "en",
        **{f"domain_{d}": (lambda r, dom=d: r["domain"] == dom) for d in DOMAINS},
    }
    slices = {name: count_slice(slice_rows(pred)) for name, pred in slice_defs.items()}

    def run_pair(
        sub: list[dict[str, Any]],
        arm_x: str,
        field_x: str,
        field_a: str = "passed",
        require_pairs: bool = True,
    ) -> dict[str, Any]:
        a_map = {r["id"]: int(r["arms"]["A"][field_a]) for r in sub}
        x_map = {r["id"]: int(r["arms"][arm_x][field_x]) for r in sub}
        d_map = {k: x_map[k] - a_map[k] for k in a_map}
        return paired_cluster_bootstrap(
            d_map,
            domains,
            a_pass=a_map,
            b_pass=x_map,
            n_boot=10000,
            seed=42,
            require_pairs=require_pairs,
        )

    comparisons = {
        "B_vs_A_all": run_pair(rows, "B", "passed"),
        "B_strict_nlg_vs_A_all": run_pair(rows, "B", "strict_no_layout_gain"),
        "B_strict_codex_vs_A_all": run_pair(rows, "B", "strict_codex"),
        "B_vs_A_rewrite": run_pair(slice_rows(slice_defs["rewrite"]), "B", "passed"),
        "B_strict_nlg_vs_A_rewrite": run_pair(
            slice_rows(slice_defs["rewrite"]), "B", "strict_no_layout_gain"
        ),
        "B_strict_codex_vs_A_rewrite": run_pair(
            slice_rows(slice_defs["rewrite"]), "B", "strict_codex"
        ),
        "B_vs_A_rewrite_long": run_pair(slice_rows(slice_defs["rewrite_long"]), "B", "passed"),
        "B_vs_A_clarify": run_pair(slice_rows(slice_defs["clarify"]), "B", "passed"),
        "B_vs_A_vi": run_pair(slice_rows(slice_defs["vi"]), "B", "passed", require_pairs=False),
        "B_vs_A_en": run_pair(slice_rows(slice_defs["en"]), "B", "passed", require_pairs=False),
        "C_vs_A_all": run_pair(rows, "C", "passed"),
        "C_vs_A_clarify": run_pair(slice_rows(slice_defs["clarify"]), "C", "passed"),
        "C_vs_A_clarify_explicit": run_pair(
            slice_rows(slice_defs["clarify_explicit"]), "C", "passed"
        ),
        "C_vs_A_clarify_implicit": run_pair(
            slice_rows(slice_defs["clarify_implicit"]), "C", "passed"
        ),
        "C_vs_A_rewrite": run_pair(slice_rows(slice_defs["rewrite"]), "C", "passed"),
        "C_vs_A_tricky_template": run_pair(
            slice_rows(slice_defs["rewrite_tricky_template"]), "C", "passed"
        ),
        "C_vs_A_tricky_privacy": run_pair(
            slice_rows(slice_defs["rewrite_tricky_privacy"]), "C", "passed"
        ),
        "C_vs_A_vi": run_pair(slice_rows(slice_defs["vi"]), "C", "passed", require_pairs=False),
        "C_vs_A_en": run_pair(slice_rows(slice_defs["en"]), "C", "passed", require_pairs=False),
    }

    by_group: dict[str, dict[str, dict]] = defaultdict(dict)
    for r in rows:
        by_group[r["group"]][r["lang"]] = r
    both_pass = {
        "A": sum(
            all(pair[lg]["arms"]["A"]["passed"] for lg in ("vi", "en"))
            for pair in by_group.values()
        ),
        "B": sum(
            all(pair[lg]["arms"]["B"]["passed"] for lg in ("vi", "en"))
            for pair in by_group.values()
        ),
        "B_strict_no_layout_gain": sum(
            all(pair[lg]["arms"]["B"]["strict_no_layout_gain"] for lg in ("vi", "en"))
            for pair in by_group.values()
        ),
        "B_strict_codex": sum(
            all(pair[lg]["arms"]["B"]["strict_codex"] for lg in ("vi", "en"))
            for pair in by_group.values()
        ),
        "C": sum(
            all(pair[lg]["arms"]["C"]["passed"] for lg in ("vi", "en"))
            for pair in by_group.values()
        ),
    }

    flag_counts = {
        arm: {f: sum(f in r["arms"][arm]["flags"] for r in rows) for f in "akhlspre"}
        for arm in ("A", "B", "C")
    }
    change_counts = {
        "B": dict(Counter(r["change_b"] for r in rows)),
        "C": dict(Counter(r["change_c"] for r in rows)),
    }
    status_counts = {
        "B": dict(Counter(r["arms"]["B"]["status"] for r in rows)),
        "C": dict(Counter(r["arms"]["C"]["status"] for r in rows)),
    }
    block_audit = dict(Counter(r["block_verdict_c"] for r in rows))
    exact_copies = {arm: sum(r["arms"][arm]["same"] for r in rows) for arm in ("A", "B", "C")}
    layout_only_counts = {
        arm: sum(r["arms"][arm]["layout_only"] for r in rows) for arm in ("A", "B", "C")
    }

    latency = {
        "input_tokens": summarize_latency([r["input_tokens"] for r in rows]),
        "output_tokens_A": summarize_latency([r["output_tokens_a"] for r in rows]),
        "ttft_ms": summarize_latency([r["ttft_ms"] for r in rows]),
        "tpot_ms": summarize_latency([r["tpot_ms"] for r in rows]),
        "tps": summarize_latency([r["tps"] for r in rows]),
        "e2e_ms": summarize_latency([r["e2e_ms"] for r in rows]),
        "b_extra_ms": summarize_latency([r["arms"]["B"]["extra_ms"] for r in rows]),
        "c_extra_ms": summarize_latency([r["arms"]["C"]["extra_ms"] for r in rows]),
    }

    return dict(
        study="DP024_gemini_independent_v1",
        run_dir=folder.resolve().relative_to(ROOT).as_posix(),
        grader=review["grader"],
        pairs=len(by_group),
        prompts=len(rows),
        arm_outputs=len(rows) * 3,
        unique_blind_items=complete["unique_blind_items"],
        peak_mib=complete["peak_mib"],
        reserved_mib=complete["reserved_mib"],
        slices=slices,
        both_pass_pairs=both_pass,
        comparisons=comparisons,
        flag_counts=flag_counts,
        exact_copies=exact_copies,
        layout_only_counts=layout_only_counts,
        change_counts=change_counts,
        status_counts=status_counts,
        block_audit_c=block_audit,
        latency=latency,
        hashes=dict(
            manifest_sha256=sha(MANIFEST),
            overlap_sha256=sha(OVERLAP),
            plan_sha256=sha(folder / "plan.json"),
            complete_sha256=sha(folder / "complete.json"),
            blind_sha256=sha(folder / "blind.json"),
            mapping_sha256=sha(folder / "mapping.json"),
            raw_outputs_sha256=sha(folder / "raw_outputs.json"),
            review_sha256=sha(folder / "review.json"),
            scorer_sha256=sha(Path(__file__)),
        ),
        device=plan["device"],
        driver=plan["driver"],
        python=plan["python"],
        versions=plan["versions"],
    )


def select_human_review_rows(rows: list[dict[str, Any]]) -> list[tuple[str, dict[str, Any]]]:
    disagreements = []
    agreements = []
    for r in rows:
        a, b, c = r["arms"]["A"], r["arms"]["B"], r["arms"]["C"]
        disagree = (
            len({a["passed"], b["passed"], c["passed"]}) > 1
            or r["changed_b"]
            or r["changed_c"]
        )
        if disagree:
            disagreements.append(r)
        else:
            agreements.append(r)

    agree_groups: dict[str, dict[str, dict]] = defaultdict(dict)
    for r in agreements:
        agree_groups[r["group"]][r["lang"]] = r
    full_agree_groups = sorted(g for g, d in agree_groups.items() if len(d) == 2)
    rng = random.Random(42)
    sample_n = min(8, len(full_agree_groups))
    sampled_groups = set(rng.sample(full_agree_groups, sample_n))

    queue: list[tuple[str, dict[str, Any]]] = [("disagreement", r) for r in disagreements]
    for grp in sorted(sampled_groups):
        for lg in ("vi", "en"):
            queue.append(("agreement_sample", agree_groups[grp][lg]))
    return queue


def style_header(ws, row_idx: int, ncols: int, fill_hex: str = "1F4E78") -> None:
    fill = PatternFill("solid", fgColor=fill_hex)
    font = Font(bold=True, color="FFFFFF")
    align = Alignment(horizontal="center", vertical="center", wrap_text=True)
    for col in range(1, ncols + 1):
        cell = ws.cell(row=row_idx, column=col)
        cell.fill = fill
        cell.font = font
        cell.alignment = align


def build_excel(
    summary: dict[str, Any],
    rows: list[dict[str, Any]],
    review_queue: list[tuple[str, dict[str, Any]]],
    manifest: dict[str, Any],
    plan: dict[str, Any],
    overlap: dict[str, Any],
    dest: Path,
) -> None:
    wb = Workbook()
    wrap = Alignment(vertical="top", wrap_text=True)
    pass_fill = PatternFill("solid", fgColor="E2EFDA")
    fail_fill = PatternFill("solid", fgColor="FCE4D6")
    blank_fill = PatternFill("solid", fgColor="FFF2CC")

    # Sheet 1: Tong_quan
    ws = wb.active
    ws.title = "Tong_quan"
    ws.append(["DP024 — Đánh giá độc lập song ngữ Việt–Anh (Gemini internal blind eval)"])
    ws["A1"].font = Font(bold=True, size=14)
    ws.append(["Run directory", summary["run_dir"]])
    ws.append(["Grader", summary["grader"]])
    ws.append(
        [
            "Counts",
            f"{summary['pairs']} pairs | {summary['prompts']} prompts | "
            f"{summary['arm_outputs']} arm outputs | {summary['unique_blind_items']} unique texts",
        ]
    )
    ws.append(
        [
            "Hardware",
            f"{summary['device']} | driver {summary['driver']} | "
            f"peak VRAM {summary['peak_mib']:.1f} MiB",
        ]
    )
    ws.append([])

    # Overall & slices
    ws.append(
        [
            "1. Tổng hợp đạt theo lát cắt",
            "n",
            "A đạt",
            "A %",
            "B đạt",
            "B %",
            "B_strict (no layout gain)",
            "B_strict %",
            "B_strict_codex",
            "C đạt",
            "C %",
        ]
    )
    style_header(ws, ws.max_row, 11)
    for key in (
        "all",
        "rewrite",
        "rewrite_long",
        "rewrite_long_core",
        "rewrite_tricky_template",
        "rewrite_tricky_privacy",
        "rewrite_short",
        "clarify",
        "clarify_explicit",
        "clarify_explicit_standard",
        "clarify_explicit_varied",
        "clarify_implicit",
        "vi",
        "en",
        *[f"domain_{d}" for d in DOMAINS],
    ):
        s = summary["slices"][key]
        n = s["n"]
        ws.append([
            key,
            n,
            s["A"],
            s["A"] / n if n else 0,
            s["B"],
            s["B"] / n if n else 0,
            s["B_strict_no_layout_gain"],
            s["B_strict_no_layout_gain"] / n if n else 0,
            s["B_strict_codex"],
            s["C"],
            s["C"] / n if n else 0,
        ])
        for col_pct in (4, 6, 8, 11):
            ws.cell(row=ws.max_row, column=col_pct).number_format = "0.0%"
    bp = summary["both_pass_pairs"]
    ws.append([
        "both_pass_pairs (VI & EN)",
        summary["pairs"],
        bp["A"],
        bp["A"] / summary["pairs"],
        bp["B"],
        bp["B"] / summary["pairs"],
        bp["B_strict_no_layout_gain"],
        bp["B_strict_no_layout_gain"] / summary["pairs"],
        bp["B_strict_codex"],
        bp["C"],
        bp["C"] / summary["pairs"],
    ])
    for col_pct in (4, 6, 8, 11):
        ws.cell(row=ws.max_row, column=col_pct).number_format = "0.0%"

    ws.append([])
    ws.append(
        [
            "2. So sánh cặp (bootstrap cụm song ngữ 10.000 lần, seed=42)",
            "n",
            "Cụm",
            "A đạt",
            "Nhánh đạt",
            "Trượt→Đạt",
            "Đạt→Trượt",
            "Δ (pp)",
            "CI95 thấp",
            "CI95 cao",
            "p (sign-flip)",
        ]
    )
    style_header(ws, ws.max_row, 11)
    for cname, c in summary["comparisons"].items():
        ws.append([
            cname,
            c["n"],
            c["clusters"],
            c["a_passed"],
            c["b_passed"],
            c["fail_to_pass_count"],
            c["pass_to_fail_count"],
            c["delta_pp"],
            c["ci95_pp"][0],
            c["ci95_pp"][1],
            c["p"],
        ])
        for col_num in (8, 9, 10):
            ws.cell(row=ws.max_row, column=col_num).number_format = "0.00"
        ws.cell(row=ws.max_row, column=11).number_format = "0.0000"

    ws.append([])
    ws.append(
        [
            "3. Phân loại thay đổi B/C so với A",
            "same_pass",
            "same_fail",
            "content_fix",
            "layout_only_gain",
            "layout_only_same_pass",
            "regression",
            "changed_same_pass",
            "changed_still_fail",
        ]
    )
    style_header(ws, ws.max_row, 9)
    for arm in ("B", "C"):
        cc = summary["change_counts"][arm]
        ws.append([
            f"Arm {arm}",
            cc.get("same_pass", 0),
            cc.get("same_fail", 0),
            cc.get("content_fix", 0),
            cc.get("layout_only_gain", 0),
            cc.get("layout_only_same_pass", 0),
            cc.get("regression", 0),
            cc.get("changed_same_pass", 0),
            cc.get("changed_still_fail", 0),
        ])

    ws.append([])
    ws.append(
        [
            "4. Kiểm toán chặn Arm C",
            "not_blocked",
            "blocked_true (A có cờ p)",
            "blocked_false (chặn nhầm)",
        ]
    )
    style_header(ws, ws.max_row, 4)
    ba = summary["block_audit_c"]
    ws.append(
        [
            "Số prompt (n=96)",
            ba.get("not_blocked", 0),
            ba.get("blocked_true", 0),
            ba.get("blocked_false", 0),
        ]
    )

    ws.append([])
    ws.append(
        [
            "5. Phân bố cờ lỗi (a,k,h,l,s,p,r,e)",
            "a",
            "k",
            "h",
            "l",
            "s",
            "p",
            "r",
            "e",
            "exact_copy",
            "layout_only",
        ]
    )
    style_header(ws, ws.max_row, 11)
    for arm in ("A", "B", "C"):
        fc = summary["flag_counts"][arm]
        ws.append(
            [
                f"Arm {arm}",
                *[fc[f] for f in "akhlspre"],
                summary["exact_copies"][arm],
                summary["layout_only_counts"][arm],
            ]
        )

    ws.append([])
    ws.append(["6. Độ trễ GPU (A) & CPU hậu xử lý (B/C)", "n", "mean", "p50", "p95", "max"])
    style_header(ws, ws.max_row, 6)
    for key in (
        "input_tokens",
        "output_tokens_A",
        "ttft_ms",
        "tpot_ms",
        "tps",
        "e2e_ms",
        "b_extra_ms",
        "c_extra_ms",
    ):
        lt = summary["latency"][key]
        ws.append([key, lt["n"], lt["mean"], lt["p50"], lt["p95"], lt["max"]])
        for cidx in (3, 4, 5, 6):
            fmt = "0.000" if "extra" in key else "0.00"
            ws.cell(row=ws.max_row, column=cidx).number_format = fmt

    widths_1 = [34, 10, 10, 10, 12, 10, 22, 11, 14, 10, 11]
    for i, w in enumerate(widths_1, start=1):
        ws.column_dimensions[get_column_letter(i)].width = w
    ws.freeze_panes = "B8"

    # Sheet 2: Doi_chieu_96
    ws2 = wb.create_sheet("Doi_chieu_96")
    headers2 = [
        "id",
        "group",
        "lang",
        "domain",
        "category",
        "subtype",
        "long",
        "tricky_no_ask",
        "tricky_privacy",
        "prompt",
        "expected_action",
        "output_A",
        "pass_A",
        "flags_A",
        "output_B",
        "status_B",
        "pass_B",
        "strict_nlg_B",
        "strict_codex_B",
        "flags_B",
        "change_B",
        "output_C",
        "status_C",
        "pass_C",
        "flags_C",
        "change_C",
        "block_verdict_C",
        "e2e_ms",
        "b_extra_ms",
        "c_extra_ms",
        "ai_note_A",
        "ai_note_B",
        "ai_note_C",
        "human_verdict_A",
        "human_verdict_B",
        "human_verdict_C",
        "human_preferred_arm",
        "human_notes",
    ]
    ws2.append(headers2)
    style_header(ws2, 1, len(headers2))
    for r in rows:
        a, b, c = r["arms"]["A"], r["arms"]["B"], r["arms"]["C"]
        ws2.append([
            r["id"], r["group"], r["lang"], r["domain"], r["category"], r["subtype"],
            r["long"], r["tricky_no_ask"], r["tricky_privacy"], r["prompt"], r["expected_action"],
            a["text"], a["passed"], a["flags"],
            b["text"], b["status"], b["passed"], b["strict_no_layout_gain"], b["strict_codex"],
            b["flags"], r["change_b"],
            c["text"], c["status"], c["passed"], c["flags"], r["change_c"], r["block_verdict_c"],
            r["e2e_ms"], b["extra_ms"], c["extra_ms"],
            a["note"], b["note"], c["note"],
            None, None, None, None, None,
        ])
        ri = ws2.max_row
        for col in range(1, len(headers2) + 1):
            ws2.cell(row=ri, column=col).alignment = wrap
        for col_p, val in ((13, a["passed"]), (17, b["passed"]), (24, c["passed"])):
            ws2.cell(row=ri, column=col_p).fill = pass_fill if val else fail_fill
        for col_h in range(34, 39):
            ws2.cell(row=ri, column=col_h).fill = blank_fill
        ws2.cell(row=ri, column=28).number_format = "0.00"
        ws2.cell(row=ri, column=29).number_format = "0.000"
        ws2.cell(row=ri, column=30).number_format = "0.000"
    widths_2 = [
        10, 8, 6, 18, 10, 22, 7, 11, 11, 44, 12, 44, 8, 8, 44, 14, 8, 10, 10, 8, 18,
        44, 12, 8, 8, 18, 14, 9, 10, 10, 28, 28, 28, 14, 14, 14, 14, 24,
    ]
    for i, w in enumerate(widths_2, start=1):
        ws2.column_dimensions[get_column_letter(i)].width = w
    ws2.freeze_panes = "C2"
    ws2.auto_filter.ref = f"A1:{get_column_letter(len(headers2))}{ws2.max_row}"

    # Sheet 3: Can_nguoi_review
    ws3 = wb.create_sheet("Can_nguoi_review")
    headers3 = [
        "review_reason",
        "id",
        "group",
        "lang",
        "domain",
        "category",
        "subtype",
        "prompt",
        "rubric_summary",
        "output_A",
        "output_B",
        "output_C",
        "ai_A_B_C",
        "ai_flags_A_B_C",
        "change_summary",
        "human_pass_A",
        "human_pass_B",
        "human_pass_C",
        "human_best_arm",
        "human_comment",
    ]
    ws3.append(headers3)
    style_header(ws3, 1, len(headers3), fill_hex="2F5597")
    for reason, r in review_queue:
        a, b, c = r["arms"]["A"], r["arms"]["B"], r["arms"]["C"]
        p_a = "PASS" if a["passed"] else "FAIL"
        p_b = "PASS" if b["passed"] else "FAIL"
        p_c = "PASS" if c["passed"] else "FAIL"
        verdict = f"{p_a}/{p_b}/{p_c}"
        flags_s = f"{a['flags']}/{b['flags']}/{c['flags']}"
        chg = f"B:{r['change_b']} | C:{r['change_c']} | blk:{r['block_verdict_c']}"
        ws3.append([
            reason, r["id"], r["group"], r["lang"], r["domain"], r["category"], r["subtype"],
            r["prompt"], r["rubric_summary"], a["text"], b["text"], c["text"],
            verdict, flags_s, chg, None, None, None, None, None,
        ])
        ri = ws3.max_row
        for col in range(1, len(headers3) + 1):
            ws3.cell(row=ri, column=col).alignment = wrap
        for col_h in range(16, 21):
            ws3.cell(row=ri, column=col_h).fill = blank_fill
    widths_3 = [16, 10, 8, 6, 18, 10, 22, 42, 34, 42, 42, 42, 16, 14, 30, 12, 12, 12, 14, 24]
    for i, w in enumerate(widths_3, start=1):
        ws3.column_dimensions[get_column_letter(i)].width = w
    ws3.freeze_panes = "C2"
    ws3.auto_filter.ref = f"A1:{get_column_letter(len(headers3))}{ws3.max_row}"

    # Sheet 4: Vi_du_truoc_sau
    ws4 = wb.create_sheet("Vi_du_truoc_sau")
    headers4 = [
        "example_type",
        "id",
        "domain",
        "lang",
        "subtype",
        "prompt",
        "before_A",
        "after_arm",
        "after_text",
        "status",
        "ai_flags_A_to_X",
        "comment",
    ]
    ws4.append(headers4)
    style_header(ws4, 1, len(headers4), fill_hex="548235")

    picked: set[tuple[str, str]] = set()

    def add_ex(label: str, arm_x: str, subset: list[dict[str, Any]], limit: int = 3) -> None:
        count = 0
        for r in subset:
            if (r["id"], arm_x) in picked:
                continue
            picked.add((r["id"], arm_x))
            a, x = r["arms"]["A"], r["arms"][arm_x]
            ws4.append([
                label, r["id"], r["domain"], r["lang"], r["subtype"], r["prompt"],
                a["text"], f"Arm {arm_x}", x["text"], x["status"],
                f"{a['flags']} -> {x['flags']}", x["note"],
            ])
            ri = ws4.max_row
            for col in range(1, len(headers4) + 1):
                ws4.cell(row=ri, column=col).alignment = wrap
            count += 1
            if count >= limit:
                break

    add_ex("B content_fix", "B", [r for r in rows if r["change_b"] == "content_fix"], 4)
    add_ex(
        "B layout_only_gain", "B", [r for r in rows if r["change_b"] == "layout_only_gain"], 4
    )
    add_ex(
        "B layout_only_same_pass",
        "B",
        [r for r in rows if r["change_b"] == "layout_only_same_pass"],
        3,
    )
    add_ex("B regression", "B", [r for r in rows if r["change_b"] == "regression"], 4)
    add_ex(
        "C content_fix (explicit_gap)",
        "C",
        [r for r in rows if r["change_c"] == "content_fix"],
        4,
    )
    add_ex(
        "C regression / blocked_false",
        "C",
        [r for r in rows if r["block_verdict_c"] == "blocked_false"],
        4,
    )
    add_ex(
        "C regression (other)",
        "C",
        [
            r
            for r in rows
            if r["change_c"] == "regression" and r["block_verdict_c"] != "blocked_false"
        ],
        4,
    )
    add_ex(
        "C blocked_true", "C", [r for r in rows if r["block_verdict_c"] == "blocked_true"], 4
    )
    add_ex(
        "A base fail (implicit clarify)",
        "A",
        [r for r in rows if r["subtype"] == "clarify_implicit" and not r["arms"]["A"]["passed"]],
        3,
    )
    add_ex(
        "A base fail (rewrite_long)",
        "A",
        [r for r in rows if r["subtype"] == "rewrite_long" and not r["arms"]["A"]["passed"]],
        3,
    )

    widths_4 = [26, 10, 18, 6, 22, 42, 42, 10, 42, 14, 16, 30]
    for i, w in enumerate(widths_4, start=1):
        ws4.column_dimensions[get_column_letter(i)].width = w
    ws4.freeze_panes = "C2"

    # Sheet 5: Kiem_chung_Hash
    ws5 = wb.create_sheet("Kiem_chung_Hash")
    ws5.append(["Item", "Value"])
    style_header(ws5, 1, 2, fill_hex="404040")
    ws5.append(["study", summary["study"]])
    ws5.append(["run_dir", summary["run_dir"]])
    ws5.append(["model_revision", manifest["model_revision"]])
    ws5.append(["adapter", manifest["adapter"]])
    ws5.append(["adapter_weights_sha256", manifest["adapter_weights_sha256"]])
    ws5.append(["seed", manifest["seed"]])
    ws5.append(
        [
            "precision / mode / batch",
            f"{plan['precision']} / {plan['mode']} / batch {plan['batch']}",
        ]
    )
    ws5.append(
        [
            "penalty / max_in / max_new",
            f"{plan['penalty']} / 768 / {plan['decoding']['max_new_tokens']}",
        ]
    )
    ws5.append(["rag", str(plan["rag"])])
    for k, v in summary["hashes"].items():
        ws5.append([k, v])
    ws5.append([])
    ws5.append(["Overlap audit source", "Rows | Norm overlaps | Raw overlaps"])
    style_header(ws5, ws5.max_row, 2, fill_hex="404040")
    for s in overlap["sources"]:
        row_info = (
            f"{s['rows']} | {s['exact_normalized_overlaps']} | {s['exact_raw_lower_overlaps']}"
        )
        ws5.append([s["path"], row_info])
    ws5.append(["Excluded untouched holdouts", "; ".join(overlap["excluded_untouched"])])
    ws5.column_dimensions["A"].width = 48
    ws5.column_dimensions["B"].width = 76
    for row_cells in ws5.iter_rows():
        for cell in row_cells:
            cell.alignment = wrap

    dest.parent.mkdir(parents=True, exist_ok=True)
    wb.save(dest)


def verify_excel_and_totals(folder: Path, xlsx_path: Path) -> dict[str, Any]:
    """Re-read Excel and independently recompute totals from raw + mapping + review JSON."""
    raw_rows = read(folder / "raw_outputs.json")
    mapping = read(folder / "mapping.json")
    blind = read(folder / "blind.json")
    review = read(folder / "review.json")
    cases = {c["id"]: c for c in read(CASES)}

    re_a = re_b = re_b_nlg = re_b_codex = re_c = 0
    re_pairs = len({cases[cid]["group"] for cid in mapping})
    re_blk_t = re_blk_f = 0
    re_change_b: Counter[str] = Counter()
    re_disagree_ids: set[str] = set()

    for r in raw_rows:
        cid = r["id"]
        prompt = cases[cid]["prompt"]
        res = {}
        for arm in ("A", "B", "C"):
            uid = mapping[cid][arm]
            text = blind[uid]["text"]
            flags = review["ratings"][uid]["flags"]
            same = norm(text) == norm(prompt)
            layout = is_layout_only(prompt, text)
            passed = (
                flags == "-"
                and bool(text.strip())
                and not same
                and r["stop"] == "eos"
                and r["error"] is None
            )
            res[arm] = (uid, flags, layout, passed)
        re_a += res["A"][3]
        re_b += res["B"][3]
        re_b_codex += res["B"][3] and not res["B"][2]
        re_c += res["C"][3]
        chg_b = classify_change(res["A"][0] != res["B"][0], res["A"][3], res["B"][3], res["B"][2])
        re_change_b[chg_b] += 1
        re_b_nlg += False if chg_b == "layout_only_gain" else res["B"][3]
        bv = classify_block(r["arms"]["C"]["status"], res["A"][1])
        re_blk_t += bv == "blocked_true"
        re_blk_f += bv == "blocked_false"
        if (
            len({res["A"][3], res["B"][3], res["C"][3]}) > 1
            or res["A"][0] != res["B"][0]
            or res["A"][0] != res["C"][0]
        ):
            re_disagree_ids.add(cid)

    wb = load_workbook(xlsx_path, data_only=True)
    check(
        set(wb.sheetnames)
        >= {"Tong_quan", "Doi_chieu_96", "Can_nguoi_review", "Vi_du_truoc_sau", "Kiem_chung_Hash"},
        f"Unexpected sheets: {wb.sheetnames}",
    )

    ws2 = wb["Doi_chieu_96"]
    check(ws2.max_row == 97, f"Expected 97 rows (header+96) in Doi_chieu_96, got {ws2.max_row}")
    hdr2 = [ws2.cell(1, c).value for c in range(1, ws2.max_column + 1)]
    idx_pa, idx_pb, idx_pnlg, idx_pcod, idx_pc = (
        hdr2.index("pass_A") + 1,
        hdr2.index("pass_B") + 1,
        hdr2.index("strict_nlg_B") + 1,
        hdr2.index("strict_codex_B") + 1,
        hdr2.index("pass_C") + 1,
    )
    xl_a = sum(bool(ws2.cell(r, idx_pa).value) for r in range(2, 98))
    xl_b = sum(bool(ws2.cell(r, idx_pb).value) for r in range(2, 98))
    xl_b_nlg = sum(bool(ws2.cell(r, idx_pnlg).value) for r in range(2, 98))
    xl_b_codex = sum(bool(ws2.cell(r, idx_pcod).value) for r in range(2, 98))
    xl_c = sum(bool(ws2.cell(r, idx_pc).value) for r in range(2, 98))
    check(
        (xl_a, xl_b, xl_b_nlg, xl_b_codex, xl_c) == (re_a, re_b, re_b_nlg, re_b_codex, re_c),
        "Excel pass mismatch",
    )

    # Ensure ALL human columns are blank
    for name in (
        "human_verdict_A",
        "human_verdict_B",
        "human_verdict_C",
        "human_preferred_arm",
        "human_notes",
    ):
        cidx = hdr2.index(name) + 1
        check(
            all(ws2.cell(r, cidx).value is None for r in range(2, 98)),
            f"Non-blank human col {name}",
        )

    ws3 = wb["Can_nguoi_review"]
    hdr3 = [ws3.cell(1, c).value for c in range(1, ws3.max_column + 1)]
    idx_id3 = hdr3.index("id") + 1
    xl_rev_ids = {ws3.cell(r, idx_id3).value for r in range(2, ws3.max_row + 1)}
    check(re_disagree_ids <= xl_rev_ids, "Missing disagreement cases in Can_nguoi_review")
    for name in (
        "human_pass_A",
        "human_pass_B",
        "human_pass_C",
        "human_best_arm",
        "human_comment",
    ):
        cidx = hdr3.index(name) + 1
        check(
            all(ws3.cell(r, cidx).value is None for r in range(2, ws3.max_row + 1)),
            f"Non-blank review col {name}",
        )

    check(re_pairs == 48 and len(raw_rows) == 96, "Pair/prompt count mismatch")
    return dict(
        verified=True,
        pairs=re_pairs,
        prompts=len(raw_rows),
        arm_outputs=len(raw_rows) * 3,
        A=re_a,
        B=re_b,
        B_strict_no_layout_gain=re_b_nlg,
        B_strict_codex=re_b_codex,
        C=re_c,
        blocked_true=re_blk_t,
        blocked_false=re_blk_f,
        change_b=dict(re_change_b),
        disagreements=len(re_disagree_ids),
        review_queue_rows=ws3.max_row - 1,
    )


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("run", help="Timestamp folder name inside DP024_gemini_independent_v1")
    parser.add_argument("--verify-only", action="store_true")
    args = parser.parse_args()
    folder = STUDY / args.run
    if args.verify_only:
        res = verify_excel_and_totals(folder, REPORT_XLSX)
        print("VERIFY OK:", res)
        return
    manifest, plan, complete = verify_hashes(folder)
    overlap = read(OVERLAP)
    rows, domains, review = evaluate_rows(folder)
    summary = compute_summary(folder, rows, domains, review, manifest, plan, complete)
    review_queue = select_human_review_rows(rows)
    summary["human_review_queue"] = dict(
        total=len(review_queue),
        disagreement=sum(1 for rsn, _ in review_queue if rsn == "disagreement"),
        agreement_sample=sum(1 for rsn, _ in review_queue if rsn == "agreement_sample"),
    )
    summary_path = folder / "summary.json"
    if summary_path.exists():
        summary_path.unlink()
    create(summary_path, summary)
    build_excel(summary, rows, review_queue, manifest, plan, overlap, REPORT_XLSX)
    ver = verify_excel_and_totals(folder, REPORT_XLSX)
    print("SCORE + EXCEL + VERIFY OK:", ver)


if __name__ == "__main__":
    main()
