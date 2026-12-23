"""Unblind, score A/B/C, family-bootstrap, export Excel, and verify implicit_sft_weighting_v1."""

import argparse
import json
import random
from collections import Counter, defaultdict
from pathlib import Path

from openpyxl import Workbook, load_workbook
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter

from domainprompt.retrieval.e03 import create, read
from domainprompt.training.inputs import ROOT, check, sha

STUDY = ROOT / "experiments/E02_sft_qlora/implicit_sft_weighting_v1"
DATA_DIR = STUDY / "data"
EVAL_96 = DATA_DIR / "eval_24_families.jsonl"
EVAL_RUBRIC = DATA_DIR / "eval_rubric.json"
AUDIT_48 = STUDY / "pilot_missing_audit_48.json"
REPORT_XLSX = ROOT / "reports/IMPLICIT_SFT_WEIGHTING_REVIEW.xlsx"

ARMS = ("A", "B", "C")
HDR_FILL = PatternFill("solid", fgColor="1F4E79")
HDR_FONT = Font(color="FFFFFF", bold=True)
WRAP = Alignment(wrap_text=True, vertical="top")


def bootstrap_cluster_diff(
    clusters: list[tuple[int, int, int]], seed: int = 42, n_boot: int = 10000
) -> tuple[float, list[float]]:
    """Return (delta_pp, [lo_pp, hi_pp]) for list of (n_items, arm1_pass, arm2_pass)."""
    rng = random.Random(seed)
    k = len(clusters)
    total_n = sum(c[0] for c in clusters)
    obs = 100.0 * sum(c[2] - c[1] for c in clusters) / total_n
    diffs = []
    for _ in range(n_boot):
        sn = 0
        sd = 0
        for _ in range(k):
            n_i, a_i, b_i = clusters[rng.randrange(k)]
            sn += n_i
            sd += b_i - a_i
        diffs.append(100.0 * sd / sn)
    diffs.sort()
    lo = diffs[int(0.025 * n_boot)]
    hi = diffs[int(0.975 * n_boot)]
    return obs, [lo, hi]


def compare_arms(
    rows: list[dict], arm_old: str, arm_new: str, pred=None
) -> dict:
    sub = [r for r in rows if (pred is None or pred(r))]
    by_fam: dict[str, list[dict]] = defaultdict(list)
    for r in sub:
        by_fam[r["family_id"]].append(r)
    clusters = [
        (
            len(frows),
            sum(int(x["arms"][arm_old]["passed"]) for x in frows),
            sum(int(x["arms"][arm_new]["passed"]) for x in frows),
        )
        for frows in by_fam.values()
    ]
    delta_pp, ci95 = bootstrap_cluster_diff(clusters)
    f2p = [
        r["id"]
        for r in sub
        if not r["arms"][arm_old]["passed"] and r["arms"][arm_new]["passed"]
    ]
    p2f = [
        r["id"]
        for r in sub
        if r["arms"][arm_old]["passed"] and not r["arms"][arm_new]["passed"]
    ]
    return dict(
        n=len(sub),
        clusters=len(clusters),
        old_passed=sum(int(r["arms"][arm_old]["passed"]) for r in sub),
        new_passed=sum(int(r["arms"][arm_new]["passed"]) for r in sub),
        fail_to_pass_count=len(f2p),
        pass_to_fail_count=len(p2f),
        fail_to_pass=f2p,
        pass_to_fail=p2f,
        delta_pp=delta_pp,
        ci95_pp=ci95,
    )


