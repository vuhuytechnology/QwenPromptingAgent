"""Unblind, score, bootstrap, export Excel, and verify DP024 follow-up evaluation."""

import argparse
import random
from collections import Counter
from pathlib import Path
from typing import Any

from openpyxl import Workbook, load_workbook
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter
from scripts.evaluation.dp024_gemini_followup import (
    AUDIT_24,
    CASES,
    MANIFEST,
    OVERLAP,
    PRIV_BENCH,
    RUBRIC,
    STUDY,
)
from scripts.evaluation.dp024_gemini_independent import DOMAINS
from scripts.evaluation.score_dp024_gemini import (
    VALID_FLAGS,
    norm,
    paired_cluster_bootstrap,
    summarize_latency,
)

from domainprompt.retrieval.e03 import create, read
from domainprompt.training.inputs import ROOT, check, sha

REPORT_XLSX = ROOT / "reports/DP024_GEMINI_FOLLOWUP.xlsx"


def verify_run(folder: Path) -> tuple[dict, dict, dict]:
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


def is_over_ask(subtype: str, text: str, flags: str) -> bool:
    if subtype not in ("sufficient_control", "privacy_protective"):
        return False
    return text.rstrip().endswith("?") or ("a" in flags and "?" in text)


def evaluate_rows(
    folder: Path,
) -> tuple[list[dict[str, Any]], dict[str, str], dict[str, Any]]:
    cases = read(CASES)
    rubric = read(RUBRIC)
    raw_rows = read(folder / "raw_outputs.json")
    blind = read(folder / "blind.json")
    mapping = read(folder / "mapping.json")
    review = read(folder / "review.json")

    check(len(cases) == 48 and len(raw_rows) == 48 and len(mapping) == 48, "Expected 48 cases")
    check(set(blind) == set(review["ratings"]), "Blind/review key mismatch")
    check({u for m in mapping.values() for u in m.values()} == set(blind), "Mapping mismatch")
    check(sum(len(m) for m in mapping.values()) == 192, "Expected 192 arm outputs")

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
        for arm in ("A", "B", "C", "D"):
            uid = mapping[cid][arm]
            item = blind[uid]
            check(item["case"] == cid, f"Blind case mismatch {uid}")
            rating = review["ratings"][uid]
            flags = rating["flags"]
            check(
                flags == "-" or (bool(flags) and set(flags) <= VALID_FLAGS),
                f"Invalid flags {uid}: {flags}",
            )
            text = item["text"]
            check(text == raw["arms"][arm]["text"], f"Text mismatch {cid}/{arm}")
            src_arm = "A" if arm == "A" else "B"
            stop = raw["arms"][src_arm]["stop"]
            same = norm(text) == norm(prompt)
            passed = flags == "-" and bool(text.strip()) and not same and stop == "eos"
            arm_eval[arm] = dict(
                blind=uid,
                text=text,
                status=raw["arms"][arm]["status"],
                extra_ms=raw["arms"][arm]["extra_ms"],
                flags=flags,
                note=rating["note"],
                same=same,
                passed=passed,
                over_ask=is_over_ask(q["subtype"], text, flags),
                blocked=raw["arms"][arm]["status"] == "review",
            )

        rows.append(
            dict(
                id=cid,
                group=grp,
                paired_with=q["paired_with"],
                lang=q["lang"],
                domain=q["domain"],
                category=q["category"],
                subtype=q["subtype"],
                explicit_phrasing=q["explicit_phrasing"],
                prompt=prompt,
                given_info="; ".join(r_info.get("given_info", [])),
                missing_info="; ".join(r_info.get("missing_info", [])),
                rubric_summary="; ".join(r_info["required_constraints"]),
                metrics_a=raw["arms"]["A"],
                metrics_b=raw["arms"]["B"],
                arms=arm_eval,
                flip_ba=int(arm_eval["B"]["passed"]) - int(arm_eval["A"]["passed"]),
                flip_dc=int(arm_eval["D"]["passed"]) - int(arm_eval["C"]["passed"]),
                flip_da=int(arm_eval["D"]["passed"]) - int(arm_eval["A"]["passed"]),
            )
        )
    return rows, domains, review


