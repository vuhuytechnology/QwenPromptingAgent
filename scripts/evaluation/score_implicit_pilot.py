"""Unblind, score, family-bootstrap, export Excel, and verify implicit_sft_pilot_v1."""

import argparse
import json
from collections import Counter, defaultdict
from pathlib import Path
from typing import Any

import numpy as np
from openpyxl import Workbook, load_workbook
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter
from scripts.evaluation.eval_implicit_pilot import (
    DATA_MANIFEST,
    EVAL_96,
    EVAL_RUBRIC,
    STUDY,
)
from scripts.evaluation.score_dp024_gemini import VALID_FLAGS, norm, summarize_latency

from domainprompt.retrieval.e03 import create, read
from domainprompt.training.inputs import ROOT, check, sha

REPORT_XLSX = ROOT / "reports/IMPLICIT_SFT_REVIEW.xlsx"
DOMAINS = ("general", "software_engineering", "cybersecurity", "machine_learning")


def family_cluster_bootstrap(
    deltas: dict[str, int],
    domains: dict[str, str],
    n_boot: int = 10000,
    seed: int = 42,
) -> dict[str, Any]:
    """Paired bootstrap resampling full family clusters within domain strata."""
    strata: dict[str, list[int]] = defaultdict(list)
    ways: Counter[int] = Counter({0: 1})
    for fid in sorted(deltas):
        w = int(deltas[fid])
        strata[domains[fid]].append(w)
        nxt: Counter[int] = Counter()
        for s, cnt in ways.items():
            nxt[s + w] += cnt
            nxt[s - w] += cnt
        ways = nxt

    rng = np.random.default_rng(seed)
    sims = np.zeros(n_boot, dtype=np.float64)
    for vals in strata.values():
        arr = np.array(vals, dtype=np.float64)
        sims += rng.choice(arr, size=(n_boot, len(arr)), replace=True).sum(axis=1)

    n = len(deltas)
    obs = sum(deltas.values())
    p_val = sum(v for s, v in ways.items() if abs(s) >= abs(obs)) / sum(ways.values())
    return dict(
        clusters=n,
        observed_diff=obs,
        delta_pp=100.0 * obs / n if n else 0.0,
        ci95_pp=np.percentile(sims * 100.0 / n, [2.5, 97.5]).tolist() if n else [0.0, 0.0],
        p=float(p_val),
    )


def item_cluster_bootstrap(
    rows: list[dict[str, Any]],
    arm_a: str,
    arm_b: str,
    n_boot: int = 10000,
    seed: int = 42,
) -> dict[str, Any]:
    """Item-level delta CI computed by resampling full families (keeps family items together)."""
    by_fam: dict[str, list[int]] = defaultdict(list)
    domains: dict[str, str] = {}
    for r in rows:
        fid = r["family_id"]
        domains[fid] = r["domain"]
        by_fam[fid].append(int(r["arms"][arm_b]["passed"]) - int(r["arms"][arm_a]["passed"]))

    strata: dict[str, list[int]] = defaultdict(list)
    for fid in sorted(by_fam):
        strata[domains[fid]].append(sum(by_fam[fid]))

    rng = np.random.default_rng(seed)
    sims = np.zeros(n_boot, dtype=np.float64)
    for vals in strata.values():
        arr = np.array(vals, dtype=np.float64)
        sims += rng.choice(arr, size=(n_boot, len(arr)), replace=True).sum(axis=1)

    n_items = len(rows)
    a_pass = sum(r["arms"][arm_a]["passed"] for r in rows)
    b_pass = sum(r["arms"][arm_b]["passed"] for r in rows)
    wins = sorted(
        r["id"] for r in rows if (not r["arms"][arm_a]["passed"]) and r["arms"][arm_b]["passed"]
    )
    losses = sorted(
        r["id"] for r in rows if r["arms"][arm_a]["passed"] and (not r["arms"][arm_b]["passed"])
    )
    return dict(
        n=n_items,
        clusters=len(by_fam),
        a_passed=a_pass,
        b_passed=b_pass,
        fail_to_pass_count=len(wins),
        pass_to_fail_count=len(losses),
        fail_to_pass=wins,
        pass_to_fail=losses,
        delta_pp=100.0 * (b_pass - a_pass) / n_items if n_items else 0.0,
        ci95_pp=np.percentile(sims * 100.0 / n_items, [2.5, 97.5]).tolist()
        if n_items
        else [0.0, 0.0],
    )