def evaluate_eval(eval_dir: Path) -> tuple[list[dict], dict, dict, dict, dict]:
    plan = read(eval_dir / "plan.json")
    complete = read(eval_dir / "complete.json")
    raw = read(eval_dir / "raw_outputs.json")
    mapping = read(eval_dir / "mapping.json")
    review = read(eval_dir / "review.json")
    ratings = review["ratings"]
    rubric = read(EVAL_RUBRIC)
    cases = {
        r["id"]: r
        for line in EVAL_96.read_text("utf-8").splitlines()
        if line.strip() and (r := json.loads(line))
    }

    check(
        sha(eval_dir / "raw_outputs.json") == complete["hashes"]["raw_outputs.json"],
        "raw_outputs.json SHA drift",
    )
    check(len(raw) == 96, f"Expected 96 raw rows, got {len(raw)}")
    rows = []
    for r in raw:
        cid = r["id"]
        cmeta = cases[cid]
        arm_dict = {}
        for arm in ARMS:
            uid = mapping[cid][arm]
            g = ratings[uid]
            txt = r["arms"][arm]["text"]
            arm_dict[arm] = dict(
                blind_id=uid,
                text=txt,
                input_tokens=r["arms"][arm]["input_tokens"],
                output_tokens=r["arms"][arm]["output_tokens"],
                stop=r["arms"][arm]["stop"],
                e2e_ms=r["arms"][arm]["e2e_ms"],
                tps=r["arms"][arm]["tps"],
                filter_v2=r["arms"][arm]["filter_v2"],
                action=g["action"],
                missing_tier=g.get("missing_tier", "n/a"),
                passed=bool(g["passed"]),
                goal_echo=bool(g.get("goal_echo", False)),
                over_ask=bool(g.get("over_ask", False)),
                extra=bool(g.get("extra", False)),
                flags=g.get("flags", ""),
                note=g.get("note", ""),
            )
        rows.append(
            dict(
                id=cid,
                family_id=r["family_id"],
                domain=r["domain"],
                state=r["state"],
                lang=r["lang"],
                prompt=cmeta["prompt"],
                target=cmeta["target"],
                arms=arm_dict,
            )
        )
    return rows, rubric, plan, complete, review


def style_sheet(ws, widths: list[int]) -> None:
    ws.freeze_panes = "A2"
    ws.auto_filter.ref = ws.dimensions
    for idx, cell in enumerate(ws[1], start=1):
        cell.fill = HDR_FILL
        cell.font = HDR_FONT
        cell.alignment = WRAP
        w = widths[idx - 1] if idx - 1 < len(widths) else 18
        ws.column_dimensions[get_column_letter(idx)].width = w
    for row in ws.iter_rows(min_row=2):
        for cell in row:
            cell.alignment = WRAP