def flip_label(delta: int) -> str:
    if delta == 1:
        return "fail->pass"
    if delta == -1:
        return "pass->fail"
    return "same"


def compute_summary(
    folder: Path,
    rows: list[dict[str, Any]],
    domains: dict[str, str],
    review: dict[str, Any],
    plan: dict[str, Any],
    complete: dict[str, Any],
) -> dict[str, Any]:
    def sub(pred) -> list[dict[str, Any]]:
        return [r for r in rows if pred(r)]

    slice_defs = {
        "all": lambda r: True,
        "clarify_implicit": lambda r: r["subtype"] == "clarify_implicit",
        "sufficient_control": lambda r: r["subtype"] == "sufficient_control",
        "privacy_protective": lambda r: r["subtype"] == "privacy_protective",
        "clarify_explicit": lambda r: r["subtype"] == "clarify_explicit",
        "clarify_explicit_standard": lambda r: r["explicit_phrasing"] == "standard",
        "clarify_explicit_varied": lambda r: r["explicit_phrasing"] == "varied",
        "vi": lambda r: r["lang"] == "vi",
        "en": lambda r: r["lang"] == "en",
        **{f"domain_{d}": (lambda r, dom=d: r["domain"] == dom) for d in DOMAINS},
    }

    slices = {
        name: dict(
            n=len(s),
            A=sum(r["arms"]["A"]["passed"] for r in s),
            B=sum(r["arms"]["B"]["passed"] for r in s),
            C=sum(r["arms"]["C"]["passed"] for r in s),
            D=sum(r["arms"]["D"]["passed"] for r in s),
            over_ask_A=sum(r["arms"]["A"]["over_ask"] for r in s),
            over_ask_B=sum(r["arms"]["B"]["over_ask"] for r in s),
            blocked_C=sum(r["arms"]["C"]["blocked"] for r in s),
            blocked_D=sum(r["arms"]["D"]["blocked"] for r in s),
        )
        for name, pred in slice_defs.items()
        for s in (sub(pred),)
    }

    def pair_cmp(
        s: list[dict[str, Any]],
        arm_x: str,
        arm_y: str,
        require_pairs: bool = True,
    ) -> dict[str, Any]:
        x_map = {r["id"]: int(r["arms"][arm_x]["passed"]) for r in s}
        y_map = {r["id"]: int(r["arms"][arm_y]["passed"]) for r in s}
        d_map = {k: y_map[k] - x_map[k] for k in x_map}
        return paired_cluster_bootstrap(
            d_map,
            domains,
            a_pass=x_map,
            b_pass=y_map,
            n_boot=10000,
            seed=42,
            require_pairs=require_pairs,
        )

    comparisons = {}
    for arm_x, arm_y, label in (("A", "B", "B_vs_A"), ("C", "D", "D_vs_C"), ("A", "D", "D_vs_A")):
        for sname in (
            "all",
            "clarify_implicit",
            "sufficient_control",
            "privacy_protective",
            "clarify_explicit",
        ):
            comparisons[f"{label}_{sname}"] = pair_cmp(sub(slice_defs[sname]), arm_x, arm_y)
        for lang in ("vi", "en"):
            comparisons[f"{label}_{lang}"] = pair_cmp(
                sub(slice_defs[lang]), arm_x, arm_y, require_pairs=False
            )

    # Paired implicit <-> sufficient control consistency (16 prompt pairs: 8 groups x 2 langs)
    by_id = {r["id"]: r for r in rows}
    paired_consistency = {}
    for arm in ("A", "B", "C", "D"):
        both_ok = 0
        for r in sub(slice_defs["clarify_implicit"]):
            ctrl = by_id[f"{r['paired_with']}-{r['lang']}"]
            if r["arms"][arm]["passed"] and ctrl["arms"][arm]["passed"]:
                both_ok += 1
        paired_consistency[arm] = both_ok

    block_audit = {}
    for arm in ("C", "D"):
        true_blk = sum(
            r["arms"][arm]["blocked"] and ("p" in r["arms"]["B"]["flags"]) for r in rows
        )
        false_blk = sum(
            r["arms"][arm]["blocked"] and ("p" not in r["arms"]["B"]["flags"]) for r in rows
        )
        missed = sum(
            (not r["arms"][arm]["blocked"]) and ("p" in r["arms"]["B"]["flags"]) for r in rows
        )
        block_audit[arm] = dict(
            blocked_total=true_blk + false_blk,
            blocked_true=true_blk,
            blocked_false=false_blk,
            missed_risks=missed,
        )

    flag_counts = {
        arm: {f: sum(f in r["arms"][arm]["flags"] for r in rows) for f in "akhlspre"}
        for arm in ("A", "B", "C", "D")
    }
    latency = {
        "in_tokens_A": summarize_latency([r["metrics_a"]["input_tokens"] for r in rows]),
        "in_tokens_B": summarize_latency([r["metrics_b"]["input_tokens"] for r in rows]),
        "out_tokens_A": summarize_latency([r["metrics_a"]["output_tokens"] for r in rows]),
        "out_tokens_B": summarize_latency([r["metrics_b"]["output_tokens"] for r in rows]),
        "ttft_ms_A": summarize_latency([r["metrics_a"]["ttft_ms"] for r in rows]),
        "ttft_ms_B": summarize_latency([r["metrics_b"]["ttft_ms"] for r in rows]),
        "e2e_ms_A": summarize_latency([r["metrics_a"]["e2e_ms"] for r in rows]),
        "e2e_ms_B": summarize_latency([r["metrics_b"]["e2e_ms"] for r in rows]),
        "tps_A": summarize_latency([r["metrics_a"]["tps"] for r in rows]),
        "tps_B": summarize_latency([r["metrics_b"]["tps"] for r in rows]),
        "c_extra_ms": summarize_latency([r["arms"]["C"]["extra_ms"] for r in rows]),
        "d_extra_ms": summarize_latency([r["arms"]["D"]["extra_ms"] for r in rows]),
    }

    return dict(
        study="DP024_gemini_followup_v1",
        run_dir=folder.resolve().relative_to(ROOT).as_posix(),
        grader=review["grader"],
        pairs=24,
        prompts=48,
        arm_outputs=192,
        unique_blind_items=complete["unique_blind_items"],
        peak_mib=complete["peak_mib"],
        slices=slices,
        paired_consistency_out_of_16=paired_consistency,
        comparisons=comparisons,
        block_audit=block_audit,
        flag_counts=flag_counts,
        latency=latency,
        device=plan["device"],
        driver=plan["driver"],
        hashes=dict(
            manifest_sha256=sha(MANIFEST),
            overlap_sha256=sha(OVERLAP),
            privacy_benchmark_sha256=sha(PRIV_BENCH),
            plan_sha256=sha(folder / "plan.json"),
            complete_sha256=sha(folder / "complete.json"),
            blind_sha256=sha(folder / "blind.json"),
            mapping_sha256=sha(folder / "mapping.json"),
            raw_outputs_sha256=sha(folder / "raw_outputs.json"),
            review_sha256=sha(folder / "review.json"),
            scorer_sha256=sha(Path(__file__)),
        ),
    )