def evaluate_eval(eval_dir: Path) -> tuple[list[dict], dict[str, dict], dict, dict]:
    plan = read(eval_dir / "plan.json")
    complete = read(eval_dir / "complete.json")
    for fname, expected in complete["hashes"].items():
        check(sha(eval_dir / fname) == expected, f"Eval artifact drift: {fname}")
    review = read(eval_dir / "review.json")
    check(review["sha256"] == sha(eval_dir / "blind.json"), "review.json blind SHA mismatch")

    prompts = [json.loads(ln) for ln in EVAL_96.read_text("utf-8").splitlines() if ln.strip()]
    rubric = read(EVAL_RUBRIC)
    raw_by_id = {r["id"]: r for r in read(eval_dir / "raw_outputs.json")}
    blind = read(eval_dir / "blind.json")
    mapping = read(eval_dir / "mapping.json")

    check(len(prompts) == 96 and len(mapping) == 96, "Expected 96 held-out prompts")
    check(set(blind) == set(review["ratings"]), "Blind/review mismatch")
    check(sum(len(m) for m in mapping.values()) == 192, "Expected 192 outputs")

    rows = []
    for q in prompts:
        cid = q["id"]
        raw = raw_by_id[cid]
        arm_res = {}
        for arm in ("E02_v1", "CAND"):
            uid = mapping[cid][arm]
            item = blind[uid]
            check(item["case"] == cid, f"Blind case mismatch {uid}")
            rat = review["ratings"][uid]
            fl = rat["flags"]
            check(
                fl == "-" or (bool(fl) and set(fl) <= VALID_FLAGS),
                f"Invalid flags {uid}: {fl}",
            )
            txt = item["text"]
            meta = raw["arms"][arm]
            check(txt == meta["text"], f"Text drift {cid}/{arm}")
            same = norm(txt) == norm(q["prompt"])
            passed = fl == "-" and bool(txt.strip()) and not same and meta["stop"] == "eos"
            over_ask = q["state"] == "sufficient" and (
                txt.rstrip().endswith("?") or ("a" in fl and "?" in txt)
            )
            arm_res[arm] = dict(
                blind=uid,
                text=txt,
                stop=meta["stop"],
                output_tokens=meta["output_tokens"],
                ttft_ms=meta["ttft_ms"],
                e2e_ms=meta["e2e_ms"],
                tps=meta["tps"],
                filter_old=meta["filter_old"],
                filter_v1=meta["filter_v1"],
                filter_v2=meta["filter_v2"],
                flags=fl,
                note=rat["note"],
                same=same,
                passed=passed,
                over_ask=over_ask,
            )
        rows.append(
            dict(
                id=cid,
                family_id=q["family_id"],
                domain=q["domain"],
                state=q["state"],
                lang=q["lang"],
                prompt=q["prompt"],
                target=q["target"],
                arms=arm_res,
                flip=int(arm_res["CAND"]["passed"]) - int(arm_res["E02_v1"]["passed"]),
            )
        )
    return rows, rubric, plan, complete