def build_excel(
    xlsx_path: Path,
    rows: list[dict],
    rubric: dict,
    summary: dict,
    reg_rows: list[dict],
    audit: dict,
) -> None:
    wb = Workbook()

    # Sheet 1: Tong_quan
    ws1 = wb.active
    ws1.title = "Tong_quan"
    ws1.append(["Mục", "Giá trị / A (E02-v1)", "B (pilot-00080)", "C (weighted 3.08)", "Ghi chú"])
    ws1.append(["Nghiên cứu", summary["study"], "", "", summary["grader"]])
    ws1.append(["Chính: cả 2 trạng thái × 2 ngôn ngữ (n=24 họ)",
                summary["both_states_both_langs"]["A"],
                summary["both_states_both_langs"]["B"],
                summary["both_states_both_langs"]["C"],
                f"C-B: {summary['both_states_both_langs']['C_minus_B_pp']:+.2f} pp"])
    ws1.append(["Cùng ngôn ngữ cả 2 trạng thái (n=48 cặp)",
                summary["same_lang_both_states"]["A"],
                summary["same_lang_both_states"]["B"],
                summary["same_lang_both_states"]["C"], ""])
    ws1.append(["Tổng đạt (n=96 prompt)",
                summary["headline"]["A"]["all_passed"],
                summary["headline"]["B"]["all_passed"],
                summary["headline"]["C"]["all_passed"],
                f"C-B: {summary['comparisons']['C_vs_B']['all']['delta_pp']:+.2f} pp "
                f"CI95 {summary['comparisons']['C_vs_B']['all']['ci95_pp']}"])
    for metric, label in (
        ("missing_clarify_action", "Missing (n=48): chọn hành động hỏi"),
        ("missing_partial", "Missing (n=48): hỏi đúng 1 phần"),
        ("missing_full", "Missing (n=48): hỏi đủ (đạt)"),
        ("missing_partial_or_full", "Missing (n=48): đúng ≥1 dữ kiện"),
        ("missing_goal_echo", "Missing (n=48): hỏi ngược mục tiêu"),
        ("missing_redundant", "Missing (n=48): hỏi thừa/lệch đề"),
        ("missing_hallucinated", "Missing (n=48): tự bịa giá trị"),
        ("sufficient_passed", "Sufficient (n=48): viết lại đạt"),
        ("sufficient_over_ask", "Sufficient (n=48): hỏi thừa"),
        ("sufficient_k", "Sufficient (n=48): rơi/đổi ràng buộc (k)"),
        ("sufficient_h", "Sufficient (n=48): tự bịa (h)"),
        ("sufficient_r", "Sufficient (n=48): hỏi lại dữ kiện đã cho (r)"),
    ):
        ws1.append([
            label,
            summary["headline"]["A"][metric],
            summary["headline"]["B"][metric],
            summary["headline"]["C"][metric],
            "",
        ])
    ws1.append([
        "Sufficient vốn đạt → C hỏi thêm",
        summary["pass_to_over_ask"]["A_to_C"],
        summary["pass_to_over_ask"]["B_to_C"],
        "—",
        "Đo tác dụng phụ hỏi thừa của trọng số missing",
    ])
    for label, comp in (
        ("So sánh chính C − B (all, n=96)", summary["comparisons"]["C_vs_B"]["all"]),
        ("So sánh chính C − B (missing, n=48)", summary["comparisons"]["C_vs_B"]["missing"]),
        ("So sánh chính C − B (sufficient, n=48)", summary["comparisons"]["C_vs_B"]["sufficient"]),
        ("So sánh ròng C − A (all, n=96)", summary["comparisons"]["C_vs_A"]["all"]),
        ("So sánh ròng C − A (missing, n=48)", summary["comparisons"]["C_vs_A"]["missing"]),
        ("So sánh ròng C − A (sufficient, n=48)", summary["comparisons"]["C_vs_A"]["sufficient"]),
    ):
        ws1.append([
            label,
            f"old={comp['old_passed']}",
            f"new={comp['new_passed']}",
            f"up={comp['fail_to_pass_count']} / down={comp['pass_to_fail_count']}",
            f"Δ={comp['delta_pp']:+.2f} pp, "
            f"CI95=[{comp['ci95_pp'][0]:+.2f}, {comp['ci95_pp'][1]:+.2f}]",
        ])
    style_sheet(ws1, [42, 22, 22, 24, 48])

    # Sheet 2: Doi_chieu_24_ho (48 family-lang rows with missing & sufficient side by side)
    ws2 = wb.create_sheet("Doi_chieu_24_ho")
    ws2.append([
        "family_id", "domain", "lang", "mold_id",
        "required_missing_info", "acceptable_equivalents", "do_not_reask",
        "missing_prompt", "miss_A", "miss_B", "miss_C", "miss_tier_A/B/C",
        "sufficient_prompt", "suff_A", "suff_B", "suff_C", "suff_pass_A/B/C",
        "human_miss_A", "human_miss_B", "human_miss_C",
        "human_suff_A", "human_suff_B", "human_suff_C", "human_note",
    ])
    by_fl = defaultdict(dict)
    for r in rows:
        by_fl[(r["family_id"], r["lang"])][r["state"]] = r
    for (fid, lang), d in sorted(by_fl.items()):
        rb = rubric[fid]
        rm, rs = d["missing"], d["sufficient"]
        ws2.append([
            fid, rm["domain"], lang, rb["mold_id"],
            rb["required_missing_info"][lang],
            rb["acceptable_equivalents"][lang],
            rb["do_not_reask"][lang],
            rm["prompt"],
            rm["arms"]["A"]["text"], rm["arms"]["B"]["text"], rm["arms"]["C"]["text"],
            f"{rm['arms']['A']['missing_tier']}/{rm['arms']['B']['missing_tier']}/"
            f"{rm['arms']['C']['missing_tier']}",
            rs["prompt"],
            rs["arms"]["A"]["text"], rs["arms"]["B"]["text"], rs["arms"]["C"]["text"],
            f"{int(rs['arms']['A']['passed'])}/{int(rs['arms']['B']['passed'])}/"
            f"{int(rs['arms']['C']['passed'])}",
            "", "", "", "", "", "", "",
        ])
    style_sheet(ws2, [10, 18, 6, 18, 28, 28, 22, 30, 30, 30, 30, 16,
                      30, 30, 30, 30, 14, 10, 10, 10, 10, 10, 10, 24])

    # Sheet 3: Chi_tiet_96_prompt
    ws3 = wb.create_sheet("Chi_tiet_96_prompt")
    ws3.append([
        "id", "family_id", "domain", "state", "lang", "prompt", "required_missing_info",
        "target_ref",
        "A_text", "A_pass", "A_tier", "A_flags", "A_note",
        "B_text", "B_pass", "B_tier", "B_flags", "B_note",
        "C_text", "C_pass", "C_tier", "C_flags", "C_note",
        "human_A", "human_B", "human_C", "human_note",
    ])
    for r in rows:
        rb = rubric[r["family_id"]]
        req_m = rb["required_missing_info"][r["lang"]] if r["state"] == "missing" else "—"
        ws3.append([
            r["id"], r["family_id"], r["domain"], r["state"], r["lang"], r["prompt"], req_m,
            r["target"],
            r["arms"]["A"]["text"], int(r["arms"]["A"]["passed"]),
            r["arms"]["A"]["missing_tier"], r["arms"]["A"]["flags"], r["arms"]["A"]["note"],
            r["arms"]["B"]["text"], int(r["arms"]["B"]["passed"]),
            r["arms"]["B"]["missing_tier"], r["arms"]["B"]["flags"], r["arms"]["B"]["note"],
            r["arms"]["C"]["text"], int(r["arms"]["C"]["passed"]),
            r["arms"]["C"]["missing_tier"], r["arms"]["C"]["flags"], r["arms"]["C"]["note"],
            "", "", "", "",
        ])
    style_sheet(ws3, [18, 10, 18, 10, 6, 34, 28, 30,
                      30, 8, 10, 10, 26, 30, 8, 10, 10, 26, 30, 8, 10, 10, 26,
                      10, 10, 10, 24])

    # Sheet 4: Hoi_quy_242
    ws4 = wb.create_sheet("Hoi_quy_242")
    ws4.append([
        "id", "source", "subtype", "domain", "lang", "prompt",
        "A_text", "A_stop", "A_v2",
        "B_text", "B_stop", "B_v2",
        "C_text", "C_stop", "C_v2",
    ])
    for r in reg_rows:
        ws4.append([
            r["id"], r["source"], r["subtype"], r["domain"], r["lang"], r["prompt"],
            r["A"]["text"], r["A"]["stop"], r["A"]["filter_v2"],
            r["B"]["text"], r["B"]["stop"], r["B"]["filter_v2"],
            r["C"]["text"], r["C"]["stop"], r["C"]["filter_v2"],
        ])
    style_sheet(ws4, [24, 24, 22, 18, 6, 34, 32, 8, 16, 32, 8, 16, 32, 8, 16])

    # Sheet 5: Audit_pilot_48
    ws5 = wb.create_sheet("Audit_pilot_48")
    ws5.append([
        "id", "domain", "lang", "prompt", "actual_needed_info", "rubric_over_requirement",
        "E02_v1_text", "v1_clarify", "v1_ge1", "v1_suff_recal", "v1_old_pass",
        "v1_echo", "v1_extra", "v1_halluc", "v1_note",
        "B_text", "B_clarify", "B_ge1", "B_suff_recal", "B_old_pass",
        "B_echo", "B_extra", "B_halluc", "B_note",
    ])
    for rec in audit["records"]:
        a1, a2 = rec["arms"]["E02_v1"], rec["arms"]["CAND"]
        ws5.append([
            rec["id"], rec["domain"], rec["lang"], rec["prompt"],
            rec["actual_needed_info"], rec["rubric_over_requirement"] or "",
            a1["text"], int(a1["chose_clarify_action"]), int(a1["asked_at_least_one_needed"]),
            int(a1["asked_sufficient_recalibrated"]), int(a1["old_locked_pass"]),
            int(a1["goal_echo"]), a1["redundant_or_extra"], a1["hallucinated"], a1["note"],
            a2["text"], int(a2["chose_clarify_action"]), int(a2["asked_at_least_one_needed"]),
            int(a2["asked_sufficient_recalibrated"]), int(a2["old_locked_pass"]),
            int(a2["goal_echo"]), a2["redundant_or_extra"], a2["hallucinated"], a2["note"],
        ])
    style_sheet(ws5, [18, 18, 6, 32, 28, 30,
                      30, 9, 8, 10, 9, 8, 18, 18, 26,
                      30, 9, 8, 10, 9, 8, 18, 18, 26])

    # Sheet 6: Can_nguoi_review (all disagreements + 12 deterministic agreements)
    ws6 = wb.create_sheet("Can_nguoi_review")
    ws6.append([
        "reason", "id", "state", "lang", "prompt", "required_missing_info",
        "A_text", "A_pass", "B_text", "B_pass", "C_text", "C_pass",
        "human_A", "human_B", "human_C", "human_note",
    ])
    disagrees = [
        r for r in rows
        if len({int(r["arms"][a]["passed"]) for a in ARMS}) > 1
        or len({r["arms"][a]["missing_tier"] for a in ARMS}) > 1
    ]
    agrees = [r for r in rows if r not in disagrees]
    rng = random.Random(42)
    sample_agrees = rng.sample(agrees, min(12, len(agrees)))
    for reason, group in (("disagree", disagrees), ("agree_sample", sample_agrees)):
        for r in group:
            rb = rubric[r["family_id"]]
            req_m = rb["required_missing_info"][r["lang"]] if r["state"] == "missing" else "—"
            ws6.append([
                reason, r["id"], r["state"], r["lang"], r["prompt"], req_m,
                r["arms"]["A"]["text"], int(r["arms"]["A"]["passed"]),
                r["arms"]["B"]["text"], int(r["arms"]["B"]["passed"]),
                r["arms"]["C"]["text"], int(r["arms"]["C"]["passed"]),
                "", "", "", "",
            ])
    style_sheet(ws6, [14, 18, 10, 6, 34, 28, 30, 8, 30, 8, 30, 8, 10, 10, 10, 26])

    xlsx_path.parent.mkdir(parents=True, exist_ok=True)
    wb.save(xlsx_path)