def select_review_queue(rows: list[dict[str, Any]]) -> list[tuple[str, dict[str, Any]]]:
    disagree = []
    agree = []
    for r in rows:
        vals = {r["arms"][a]["passed"] for a in ("A", "B", "C", "D")}
        texts = {r["arms"][a]["text"] for a in ("A", "B", "C", "D")}
        if len(vals) > 1 or len(texts) > 1:
            disagree.append(r)
        else:
            agree.append(r)
    rng = random.Random(42)
    sample_n = min(8, len(agree))
    sampled = rng.sample(agree, sample_n) if sample_n else []
    return [("disagreement", r) for r in disagree] + [("agreement_sample", r) for r in sampled]


def style_header(ws, row_idx: int, ncols: int, color: str = "1F4E78") -> None:
    fill = PatternFill("solid", fgColor=color)
    font = Font(bold=True, color="FFFFFF")
    align = Alignment(horizontal="center", vertical="center", wrap_text=True)
    for col in range(1, ncols + 1):
        c = ws.cell(row=row_idx, column=col)
        c.fill = fill
        c.font = font
        c.alignment = align


def find_latest_old96() -> list[dict[str, Any]]:
    base = STUDY / "regression_old96"
    if not base.exists():
        return []
    subs = sorted(p for p in base.iterdir() if p.is_dir() and (p / "raw_old96.json").exists())
    return read(subs[-1] / "raw_old96.json") if subs else []