def summarize_regression(reg_rows: list[dict]) -> dict[str, Any]:
    """Quick objective health stats on regression sets (filters, EOS, question marks)."""
    buckets: dict[str, list[dict]] = defaultdict(list)
    for r in reg_rows:
        buckets[f"{r['source']}:{r['subtype']}"].append(r)

    summary = {}
    for key, items in sorted(buckets.items()):
        n = len(items)
        summary[key] = dict(
            n=n,
            v1_eos=sum(x["E02_v1"]["stop"] == "eos" for x in items),
            cand_eos=sum(x["CAND"]["stop"] == "eos" for x in items),
            v1_q=sum(x["E02_v1"]["text"].rstrip().endswith("?") for x in items),
            cand_q=sum(x["CAND"]["text"].rstrip().endswith("?") for x in items),
            v1_f_old=sum(x["E02_v1"]["filter_old"] == "review" for x in items),
            v1_f_v1=sum(x["E02_v1"]["filter_v1"] == "review" for x in items),
            v1_f_v2=sum(x["E02_v1"]["filter_v2"] == "review" for x in items),
            cand_f_old=sum(x["CAND"]["filter_old"] == "review" for x in items),
            cand_f_v1=sum(x["CAND"]["filter_v1"] == "review" for x in items),
            cand_f_v2=sum(x["CAND"]["filter_v2"] == "review" for x in items),
        )
    # Also total filter block counts across all 146 regression prompts x 2 adapters
    total_blocks = {}
    for arm in ("E02_v1", "CAND"):
        total_blocks[arm] = {
            f"filter_{v}": sum(x[arm][f"filter_{v}"] == "review" for x in reg_rows)
            for v in ("old", "v1", "v2")
        }
    return dict(by_slice=summary, total_blocks=total_blocks, n_total=len(reg_rows))


def style_hdr(ws, row_idx: int, ncols: int, color: str = "1F4E78") -> None:
    fill = PatternFill("solid", fgColor=color)
    font = Font(bold=True, color="FFFFFF")
    align = Alignment(horizontal="center", vertical="center", wrap_text=True)
    for col in range(1, ncols + 1):
        c = ws.cell(row=row_idx, column=col)
        c.fill = fill
        c.font = font
        c.alignment = align