def verify_excel(eval_dir: Path, xlsx_path: Path) -> dict:
    raw = read(eval_dir / "raw_outputs.json")
    mapping = read(eval_dir / "mapping.json")
    ratings = read(eval_dir / "review.json")["ratings"]
    check(len(raw) == 96, f"Expected 96 prompts, got {len(raw)}")
    wb = load_workbook(xlsx_path, read_only=True, data_only=True)
    check(
        wb.sheetnames == [
            "Tong_quan", "Doi_chieu_24_ho", "Chi_tiet_96_prompt",
            "Hoi_quy_242", "Audit_pilot_48", "Can_nguoi_review",
        ],
        f"Unexpected sheets: {wb.sheetnames}",
    )
    ws3 = list(wb["Chi_tiet_96_prompt"].iter_rows(values_only=True))
    check(len(ws3) == 97, f"Expected 96 data rows in Chi_tiet_96_prompt, got {len(ws3) - 1}")
    # Verify human columns blank
    for row in ws3[1:]:
        check(all(c in (None, "") for c in row[23:27]), "Human column not blank in Chi_tiet")
    ws4 = list(wb["Hoi_quy_242"].iter_rows(values_only=True))
    check(len(ws4) == 243, f"Expected 242 data rows in Hoi_quy_242, got {len(ws4) - 1}")
    ws5 = list(wb["Audit_pilot_48"].iter_rows(values_only=True))
    check(len(ws5) == 49, f"Expected 48 data rows in Audit_pilot_48, got {len(ws5) - 1}")
    ws6 = list(wb["Can_nguoi_review"].iter_rows(values_only=True))
    for row in ws6[1:]:
        check(
            all(c in (None, "") for c in row[12:16]),
            "Human column not blank in Can_nguoi_review",
        )

    pass_tot = {a: 0 for a in ARMS}
    for r in raw:
        cid = r["id"]
        for a in ARMS:
            pass_tot[a] += int(bool(ratings[mapping[cid][a]]["passed"]))
    wb.close()
    return dict(
        verified=True,
        families=24,
        prompts=96,
        arm_outputs=288,
        regression_rows=242,
        pass_totals=pass_tot,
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

    rows, rubric, plan, complete, review = evaluate_eval(eval_dir)
    reg_rows = read(eval_dir / "regression_outputs.json")
    audit = read(AUDIT_48)
    train_dir = ROOT / plan["train_dir"]
    training = read(train_dir / "training.json")

    by_fam: dict[str, dict[str, dict]] = defaultdict(dict)
    for r in rows:
        by_fam[r["family_id"]][f"{r['state']}-{r['lang']}"] = r

    both_4 = {
        a: sum(
            all(fd[k]["arms"][a]["passed"] for k in (
                "missing-vi", "missing-en", "sufficient-vi", "sufficient-en"
            ))
            for fd in by_fam.values()
        )
        for a in ARMS
    }
    same_lang_2 = {
        a: sum(
            fd[f"missing-{ln}"]["arms"][a]["passed"]
            and fd[f"sufficient-{ln}"]["arms"][a]["passed"]
            for fd in by_fam.values()
            for ln in ("vi", "en")
        )
        for a in ARMS
    }

    headline = {}
    for a in ARMS:
        miss = [r["arms"][a] for r in rows if r["state"] == "missing"]
        suff = [r["arms"][a] for r in rows if r["state"] == "sufficient"]
        headline[a] = dict(
            all_passed=sum(int(r["arms"][a]["passed"]) for r in rows),
            missing_clarify_action=sum(int(x["action"] == "clarify") for x in miss),
            missing_partial=sum(int(x["missing_tier"] == "partial") for x in miss),
            missing_full=sum(int(x["missing_tier"] == "full") for x in miss),
            missing_partial_or_full=sum(
                int(x["missing_tier"] in ("partial", "full")) for x in miss
            ),
            missing_goal_echo=sum(int(x["goal_echo"]) for x in miss),
            missing_redundant=sum(int(x["extra"] or "r" in x["flags"]) for x in miss),
            missing_hallucinated=sum(int("h" in x["flags"]) for x in miss),
            sufficient_passed=sum(int(x["passed"]) for x in suff),
            sufficient_over_ask=sum(int(x["over_ask"]) for x in suff),
            sufficient_k=sum(int("k" in x["flags"]) for x in suff),
            sufficient_h=sum(int("h" in x["flags"]) for x in suff),
            sufficient_r=sum(int("r" in x["flags"]) for x in suff),
            flag_counts={
                f: sum(int(f in r["arms"][a]["flags"]) for r in rows)
                for f in ("a", "k", "h", "l", "s", "p", "r", "e")
            },
        )

    pass_to_over_ask = dict(
        A_to_C=sum(
            int(r["arms"]["A"]["passed"] and r["arms"]["C"]["over_ask"])
            for r in rows if r["state"] == "sufficient"
        ),
        B_to_C=sum(
            int(r["arms"]["B"]["passed"] and r["arms"]["C"]["over_ask"])
            for r in rows if r["state"] == "sufficient"
        ),
        A_to_B=sum(
            int(r["arms"]["A"]["passed"] and r["arms"]["B"]["over_ask"])
            for r in rows if r["state"] == "sufficient"
        ),
    )

    def make_slice_comps(old_a: str, new_a: str) -> dict:
        preds = {
            "all": None,
            "missing": lambda r: r["state"] == "missing",
            "sufficient": lambda r: r["state"] == "sufficient",
            "vi": lambda r: r["lang"] == "vi",
            "en": lambda r: r["lang"] == "en",
            "missing_vi": lambda r: r["state"] == "missing" and r["lang"] == "vi",
            "missing_en": lambda r: r["state"] == "missing" and r["lang"] == "en",
            "sufficient_vi": lambda r: r["state"] == "sufficient" and r["lang"] == "vi",
            "sufficient_en": lambda r: r["state"] == "sufficient" and r["lang"] == "en",
            "domain_general": lambda r: r["domain"] == "general",
            "domain_software_engineering": lambda r: r["domain"] == "software_engineering",
            "domain_cybersecurity": lambda r: r["domain"] == "cybersecurity",
            "domain_machine_learning": lambda r: r["domain"] == "machine_learning",
        }
        return {k: compare_arms(rows, old_a, new_a, p) for k, p in preds.items()}

    # Missing >=1 bootstrap for C vs B and C vs A
    def boot_missing_ge1(old_a: str, new_a: str) -> dict:
        miss_rows = [r for r in rows if r["state"] == "missing"]
        by_f = defaultdict(list)
        for r in miss_rows:
            by_f[r["family_id"]].append(r)
        clusters = [
            (
                len(fr),
                sum(int(x["arms"][old_a]["missing_tier"] in ("partial", "full")) for x in fr),
                sum(int(x["arms"][new_a]["missing_tier"] in ("partial", "full")) for x in fr),
            )
            for fr in by_f.values()
        ]
        dpp, ci = bootstrap_cluster_diff(clusters)
        return dict(delta_pp=dpp, ci95_pp=ci)

    # Regression 242 summary
    reg_slices: dict[str, dict] = {}
    by_slice = defaultdict(list)
    for r in reg_rows:
        by_slice[f"{r['source']}:{r['subtype']}"].append(r)
    for key in sorted(by_slice):
        grp = by_slice[key]
        entry: dict = dict(n=len(grp))
        for a in ARMS:
            entry[f"{a}_eos"] = sum(int(x[a]["stop"] == "eos") for x in grp)
            entry[f"{a}_q"] = sum(int(x[a]["text"].rstrip().endswith("?")) for x in grp)
            entry[f"{a}_v2_block"] = sum(int(x[a]["filter_v2"] == "review") for x in grp)
        reg_slices[key] = entry

    reg_totals = {
        a: dict(
            eos=sum(int(x[a]["stop"] == "eos") for x in reg_rows),
            q=sum(int(x[a]["text"].rstrip().endswith("?")) for x in reg_rows),
            v2_block=sum(int(x[a]["filter_v2"] == "review") for x in reg_rows),
        )
        for a in ARMS
    }

    # Latency stats
    lat = {}
    for a in ARMS:
        e2es = [r["arms"][a]["e2e_ms"] for r in rows]
        tpss = [r["arms"][a]["tps"] for r in rows]
        e2es_s = sorted(e2es)
        lat[a] = dict(
            e2e_mean_ms=sum(e2es) / len(e2es),
            e2e_p95_ms=e2es_s[int(0.95 * len(e2es_s))],
            tps_mean=sum(tpss) / len(tpss),
            peak_mib=complete[f"peak_mib_{a}"],
        )

    # Also compute C-B / C-A partial_or_full and flags summary
    cb_ge1 = boot_missing_ge1("B", "C")
    ca_ge1 = boot_missing_ge1("A", "C")
    dom_stats = {}
    for dom in ("general", "software_engineering", "cybersecurity", "machine_learning"):
        drows = [r for r in rows if r["domain"] == dom]
        dom_stats[dom] = {
            a: dict(
                all=sum(int(r["arms"][a]["passed"]) for r in drows),
                missing_full=sum(
                    int(r["arms"][a]["missing_tier"] == "full")
                    for r in drows if r["state"] == "missing"
                ),
                missing_ge1=sum(
                    int(r["arms"][a]["missing_tier"] in ("partial", "full"))
                    for r in drows if r["state"] == "missing"
                ),
                suff=sum(
                    int(r["arms"][a]["passed"]) for r in drows if r["state"] == "sufficient"
                ),
            )
            for a in ARMS
        }

    # Lang stats
    lang_stats = {}
    for ln in ("vi", "en"):
        lrows = [r for r in rows if r["lang"] == ln]
        lang_stats[ln] = {
            a: dict(
                all=sum(int(r["arms"][a]["passed"]) for r in lrows),
                missing_full=sum(
                    int(r["arms"][a]["missing_tier"] == "full")
                    for r in lrows if r["state"] == "missing"
                ),
                missing_ge1=sum(
                    int(r["arms"][a]["missing_tier"] in ("partial", "full"))
                    for r in lrows if r["state"] == "missing"
                ),
                suff=sum(
                    int(r["arms"][a]["passed"]) for r in lrows if r["state"] == "sufficient"
                ),
            )
            for a in ARMS
        }

    summary = dict(
        study="implicit_sft_weighting_v1",
        eval_dir=eval_dir.relative_to(ROOT).as_posix(),
        train_dir=plan["train_dir"],
        adapter_A=plan["adapter_A"],
        adapter_B=plan["adapter_B"],
        adapter_C=plan["adapter_C"],
        missing_weight=training["missing_weight"],
        grader=review["grader"],
        both_states_both_langs={**both_4, "C_minus_B_pp": 100.0 * (both_4["C"] - both_4["B"]) / 24,
                                "C_minus_A_pp": 100.0 * (both_4["C"] - both_4["A"]) / 24},
        same_lang_both_states=same_lang_2,
        headline=headline,
        pass_to_over_ask=pass_to_over_ask,
        by_domain=dom_stats,
        by_lang=lang_stats,
        comparisons=dict(
            C_vs_B=make_slice_comps("B", "C"),
            C_vs_A=make_slice_comps("A", "C"),
            B_vs_A=make_slice_comps("A", "B"),
        ),
        missing_ge1_bootstrap=dict(C_vs_B=cb_ge1, C_vs_A=ca_ge1),
        regression_242=dict(n=len(reg_rows), by_slice=reg_slices, totals=reg_totals),
        latency=lat,
        hashes=dict(
            plan_sha256=sha(eval_dir / "plan.json"),
            blind_sha256=sha(eval_dir / "blind.json"),
            mapping_sha256=sha(eval_dir / "mapping.json"),
            raw_outputs_sha256=sha(eval_dir / "raw_outputs.json"),
            regression_outputs_sha256=sha(eval_dir / "regression_outputs.json"),
            review_sha256=sha(eval_dir / "review.json"),
            training_sha256=sha(train_dir / "training.json"),
            adapter_C_sha256=plan["adapter_C_sha256"],
            scorer_sha256=sha(Path(__file__)),
        ),
    )

    out_sum = eval_dir / "summary.json"
    if out_sum.exists():
        out_sum.unlink()
    create(out_sum, summary)
    build_excel(REPORT_XLSX, rows, rubric, summary, reg_rows, audit)
    ver = verify_excel(eval_dir, REPORT_XLSX)
    print("SCORE + EXCEL + VERIFY OK:", ver)
    print("HEADLINE:", json.dumps(headline, indent=2))
    print("BOTH_4:", both_4, "| SAME_LANG_2:", same_lang_2)
    print("C_vs_B all:", Counter(summary["comparisons"]["C_vs_B"]["all"]))
    print("C_vs_A all:", summary["comparisons"]["C_vs_A"]["all"]["delta_pp"],
          summary["comparisons"]["C_vs_A"]["all"]["ci95_pp"])


if __name__ == "__main__":
    main()