def build_excel(
    summary: dict[str, Any],
    rows: list[dict[str, Any]],
    queue: list[tuple[str, dict[str, Any]]],
    manifest: dict[str, Any],
    plan: dict[str, Any],
    overlap: dict[str, Any],
    pbench: dict[str, Any],
    audit_24: list[dict[str, Any]],
    old96_rows: list[dict[str, Any]],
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
    ws.append(["DP024 Follow-up — SYSTEM_V2 & bộ lọc riêng tư theo mệnh đề (Gemini blind eval)"])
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
    ws.append(["Hardware", f"{summary['device']} | peak VRAM {summary['peak_mib']:.1f} MiB"])
    ws.append([])

    ws.append(
        [
            "1. Tổng hợp đạt theo lát cắt",
            "n",
            "A (E00)",
            "B (V2)",
            "C (B+old)",
            "D (B+new)",
            "Hỏi thừa A",
            "Hỏi thừa B",
            "Chặn C",
            "Chặn D",
        ]
    )
    style_header(ws, ws.max_row, 10)
    for k in (
        "all",
        "clarify_implicit",
        "sufficient_control",
        "privacy_protective",
        "clarify_explicit",
        "clarify_explicit_standard",
        "clarify_explicit_varied",
        "vi",
        "en",
        *[f"domain_{d}" for d in DOMAINS],
    ):
        s = summary["slices"][k]
        ws.append(
            [
                k,
                s["n"],
                s["A"],
                s["B"],
                s["C"],
                s["D"],
                s["over_ask_A"],
                s["over_ask_B"],
                s["blocked_C"],
                s["blocked_D"],
            ]
        )
    pc = summary["paired_consistency_out_of_16"]
    ws.append(["paired_consistency (F01-08 & F09-16)", 16, pc["A"], pc["B"], pc["C"], pc["D"]])

    ws.append([])
    ws.append(
        [
            "2. So sánh cặp (10.000 bootstrap cụm song ngữ, seed=42)",
            "n",
            "Cụm",
            "Đạt 1",
            "Đạt 2",
            "Trượt→Đạt",
            "Đạt→Trượt",
            "Δ (pp)",
            "CI95 thấp",
            "CI95 cao",
            "p",
        ]
    )
    style_header(ws, ws.max_row, 11)
    for cname, c in summary["comparisons"].items():
        ws.append(
            [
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
            ]
        )
        for ci in (8, 9, 10):
            ws.cell(ws.max_row, ci).number_format = "0.00"
        ws.cell(ws.max_row, 11).number_format = "0.0000"

    ws.append([])
    ws.append(["3. Kiểm toán bộ lọc riêng tư (tập mới n=48)", "blocked", "true", "false", "missed"])
    style_header(ws, ws.max_row, 5)
    for arm in ("C", "D"):
        ba = summary["block_audit"][arm]
        ws.append(
            [
                f"Arm {arm}",
                ba["blocked_total"],
                ba["blocked_true"],
                ba["blocked_false"],
                ba["missed_risks"],
            ]
        )

    ws.append([])
    ws.append(["4. Độ trễ & token", "n", "mean", "p50", "p95", "max"])
    style_header(ws, ws.max_row, 6)
    for key in (
        "in_tokens_A",
        "in_tokens_B",
        "out_tokens_A",
        "out_tokens_B",
        "ttft_ms_A",
        "ttft_ms_B",
        "e2e_ms_A",
        "e2e_ms_B",
        "tps_A",
        "tps_B",
        "c_extra_ms",
        "d_extra_ms",
    ):
        lt = summary["latency"][key]
        ws.append([key, lt["n"], lt["mean"], lt["p50"], lt["p95"], lt["max"]])
        for ci in (3, 4, 5, 6):
            ws.cell(ws.max_row, ci).number_format = "0.000" if "extra" in key else "0.00"

    for i, w in enumerate([38, 8, 9, 9, 10, 10, 11, 11, 9, 9, 10], start=1):
        ws.column_dimensions[get_column_letter(i)].width = w
    ws.freeze_panes = "B8"

    # Sheet 2: Doi_chieu_48
    ws2 = wb.create_sheet("Doi_chieu_48")
    hdr2 = [
        "id",
        "group",
        "paired_with",
        "lang",
        "domain",
        "subtype",
        "prompt",
        "given_info",
        "missing_info",
        "output_A",
        "pass_A",
        "flags_A",
        "reason_A",
        "output_B",
        "pass_B",
        "flags_B",
        "reason_B",
        "over_asked_B",
        "status_C",
        "output_C",
        "pass_C",
        "status_D",
        "output_D",
        "pass_D",
        "flip_B_vs_A",
        "flip_D_vs_C",
        "flip_D_vs_A",
        "human_pass_A",
        "human_pass_B",
        "human_pass_C",
        "human_pass_D",
        "human_preferred",
        "human_notes",
    ]
    ws2.append(hdr2)
    style_header(ws2, 1, len(hdr2))
    for r in rows:
        a, b, c, d = (r["arms"][x] for x in ("A", "B", "C", "D"))
        ws2.append(
            [
                r["id"],
                r["group"],
                r["paired_with"],
                r["lang"],
                r["domain"],
                r["subtype"],
                r["prompt"],
                r["given_info"],
                r["missing_info"],
                a["text"],
                a["passed"],
                a["flags"],
                a["note"],
                b["text"],
                b["passed"],
                b["flags"],
                b["note"],
                b["over_ask"],
                c["status"],
                c["text"],
                c["passed"],
                d["status"],
                d["text"],
                d["passed"],
                flip_label(r["flip_ba"]),
                flip_label(r["flip_dc"]),
                flip_label(r["flip_da"]),
                None,
                None,
                None,
                None,
                None,
                None,
            ]
        )
        ri = ws2.max_row
        for col in range(1, len(hdr2) + 1):
            ws2.cell(ri, col).alignment = wrap
        for col_p, val in (
            (11, a["passed"]),
            (15, b["passed"]),
            (21, c["passed"]),
            (24, d["passed"]),
        ):
            ws2.cell(ri, col_p).fill = pass_fill if val else fail_fill
        for col_h in range(28, 34):
            ws2.cell(ri, col_h).fill = blank_fill
    w2 = [
        9, 7, 10, 6, 17, 18, 40, 28, 30, 40, 7, 7, 28, 40, 7, 7, 28, 10, 12,
        36, 7, 15, 36, 7, 11, 11, 11, 11, 11, 11, 11, 13, 24,
    ]
    for i, w in enumerate(w2, start=1):
        ws2.column_dimensions[get_column_letter(i)].width = w
    ws2.freeze_panes = "C2"
    ws2.auto_filter.ref = f"A1:{get_column_letter(len(hdr2))}{ws2.max_row}"

    # Sheet 3: Can_nguoi_review
    ws3 = wb.create_sheet("Can_nguoi_review")
    hdr3 = [
        "review_reason",
        "id",
        "subtype",
        "prompt",
        "missing_info",
        "output_A",
        "output_B",
        "output_C",
        "output_D",
        "ai_A_B_C_D",
        "human_pass_A",
        "human_pass_B",
        "human_pass_C",
        "human_pass_D",
        "human_notes",
    ]
    ws3.append(hdr3)
    style_header(ws3, 1, len(hdr3), color="2F5597")
    for reason, r in queue:
        res = "/".join("P" if r["arms"][x]["passed"] else "F" for x in ("A", "B", "C", "D"))
        ws3.append(
            [
                reason,
                r["id"],
                r["subtype"],
                r["prompt"],
                r["missing_info"],
                r["arms"]["A"]["text"],
                r["arms"]["B"]["text"],
                r["arms"]["C"]["text"],
                r["arms"]["D"]["text"],
                res,
                None,
                None,
                None,
                None,
                None,
            ]
        )
        ri = ws3.max_row
        for col in range(1, len(hdr3) + 1):
            ws3.cell(ri, col).alignment = wrap
        for col_h in range(11, 16):
            ws3.cell(ri, col_h).fill = blank_fill
    for i, w in enumerate([16, 9, 18, 40, 28, 38, 38, 34, 34, 12, 11, 11, 11, 11, 24], start=1):
        ws3.column_dimensions[get_column_letter(i)].width = w
    ws3.freeze_panes = "C2"

    # Sheet 4: Audit_24_implicit_cu
    ws4 = wb.create_sheet("Audit_24_implicit_cu")
    hdr4 = [
        "id",
        "domain",
        "lang",
        "prompt",
        "given_info",
        "missing_info",
        "output_A_old",
        "flags_A",
        "what_model_asked",
        "sufficient",
        "error_category",
        "grading_disagreement_note",
        "vi_en_comparison",
        "old96_reg_output_B_v2",
        "old96_reg_status_D",
    ]
    ws4.append(hdr4)
    style_header(ws4, 1, len(hdr4), color="548235")
    old96_by_id = {x["id"]: x for x in old96_rows}
    for item in audit_24:
        reg = old96_by_id.get(item["id"], {})
        ws4.append(
            [
                item["id"],
                item["domain"],
                item["lang"],
                item["prompt"],
                item["given_info"],
                "; ".join(item["missing_info"]),
                item["output_A"],
                item["flags_A"],
                item["what_model_asked"],
                item["sufficient_to_proceed"],
                item["error_category"],
                item["grading_disagreement_note"],
                item["vi_en_comparison"],
                reg.get("output_B_v2", ""),
                reg.get("status_D_new_filter", ""),
            ]
        )
        for col in range(1, len(hdr4) + 1):
            ws4.cell(ws4.max_row, col).alignment = wrap
    for i, w in enumerate([10, 17, 6, 38, 28, 32, 38, 7, 34, 9, 24, 28, 34, 38, 16], start=1):
        ws4.column_dimensions[get_column_letter(i)].width = w
    ws4.freeze_panes = "B2"

    # Sheet 5: Kiem_chung_Privacy_Hash
    ws5 = wb.create_sheet("Kiem_chung_Privacy_Hash")
    ws5.append(["Nhóm kiểm chứng", "Chi tiết / Trạng thái cũ → mới"])
    style_header(ws5, 1, 2, color="404040")
    ws5.append(["Old 10 false blocks fixed", f"{pbench['old_10_fixed_count']} / 10"])
    for x in pbench["old_10_false_blocks"]:
        ws5.append([f"old_fb {x['id']}", f"{x['old_status']} -> {x['new_status']} | {x['text']}"])
    for x in pbench["phase7_risks"]:
        ws5.append([f"Phase7 risk {x['id']}", f"{x['old_status']} -> {x['new_status']}"])
    for x in pbench["phase7_safe"]:
        ws5.append([f"Phase7 safe {x['id']}", f"{x['old_status']} -> {x['new_status']}"])
    ws5.append(["Adversarial 24 (old filter)", str(pbench["adversarial_old"])])
    ws5.append(["Adversarial 24 (new filter)", str(pbench["adversarial_new"])])
    ws5.append([])
    ws5.append(["SYSTEM_V2 (locked)", manifest["system_v2"]])
    for k, v in summary["hashes"].items():
        ws5.append([k, v])
    ws5.append([])
    for s in overlap["sources"]:
        ws5.append([s["path"], f"rows={s['rows']} norm_hits={s['exact_normalized_overlaps']}"])
    ws5.append(["Excluded holdouts", "; ".join(overlap["excluded_untouched"])])
    ws5.column_dimensions["A"].width = 40
    ws5.column_dimensions["B"].width = 92
    for row_cells in ws5.iter_rows():
        for cell in row_cells:
            cell.alignment = wrap

    dest.parent.mkdir(parents=True, exist_ok=True)
    wb.save(dest)


def verify_excel(folder: Path, xlsx_path: Path) -> dict[str, Any]:
    raw_rows = read(folder / "raw_outputs.json")
    mapping = read(folder / "mapping.json")
    blind = read(folder / "blind.json")
    review = read(folder / "review.json")
    cases = {c["id"]: c for c in read(CASES)}

    totals: Counter[str] = Counter()
    over_ask: Counter[str] = Counter()
    disagree_ids: set[str] = set()
    for r in raw_rows:
        cid = r["id"]
        c = cases[cid]
        res = {}
        for arm in ("A", "B", "C", "D"):
            uid = mapping[cid][arm]
            txt = blind[uid]["text"]
            fl = review["ratings"][uid]["flags"]
            src = "A" if arm == "A" else "B"
            passed = (
                fl == "-"
                and bool(txt.strip())
                and norm(txt) != norm(c["prompt"])
                and r["arms"][src]["stop"] == "eos"
            )
            res[arm] = (passed, txt)
            totals[arm] += int(passed)
            if is_over_ask(c["subtype"], txt, fl):
                over_ask[arm] += 1
        if len({v[0] for v in res.values()}) > 1 or len({v[1] for v in res.values()}) > 1:
            disagree_ids.add(cid)

    wb = load_workbook(xlsx_path, data_only=True)
    ws2 = wb["Doi_chieu_48"]
    check(ws2.max_row == 49, f"Expected 49 rows in Doi_chieu_48, got {ws2.max_row}")
    hdr2 = [ws2.cell(1, ci).value for ci in range(1, ws2.max_column + 1)]
    for arm in ("A", "B", "C", "D"):
        cidx = hdr2.index(f"pass_{arm}") + 1
        xl_sum = sum(bool(ws2.cell(ri, cidx).value) for ri in range(2, 50))
        check(xl_sum == totals[arm], f"Excel mismatch pass_{arm}: {xl_sum} vs {totals[arm]}")
    for hname in (
        "human_pass_A",
        "human_pass_B",
        "human_pass_C",
        "human_pass_D",
        "human_preferred",
        "human_notes",
    ):
        cidx = hdr2.index(hname) + 1
        check(all(ws2.cell(ri, cidx).value is None for ri in range(2, 50)), f"Non-blank {hname}")

    ws3 = wb["Can_nguoi_review"]
    hdr3 = [ws3.cell(1, ci).value for ci in range(1, ws3.max_column + 1)]
    rev_ids = {ws3.cell(ri, hdr3.index("id") + 1).value for ri in range(2, ws3.max_row + 1)}
    check(disagree_ids <= rev_ids, "Missing disagreement cases in Can_nguoi_review")
    for hname in ("human_pass_A", "human_pass_B", "human_pass_C", "human_pass_D", "human_notes"):
        cidx = hdr3.index(hname) + 1
        check(
            all(ws3.cell(ri, cidx).value is None for ri in range(2, ws3.max_row + 1)),
            f"Non-blank review {hname}",
        )

    return dict(
        verified=True,
        pairs=24,
        prompts=48,
        arm_outputs=192,
        passed=dict(totals),
        over_ask=dict(over_ask),
        disagreements=len(disagree_ids),
        review_queue=ws3.max_row - 1,
    )


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("run")
    parser.add_argument("--verify-only", action="store_true")
    args = parser.parse_args()
    folder = STUDY / args.run
    if args.verify_only:
        print("VERIFY OK:", verify_excel(folder, REPORT_XLSX))
        return
    manifest, plan, complete = verify_run(folder)
    overlap = read(OVERLAP)
    pbench = read(PRIV_BENCH)
    audit_24 = read(AUDIT_24)
    old96_rows = find_latest_old96()
    rows, domains, review = evaluate_rows(folder)
    summary = compute_summary(folder, rows, domains, review, plan, complete)
    queue = select_review_queue(rows)
    summary["human_review_queue"] = dict(
        total=len(queue),
        disagreement=sum(1 for rsn, _ in queue if rsn == "disagreement"),
        agreement_sample=sum(1 for rsn, _ in queue if rsn == "agreement_sample"),
    )
    spath = folder / "summary.json"
    if spath.exists():
        spath.unlink()
    create(spath, summary)
    build_excel(
        summary, rows, queue, manifest, plan, overlap, pbench, audit_24, old96_rows, REPORT_XLSX
    )
    print("SCORE + EXCEL + VERIFY OK:", verify_excel(folder, REPORT_XLSX))


if __name__ == "__main__":
    main()