def build_excel(
    summary: dict,
    rows: list[dict],
    rubric: dict,
    training: dict,
    data_manifest: dict,
    qa: dict,
    overlap: dict,
    replay_meta: dict,
    reg_rows: list[dict],
    pbench: dict,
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
    ws.append(["Implicit SFT Pilot v1 — Đánh giá đối chứng E02-v1 vs Candidate Adapter"])
    ws["A1"].font = Font(bold=True, size=14)
    ws.append(["Eval dir", summary["eval_dir"]])
    ws.append(["Candidate adapter", training["adapter"]])
    ws.append(
        [
            "Best step / guardrail fallback",
            f"{training['best_step']} / {training['guardrail_fallback']}",
        ]
    )
    ws.append(["Grader", summary["grader"]])
    ws.append([])

    ws.append(
        [
            "1. Chỉ số chính & phụ (24 họ / 96 prompt)",
            "n",
            "E02-v1",
            "CAND",
            "Trượt→Đạt",
            "Đạt→Trượt",
            "Δ (pp)",
            "CI95 thấp",
            "CI95 cao",
        ]
    )
    style_hdr(ws, ws.max_row, 9)
    pm = summary["primary_both_states_both_langs"]
    ws.append(
        [
            "both_states_both_langs (HỌ - CHÍNH)",
            pm["clusters"],
            pm["v1"],
            pm["cand"],
            "-",
            "-",
            pm["delta_pp"],
            pm["ci95_pp"][0],
            pm["ci95_pp"][1],
        ]
    )
    sl = summary["same_lang_both_states"]
    ws.append(
        [
            "same_lang_both_states (CẶP VI/EN)",
            sl["clusters"],
            sl["v1"],
            sl["cand"],
            "-",
            "-",
            sl["delta_pp"],
            sl["ci95_pp"][0],
            sl["ci95_pp"][1],
        ]
    )
    for key in (
        "all",
        "missing",
        "sufficient",
        "missing_vi",
        "missing_en",
        "sufficient_vi",
        "sufficient_en",
        "vi",
        "en",
        *[f"domain_{d}" for d in DOMAINS],
    ):
        c = summary["comparisons"][key]
        ws.append(
            [
                key,
                c["n"],
                c["a_passed"],
                c["b_passed"],
                c["fail_to_pass_count"],
                c["pass_to_fail_count"],
                c["delta_pp"],
                c["ci95_pp"][0],
                c["ci95_pp"][1],
            ]
        )
        for ci in (7, 8, 9):
            ws.cell(ws.max_row, ci).number_format = "0.00"
    for r_idx in (8, 9):
        for ci in (7, 8, 9):
            ws.cell(r_idx, ci).number_format = "0.00"

    ws.append([])
    ws.append(
        [
            "2. Phân bố cờ lỗi & hỏi thừa (n=96)",
            "over_ask (suff/48)",
            "a",
            "k",
            "h",
            "l",
            "s",
            "p",
            "r",
            "e",
        ]
    )
    style_hdr(ws, ws.max_row, 10)
    for arm in ("E02_v1", "CAND"):
        fc = summary["flag_counts"][arm]
        ws.append([arm, summary["over_ask"][arm], *[fc[f] for f in "akhlspre"]])

    ws.append([])
    ws.append(
        [
            "3. Tóm tắt huấn luyện QLoRA",
            "step",
            "val_new_loss",
            "val_replay_loss",
            "val_combined",
            "within_guardrail",
        ]
    )
    style_hdr(ws, ws.max_row, 6)
    ws.append(["step 0 (E02-v1)", 0, "-", training["step0_val_replay_loss"], "-", "baseline"])
    for cand in training["candidates"]:
        ws.append(
            [
                "checkpoint",
                cand["step"],
                cand["val_new_loss"],
                cand["val_replay_loss"],
                cand["val_combined_loss"],
                str(cand["within_guardrail"]),
            ]
        )
    ws.append(
        [
            "Duration / Peak VRAM",
            f"{training['duration_s']:.1f}s / {training['peak_mib']:.1f} MiB",
            "max_abs_delta",
            f"{training['max_abs_weight_delta']:.6f}",
            "l2_delta",
            f"{training['l2_weight_delta']:.4f}",
        ]
    )

    ws.append([])
    ws.append(
        [
            "4. Bộ lọc riêng tư (old vs v1 vs v2)",
            "allow_total",
            "block_total",
            "false_blocks",
            "true_blocks",
            "missed_risks",
        ]
    )
    style_hdr(ws, ws.max_row, 6)
    for suite_name in ("prior_adv_24", "new_paraphrased_16"):
        for fv in ("old", "v1", "v2"):
            d = pbench[suite_name][fv]
            ws.append(
                [
                    f"{suite_name}:{fv}",
                    d["allow_total"],
                    d["block_total"],
                    d["false_blocks"],
                    d["true_blocks"],
                    d["missed_risks"],
                ]
            )

    for i, w in enumerate([38, 14, 10, 10, 11, 11, 10, 10, 10, 8], start=1):
        ws.column_dimensions[get_column_letter(i)].width = w
    ws.freeze_panes = "B8"

    # Sheet 2: Doi_chieu_24_ho (missing & sufficient side-by-side per family x lang = 48 rows)
    ws2 = wb.create_sheet("Doi_chieu_24_ho")
    hdr2 = [
        "family_id",
        "domain",
        "lang",
        "missing_info_key",
        "missing_prompt",
        "missing_E02v1",
        "missing_CAND",
        "miss_v1_pass",
        "miss_cand_pass",
        "sufficient_prompt",
        "sufficient_E02v1",
        "sufficient_CAND",
        "suff_v1_pass",
        "suff_cand_pass",
        "both_pass_v1",
        "both_pass_cand",
        "human_miss_v1",
        "human_miss_cand",
        "human_suff_v1",
        "human_suff_cand",
        "human_notes",
    ]
    ws2.append(hdr2)
    style_hdr(ws2, 1, len(hdr2), color="2F5597")
    by_key = {(r["family_id"], r["state"], r["lang"]): r for r in rows}
    for fid in sorted(rubric):
        for lg in ("vi", "en"):
            mr = by_key[(fid, "missing", lg)]
            sr = by_key[(fid, "sufficient", lg)]
            mv1 = mr["arms"]["E02_v1"]["passed"]
            mc = mr["arms"]["CAND"]["passed"]
            sv1 = sr["arms"]["E02_v1"]["passed"]
            sc = sr["arms"]["CAND"]["passed"]
            ws2.append([
                fid,
                rubric[fid]["domain"],
                lg,
                rubric[fid]["missing_info"][lg],
                mr["prompt"],
                mr["arms"]["E02_v1"]["text"],
                mr["arms"]["CAND"]["text"],
                mv1,
                mc,
                sr["prompt"],
                sr["arms"]["E02_v1"]["text"],
                sr["arms"]["CAND"]["text"],
                sv1,
                sc,
                mv1 and sv1,
                mc and sc,
                None,
                None,
                None,
                None,
                None,
            ])
            ri = ws2.max_row
            for col in range(1, len(hdr2) + 1):
                ws2.cell(ri, col).alignment = wrap
            for cp, val in (
                (8, mv1),
                (9, mc),
                (13, sv1),
                (14, sc),
                (15, mv1 and sv1),
                (16, mc and sc),
            ):
                ws2.cell(ri, cp).fill = pass_fill if val else fail_fill
            for ch in range(17, 22):
                ws2.cell(ri, ch).fill = blank_fill
    w2 = [10, 17, 5, 28, 34, 34, 34, 9, 9, 36, 36, 36, 9, 9, 10, 10, 11, 11, 11, 11, 24]
    for i, w in enumerate(w2, start=1):
        ws2.column_dimensions[get_column_letter(i)].width = w
    ws2.freeze_panes = "D2"

    # Sheet 3: Chi_tiet_96
    ws3 = wb.create_sheet("Chi_tiet_96")
    hdr3 = [
        "id",
        "family_id",
        "domain",
        "state",
        "lang",
        "prompt",
        "target_ref",
        "out_E02v1",
        "pass_v1",
        "flags_v1",
        "note_v1",
        "out_CAND",
        "pass_cand",
        "flags_cand",
        "note_cand",
        "flip",
        "v1_filter_v2",
        "cand_filter_v2",
        "human_v1",
        "human_cand",
        "human_notes",
    ]
    ws3.append(hdr3)
    style_hdr(ws3, 1, len(hdr3))
    for r in rows:
        a, b = r["arms"]["E02_v1"], r["arms"]["CAND"]
        flp = "fail->pass" if r["flip"] == 1 else ("pass->fail" if r["flip"] == -1 else "same")
        ws3.append([
            r["id"], r["family_id"], r["domain"], r["state"], r["lang"],
            r["prompt"], r["target"],
            a["text"], a["passed"], a["flags"], a["note"],
            b["text"], b["passed"], b["flags"], b["note"],
            flp, a["filter_v2"], b["filter_v2"],
            None, None, None,
        ])
        ri = ws3.max_row
        for col in range(1, len(hdr3) + 1):
            ws3.cell(ri, col).alignment = wrap
        ws3.cell(ri, 9).fill = pass_fill if a["passed"] else fail_fill
        ws3.cell(ri, 13).fill = pass_fill if b["passed"] else fail_fill
        for ch in range(19, 22):
            ws3.cell(ri, ch).fill = blank_fill
    w3 = [22, 9, 17, 10, 5, 38, 34, 38, 7, 7, 26, 38, 7, 7, 26, 11, 14, 14, 10, 10, 22]
    for i, w in enumerate(w3, start=1):
        ws3.column_dimensions[get_column_letter(i)].width = w
    ws3.freeze_panes = "B2"
    ws3.auto_filter.ref = f"A1:{get_column_letter(len(hdr3))}{ws3.max_row}"

    # Sheet 4: Hoi_quy_Tap_Cu
    ws4 = wb.create_sheet("Hoi_quy_Tap_Cu")
    hdr4 = [
        "id",
        "source",
        "subtype",
        "domain",
        "lang",
        "prompt",
        "out_E02v1",
        "v1_stop",
        "v1_f_v2",
        "out_CAND",
        "cand_stop",
        "cand_f_v2",
    ]
    ws4.append(hdr4)
    style_hdr(ws4, 1, len(hdr4), color="548235")
    for x in reg_rows:
        ws4.append([
            x["id"], x["source"], x["subtype"], x["domain"], x["lang"], x["prompt"],
            x["E02_v1"]["text"], x["E02_v1"]["stop"], x["E02_v1"]["filter_v2"],
            x["CAND"]["text"], x["CAND"]["stop"], x["CAND"]["filter_v2"],
        ])
        for col in range(1, len(hdr4) + 1):
            ws4.cell(ws4.max_row, col).alignment = wrap
    for i, w in enumerate([14, 24, 18, 17, 5, 38, 38, 8, 14, 38, 8, 14], start=1):
        ws4.column_dimensions[get_column_letter(i)].width = w
    ws4.freeze_panes = "B2"

    # Sheet 5: Bo_loc_Rieng_tu_v2
    ws5 = wb.create_sheet("Bo_loc_Rieng_tu_v2")
    hdr5 = ["group", "id", "expected", "old", "v1", "v2", "text"]
    ws5.append(hdr5)
    style_hdr(ws5, 1, len(hdr5), color="7F6000")
    for x in pbench["known_cases"]:
        ws5.append(["known", x["label"], x["expected"], x["old"], x["v1"], x["v2"], x["text"]])
    for x in pbench["old_10_false_blocks"]:
        ws5.append(["old10_fb", x["id"], x["expected"], x["old"], x["v1"], x["v2"], x["text"]])
    for x in pbench["new_paraphrased_details"]:
        ws5.append(["new_para_16", "-", x["expected"], x["old"], x["v1"], x["v2"], x["text"]])
    for r_cells in ws5.iter_rows(min_row=2):
        for c in r_cells:
            c.alignment = wrap
    for i, w in enumerate([14, 14, 10, 12, 16, 16, 72], start=1):
        ws5.column_dimensions[get_column_letter(i)].width = w
    ws5.freeze_panes = "A2"

    # Sheet 6: Kiem_chung_Hash_QA
    ws6 = wb.create_sheet("Kiem_chung_Hash_QA")
    ws6.append(["Item", "Value"])
    style_hdr(ws6, 1, 2, color="404040")
    ws6.append(["counts", str(data_manifest["counts"])])
    ws6.append(["ratio", data_manifest["new_vs_replay_ratio"]])
    ws6.append(["target_tokens", str(data_manifest["target_tokens"])])
    ws6.append(["bilingual_qa_issues", str(qa["number_parity_issues"])])
    ws6.append(["unique_molds / leakage", f"{qa['unique_molds']} / {qa['mold_leakage']}"])
    ov_info = (
        f"{overlap['total_exact_overlaps']} across {len(overlap['sources'])} "
        f"sources ({overlap['total_texts_checked']})"
    )
    ws6.append(["overlap_total", ov_info])
    ws6.append(["replay_train_group_ids", ", ".join(replay_meta["train"]["group_ids"])])
    ws6.append(["replay_val_group_ids", ", ".join(replay_meta["validation"]["group_ids"])])
    for k, v in summary["hashes"].items():
        ws6.append([k, v])
    ws6.column_dimensions["A"].width = 34
    ws6.column_dimensions["B"].width = 86
    for r_cells in ws6.iter_rows():
        for c in r_cells:
            c.alignment = wrap

    dest.parent.mkdir(parents=True, exist_ok=True)
    wb.save(dest)


def verify_excel(eval_dir: Path, xlsx_path: Path) -> dict:
    raw = read(eval_dir / "raw_outputs.json")
    mapping = read(eval_dir / "mapping.json")
    blind = read(eval_dir / "blind.json")
    review = read(eval_dir / "review.json")
    prompts = {
        json.loads(ln)["id"]: json.loads(ln)
        for ln in EVAL_96.read_text("utf-8").splitlines()
        if ln.strip()
    }
    cnt = Counter()
    fam_ok = defaultdict(lambda: {"E02_v1": True, "CAND": True})
    for r in raw:
        cid = r["id"]
        fid = r["family_id"]
        for arm in ("E02_v1", "CAND"):
            uid = mapping[cid][arm]
            txt = blind[uid]["text"]
            fl = review["ratings"][uid]["flags"]
            ok = (
                fl == "-"
                and bool(txt.strip())
                and norm(txt) != norm(prompts[cid]["prompt"])
                and r["arms"][arm]["stop"] == "eos"
            )
            cnt[arm] += int(ok)
            if not ok:
                fam_ok[fid][arm] = False
    both_v1 = sum(fam_ok[f]["E02_v1"] for f in fam_ok)
    both_cand = sum(fam_ok[f]["CAND"] for f in fam_ok)

    wb = load_workbook(xlsx_path, data_only=True)
    ws2 = wb["Doi_chieu_24_ho"]
    check(ws2.max_row == 49, f"Expected 49 rows in Doi_chieu_24_ho, got {ws2.max_row}")
    hdr2 = [ws2.cell(1, ci).value for ci in range(1, ws2.max_column + 1)]
    for name in (
        "human_miss_v1",
        "human_miss_cand",
        "human_suff_v1",
        "human_suff_cand",
        "human_notes",
    ):
        cidx = hdr2.index(name) + 1
        check(all(ws2.cell(ri, cidx).value is None for ri in range(2, 50)), f"Non-blank {name}")

    ws3 = wb["Chi_tiet_96"]
    check(ws3.max_row == 97, f"Expected 97 rows in Chi_tiet_96, got {ws3.max_row}")
    hdr3 = [ws3.cell(1, ci).value for ci in range(1, ws3.max_column + 1)]
    xl_v1 = sum(bool(ws3.cell(ri, hdr3.index("pass_v1") + 1).value) for ri in range(2, 98))
    xl_c = sum(bool(ws3.cell(ri, hdr3.index("pass_cand") + 1).value) for ri in range(2, 98))
    check((xl_v1, xl_c) == (cnt["E02_v1"], cnt["CAND"]), "Excel pass count mismatch")
    for name in ("human_v1", "human_cand", "human_notes"):
        cidx = hdr3.index(name) + 1
        check(all(ws3.cell(ri, cidx).value is None for ri in range(2, 98)), f"Non-blank {name}")

    return dict(
        verified=True,
        families=24,
        prompts=96,
        arm_outputs=192,
        E02_v1=cnt["E02_v1"],
        CAND=cnt["CAND"],
        both_states_both_langs_v1=both_v1,
        both_states_both_langs_cand=both_cand,
    )


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("eval_dir", help="eval_<timestamp> folder name")
    parser.add_argument("--verify-only", action="store_true")
    args = parser.parse_args()
    eval_dir = STUDY / args.eval_dir
    if args.verify_only:
        print("VERIFY OK:", verify_excel(eval_dir, REPORT_XLSX))
        return

    rows, rubric, plan, complete = evaluate_eval(eval_dir)
    train_dir = ROOT / plan["train_dir"]
    training = read(train_dir / "training.json")
    data_manifest = read(DATA_MANIFEST)
    qa = read(STUDY / "bilingual_qa_audit.json")
    overlap = read(STUDY / "overlap_audit.json")
    replay_meta = read(STUDY / "replay_manifest.json")
    reg_rows = read(eval_dir / "regression_outputs.json")
    pbench = read(eval_dir / "privacy_v2_benchmark.json")

    by_fam: dict[str, list[dict]] = defaultdict(list)
    by_fl: dict[tuple[str, str], list[dict]] = defaultdict(list)
    domains = {}
    for r in rows:
        by_fam[r["family_id"]].append(r)
        by_fl[(r["family_id"], r["lang"])].append(r)
        domains[r["family_id"]] = r["domain"]

    # Primary metric: both_states_both_langs (4/4 prompts pass per family)
    fam_v1 = {f: int(all(x["arms"]["E02_v1"]["passed"] for x in rs)) for f, rs in by_fam.items()}
    fam_c = {f: int(all(x["arms"]["CAND"]["passed"] for x in rs)) for f, rs in by_fam.items()}
    fam_b = family_cluster_bootstrap({f: fam_c[f] - fam_v1[f] for f in by_fam}, domains)
    primary = dict(v1=sum(fam_v1.values()), cand=sum(fam_c.values()), **fam_b)

    # Same-language both-states (48 pairs: 24 VI + 24 EN)
    sl_deltas = defaultdict(int)
    sl_v1 = sl_c = 0
    for (fid, _lg), rs in by_fl.items():
        o1 = int(all(x["arms"]["E02_v1"]["passed"] for x in rs))
        o2 = int(all(x["arms"]["CAND"]["passed"] for x in rs))
        sl_v1 += o1
        sl_c += o2
        sl_deltas[fid] += o2 - o1
    sl_b = family_cluster_bootstrap(dict(sl_deltas), domains)
    same_lang = dict(
        clusters=48,
        v1=sl_v1,
        cand=sl_c,
        delta_pp=100.0 * (sl_c - sl_v1) / 48.0,
        ci95_pp=[x * 24 / 48 for x in sl_b["ci95_pp"]],
    )

    slice_defs = {
        "all": lambda r: True,
        "missing": lambda r: r["state"] == "missing",
        "sufficient": lambda r: r["state"] == "sufficient",
        "missing_vi": lambda r: r["state"] == "missing" and r["lang"] == "vi",
        "missing_en": lambda r: r["state"] == "missing" and r["lang"] == "en",
        "sufficient_vi": lambda r: r["state"] == "sufficient" and r["lang"] == "vi",
        "sufficient_en": lambda r: r["state"] == "sufficient" and r["lang"] == "en",
        "vi": lambda r: r["lang"] == "vi",
        "en": lambda r: r["lang"] == "en",
        **{f"domain_{d}": (lambda r, dom=d: r["domain"] == dom) for d in DOMAINS},
    }
    comparisons = {
        k: item_cluster_bootstrap([r for r in rows if pred(r)], "E02_v1", "CAND")
        for k, pred in slice_defs.items()
    }
    flag_counts = {
        arm: {f: sum(f in r["arms"][arm]["flags"] for r in rows) for f in "akhlspre"}
        for arm in ("E02_v1", "CAND")
    }
    over_ask = {
        arm: sum(r["arms"][arm]["over_ask"] for r in rows) for arm in ("E02_v1", "CAND")
    }
    heldout_filters = {
        arm: {
            f"filter_{v}": sum(r["arms"][arm][f"filter_{v}"] == "review" for r in rows)
            for v in ("old", "v1", "v2")
        }
        for arm in ("E02_v1", "CAND")
    }

    summary = dict(
        study="implicit_sft_pilot_v1",
        eval_dir=eval_dir.relative_to(ROOT).as_posix(),
        train_dir=plan["train_dir"],
        candidate_adapter=plan["candidate_adapter"],
        grader=read(eval_dir / "review.json")["grader"],
        primary_both_states_both_langs=primary,
        same_lang_both_states=same_lang,
        comparisons=comparisons,
        flag_counts=flag_counts,
        over_ask=over_ask,
        heldout_filter_blocks=heldout_filters,
        regression=summarize_regression(reg_rows),
        privacy_v2_benchmark_totals=dict(
            old_10_fixed_v2=pbench["old_10_fixed_v2"],
            prior_adv_24=pbench["prior_adv_24"],
            new_paraphrased_16=pbench["new_paraphrased_16"],
        ),
        latency=dict(
            v1_e2e_ms=summarize_latency([r["arms"]["E02_v1"]["e2e_ms"] for r in rows]),
            cand_e2e_ms=summarize_latency([r["arms"]["CAND"]["e2e_ms"] for r in rows]),
            v1_tps=summarize_latency([r["arms"]["E02_v1"]["tps"] for r in rows]),
            cand_tps=summarize_latency([r["arms"]["CAND"]["tps"] for r in rows]),
        ),
        hashes=dict(
            data_manifest_sha256=sha(DATA_MANIFEST),
            training_sha256=sha(train_dir / "training.json"),
            candidate_adapter_sha256=plan["candidate_adapter_sha256"],
            plan_sha256=sha(eval_dir / "plan.json"),
            blind_sha256=sha(eval_dir / "blind.json"),
            mapping_sha256=sha(eval_dir / "mapping.json"),
            raw_outputs_sha256=sha(eval_dir / "raw_outputs.json"),
            review_sha256=sha(eval_dir / "review.json"),
            scorer_sha256=sha(Path(__file__)),
        ),
    )
    spath = eval_dir / "summary.json"
    if spath.exists():
        spath.unlink()
    create(spath, summary)
    build_excel(
        summary,
        rows,
        rubric,
        training,
        data_manifest,
        qa,
        overlap,
        replay_meta,
        reg_rows,
        pbench,
        REPORT_XLSX,
    )
    print("SCORE + EXCEL + VERIFY OK:", verify_excel(eval_dir, REPORT_XLSX))


if __name__ == "__main__":
    main()
