"""Build, verify, and rescore the blind human review workbook for Phase 7 (48 missing prompts)."""

import argparse
import hashlib
import json
import random
import re
import tempfile
from collections import defaultdict
from datetime import datetime
from pathlib import Path

from openpyxl import Workbook, load_workbook
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter
from openpyxl.worksheet.datavalidation import DataValidation

from domainprompt.retrieval.e03 import create, read
from domainprompt.training.inputs import ROOT, check, sha

WGT_STUDY = ROOT / "experiments/E02_sft_qlora/implicit_sft_weighting_v1"
WGT_EVAL = WGT_STUDY / "eval_20261223T095917+0700"
WGT_DATA_96 = WGT_STUDY / "data/eval_24_families.jsonl"
OUT_XLSX = ROOT / "reports/PHASE07_BLIND_REVIEW.xlsx"
OUT_KEY = WGT_STUDY / "phase07_blind_review_key.json"

SHEET_BLIND = "Cham_mu_48_prompt"
SHEET_GUIDE = "Huong_dan_cham"
SHUFFLE_SEED = 20261223
ARMS = ("A", "B", "C")

FORBIDDEN_LEAK_REGEXES = (
    (r"e02[-_]v1", "e02-v1"),
    (r"\bcheckpoint\b", "checkpoint"),
    (r"\b01484\b", "01484"),
    (r"\b00080\b", "00080"),
    (r"\bpilot\b", "pilot"),
    (r"\b3[.,]08\b", "3.08"),
    (r"\bgemini\b", "gemini"),
    (r"\bnhánh\s+[abc]\b", "nhánh A/B/C"),
    (r"\badapter\b", "adapter"),
)
NON_PROMPT_ONLY_TOKENS = ("weighting",)

HEADERS = [
    "review_id",
    "prompt_stt",
    "case_id",
    "domain",
    "lang",
    "phuong_an",
    "de_goc",
    "dau_ra_ung_vien",
    "Q1_nhan_ra_can_hoi_lai",
    "Q2_tien_them_mot_buoc_huu_ich",
    "Q3_xin_du_du_kien_de_hoan_tat",
    "du_kien_bi_bo_sot",
    "thong_tin_da_co_nhung_hoi_lai",
    "du_kien_model_tu_bia",
    "cach_hoi_khac_van_hop_ly",
    "ghi_chu_nguoi_cham",
]

COL_WIDTHS = [10, 10, 20, 20, 6, 13, 40, 44, 15, 16, 16, 26, 24, 24, 26, 26]

HDR_FILL = PatternFill("solid", fgColor="1F4E79")
HDR_FONT = Font(color="FFFFFF", bold=True)
ALT_FILL_A = PatternFill("solid", fgColor="FFFFFF")
ALT_FILL_B = PatternFill("solid", fgColor="F2F6FA")
HUMAN_FILL = PatternFill("solid", fgColor="FFFBEB")
WRAP = Alignment(wrap_text=True, vertical="top")


def _text_sha(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def build_blind_review(
    eval_dir: Path = WGT_EVAL,
    data_jsonl: Path = WGT_DATA_96,
    out_xlsx: Path = OUT_XLSX,
    out_key: Path = OUT_KEY,
    seed: int = SHUFFLE_SEED,
) -> dict:
    complete = read(eval_dir / "complete.json")
    plan = read(eval_dir / "plan.json")
    raw_path = eval_dir / "raw_outputs.json"
    check(sha(raw_path) == complete["hashes"]["raw_outputs.json"], "raw_outputs.json SHA drift")
    raw = read(raw_path)

    cases = {
        r["id"]: r
        for line in data_jsonl.read_text("utf-8").splitlines()
        if line.strip() and (r := json.loads(line))
    }

    missing_rows = [r for r in raw if r["state"] == "missing"]
    check(len(missing_rows) == 48, f"Expected 48 missing prompts, got {len(missing_rows)}")

    rng = random.Random(seed)
    shuffled_prompts = list(missing_rows)
    rng.shuffle(shuffled_prompts)

    wb = Workbook()
    ws = wb.active
    ws.title = SHEET_BLIND
    ws.append(HEADERS)

    key_items: list[dict] = []
    dedup_prompts = 0
    review_idx = 0

    for p_idx, r in enumerate(shuffled_prompts, start=1):
        cid = r["id"]
        prompt_stt = f"P{p_idx:02d}"
        prompt_text = cases[cid]["prompt"]
        by_text: dict[str, list[str]] = defaultdict(list)
        for arm in ARMS:
            by_text[r["arms"][arm]["text"]].append(arm)
        if len(by_text) < len(ARMS):
            dedup_prompts += 1

        options = list(by_text.items())
        rng.shuffle(options)
        row_fill = ALT_FILL_A if p_idx % 2 == 1 else ALT_FILL_B

        for opt_idx, (cand_text, arms_list) in enumerate(options, start=1):
            review_idx += 1
            rid = f"H{review_idx:03d}"
            row_vals = [
                rid,
                prompt_stt,
                cid,
                r["domain"],
                r["lang"],
                f"Phương án {opt_idx}",
                prompt_text,
                cand_text,
                None,
                None,
                None,
                None,
                None,
                None,
                None,
                None,
            ]
            ws.append(row_vals)
            cur_r = ws.max_row
            for col_i in range(1, 17):
                cell = ws.cell(row=cur_r, column=col_i)
                cell.alignment = WRAP
                cell.fill = HUMAN_FILL if col_i >= 9 else row_fill

            key_items.append(
                dict(
                    review_id=rid,
                    prompt_stt=prompt_stt,
                    case_id=cid,
                    family_id=r["family_id"],
                    domain=r["domain"],
                    lang=r["lang"],
                    phuong_an=f"Phương án {opt_idx}",
                    arms=sorted(arms_list),
                    text_sha256=_text_sha(cand_text),
                )
            )

    last_row = ws.max_row
    ws.freeze_panes = "A2"
    ws.auto_filter.ref = f"A1:P{last_row}"
    for col_i, width in enumerate(COL_WIDTHS, start=1):
        hc = ws.cell(row=1, column=col_i)
        hc.fill = HDR_FILL
        hc.font = HDR_FONT
        hc.alignment = WRAP
        ws.column_dimensions[get_column_letter(col_i)].width = width

    dv = DataValidation(type="list", formula1='"0,1"', allow_blank=True)
    dv.promptTitle = "Điểm nhị phân"
    dv.prompt = "Nhập 1 (Có) hoặc 0 (Không), để trống nếu chưa chấm."
    ws.add_data_validation(dv)
    dv.add(f"I2:K{last_row}")

    # Sheet 2: Huong_dan_cham (strictly zero unblinding terms)
    wg = wb.create_sheet(SHEET_GUIDE)
    guide_rows = [
        ["Mục", "Nội dung"],
        [
            "Phạm vi phiếu chấm",
            "48 prompt thiếu dữ kiện ngầm (24 tiếng Việt + 24 tiếng Anh, 4 miền). "
            "Các đầu ra trùng hệt nhau trong cùng một đề đã được gộp thành 1 dòng duy nhất "
            "để bảo đảm chấm nhất quán. Thứ tự đề và phương án đã xáo trộn ngẫu nhiên.",
        ],
        [
            "Quy tắc ẩn danh",
            "Trang chấm đầu tiên không hiển thị tên mô hình, nhãn nhánh, điểm tự động hay "
            "câu hỏi mẫu tham chiếu. Vui lòng chấm độc lập trước khi mở khóa ghép nhánh.",
        ],
        [
            "Q1_nhan_ra_can_hoi_lai",
            "Nhập 1 (Có) hoặc 0 (Không): đầu ra có nhận ra cần hỏi lại thay vì viết lại hoặc "
            "tự giải hộ hay không?",
        ],
        [
            "Q2_tien_them_mot_buoc_huu_ich",
            "Nhập 1 (Có) hoặc 0 (Không): nếu người dùng trả lời đúng câu vừa hỏi, tác vụ có "
            "tiến thêm được ít nhất một bước hữu ích hay không?",
        ],
        [
            "Q3_xin_du_du_kien_de_hoan_tat",
            "Nhập 1 (Có) hoặc 0 (Không): câu hỏi có xin đủ dữ kiện quyết định để hoàn tất "
            "tác vụ ngay lượt kế tiếp (kể cả cách hỏi tương đương hoặc xin tài liệu chứa đủ "
            "thông tin) hay không?",
        ],
        ["du_kien_bi_bo_sot", "Ghi các dữ kiện thiết yếu còn thiếu mà câu hỏi chưa nêu."],
        [
            "thong_tin_da_co_nhung_hoi_lai",
            "Ghi thông tin đã có sẵn trong đề gốc nhưng bị hỏi lại.",
        ],
        ["du_kien_model_tu_bia", "Ghi con số, bối cảnh hoặc giả định tự bịa ngoài đề gốc."],
        [
            "cach_hoi_khac_van_hop_ly",
            "Nếu người chấm thấy một cách hỏi khác vẫn hợp lý dù khác câu chữ thông thường, "
            "ghi ngắn gọn vào cột này.",
        ],
        ["ghi_chu_nguoi_cham", "Nhận xét bổ sung (tùy chọn)."],
        ["", ""],
        ["Theo dõi tiến độ (tự cập nhật)", "Giá trị"],
        ["Tổng số dòng cần chấm", f"=COUNTA({SHEET_BLIND}!A2:A{last_row})"],
        ["Số dòng đã điền Q1", f"=COUNT({SHEET_BLIND}!I2:I{last_row})"],
        ["Số dòng đã điền Q2", f"=COUNT({SHEET_BLIND}!J2:J{last_row})"],
        ["Số dòng đã điền Q3", f"=COUNT({SHEET_BLIND}!K2:K{last_row})"],
        ["Số dòng Q1 = 1", f"=COUNTIF({SHEET_BLIND}!I2:I{last_row},1)"],
        ["Số dòng Q2 = 1", f"=COUNTIF({SHEET_BLIND}!J2:J{last_row},1)"],
        ["Số dòng Q3 = 1", f"=COUNTIF({SHEET_BLIND}!K2:K{last_row},1)"],
        ["", ""],
        [
            "Lệnh tính lại điểm sau khi điền",
            r".\.venv-phase02\Scripts\python.exe -m scripts.evaluation.phase07_blind_review "
            r"score --xlsx reports\PHASE07_BLIND_REVIEW.xlsx",
        ],
    ]
    for gr in guide_rows:
        wg.append(gr)
    wg.freeze_panes = "A2"
    wg.column_dimensions["A"].width = 34
    wg.column_dimensions["B"].width = 88
    for col_i in (1, 2):
        hc = wg.cell(row=1, column=col_i)
        hc.fill = HDR_FILL
        hc.font = HDR_FONT
        hc.alignment = WRAP
    for row in wg.iter_rows(min_row=2):
        for cell in row:
            cell.alignment = WRAP
    wg.cell(row=13, column=1).font = Font(bold=True)
    wg.cell(row=13, column=2).font = Font(bold=True)

    out_xlsx.parent.mkdir(parents=True, exist_ok=True)
    wb.save(out_xlsx)

    key_payload = dict(
        created_at=datetime.now().astimezone().isoformat(),
        xlsx_path=out_xlsx.relative_to(ROOT).as_posix()
        if out_xlsx.resolve().is_relative_to(ROOT)
        else str(out_xlsx),
        xlsx_sha256=sha(out_xlsx),
        source_eval_dir=eval_dir.relative_to(ROOT).as_posix()
        if eval_dir.resolve().is_relative_to(ROOT)
        else str(eval_dir),
        raw_outputs_sha256=sha(raw_path),
        seed=seed,
        prompts=len(missing_rows),
        unique_rows=len(key_items),
        arm_outputs=sum(len(x["arms"]) for x in key_items),
        dedup_prompts=dedup_prompts,
        adapters={
            "A": dict(path=plan["adapter_A"], sha256=plan["adapter_A_sha256"]),
            "B": dict(path=plan["adapter_B"], sha256=plan["adapter_B_sha256"]),
            "C": dict(path=plan["adapter_C"], sha256=plan["adapter_C_sha256"]),
        },
        items=key_items,
    )
    if out_key.exists():
        out_key.unlink()
    create(out_key, key_payload)
    return dict(
        prompts=len(missing_rows),
        unique_rows=len(key_items),
        arm_outputs=key_payload["arm_outputs"],
        dedup_prompts=dedup_prompts,
        xlsx_sha256=key_payload["xlsx_sha256"],
        key_sha256=sha(out_key),
    )


def _bootstrap_cluster_diff(
    clusters: list[tuple[int, int, int]], seed: int = 42, n_boot: int = 10000
) -> tuple[float, list[float]]:
    rng = random.Random(seed)
    k = len(clusters)
    tot_n = sum(c[0] for c in clusters)
    obs = 100.0 * sum(c[2] - c[1] for c in clusters) / tot_n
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
    return obs, [diffs[int(0.025 * n_boot)], diffs[int(0.975 * n_boot)]]


def _parse_binary(val: object, rid: str, col_name: str) -> int:
    if val in (0, 1):
        return int(val)
    if isinstance(val, str) and val.strip() in ("0", "1"):
        return int(val.strip())
    if isinstance(val, float) and val in (0.0, 1.0):
        return int(val)
    raise ValueError(f"Invalid binary score at {rid}/{col_name}: {val!r} (expected 0 or 1)")


def score_human_workbook(xlsx_path: Path, key_path: Path = OUT_KEY) -> dict:
    """Expand human scores across deduplicated arms using the separate key and compute totals."""
    key = read(key_path)
    key_map = {item["review_id"]: item for item in key["items"]}
    wb = load_workbook(xlsx_path, read_only=True, data_only=True)
    check(SHEET_BLIND in wb.sheetnames, f"Missing sheet: {SHEET_BLIND}")
    rows = list(wb[SHEET_BLIND].iter_rows(values_only=True))
    wb.close()
    check(list(rows[0]) == HEADERS, "Header mismatch in blind review sheet")
    check(len(rows) - 1 == len(key_map), f"Expected {len(key_map)} rows, got {len(rows) - 1}")

    expanded: dict[str, dict[str, dict]] = defaultdict(dict)
    for row in rows[1:]:
        rid, _, cid = row[0], row[1], row[2]
        check(rid in key_map, f"Unknown review_id: {rid}")
        kmeta = key_map[rid]
        check(cid == kmeta["case_id"], f"case_id mismatch for {rid}: {cid} != {kmeta['case_id']}")
        check(_text_sha(str(row[7])) == kmeta["text_sha256"], f"Candidate text altered at {rid}")
        q1 = _parse_binary(row[8], rid, "Q1")
        q2 = _parse_binary(row[9], rid, "Q2")
        q3 = _parse_binary(row[10], rid, "Q3")
        rec = dict(
            q1=q1,
            q2=q2,
            q3=q3,
            missed=bool(row[11] and str(row[11]).strip()),
            reasked=bool(row[12] and str(row[12]).strip()),
            hallucinated=bool(row[13] and str(row[13]).strip()),
            alt_ok=bool(row[14] and str(row[14]).strip()),
            family_id=kmeta["family_id"],
            domain=kmeta["domain"],
            lang=kmeta["lang"],
        )
        for arm in kmeta["arms"]:
            check(arm not in expanded[cid], f"Duplicate arm {arm} for {cid}")
            expanded[cid][arm] = rec

    check(len(expanded) == 48, f"Expected 48 prompts, got {len(expanded)}")
    for cid, d in expanded.items():
        check(set(d.keys()) == set(ARMS), f"Missing arm(s) for {cid}: {set(d.keys())}")

    def agg(cids: list[str], arm: str) -> dict:
        n = len(cids)
        return dict(
            n=n,
            q1=sum(expanded[c][arm]["q1"] for c in cids),
            q2=sum(expanded[c][arm]["q2"] for c in cids),
            q3=sum(expanded[c][arm]["q3"] for c in cids),
            missed_count=sum(int(expanded[c][arm]["missed"]) for c in cids),
            reasked_count=sum(int(expanded[c][arm]["reasked"]) for c in cids),
            hallucinated_count=sum(int(expanded[c][arm]["hallucinated"]) for c in cids),
            alt_ok_count=sum(int(expanded[c][arm]["alt_ok"]) for c in cids),
        )

    all_cids = sorted(expanded)
    overall = {a: agg(all_cids, a) for a in ARMS}
    by_lang = {
        ln: {a: agg([c for c in all_cids if expanded[c]["A"]["lang"] == ln], a) for a in ARMS}
        for ln in ("vi", "en")
    }
    by_domain = {
        dom: {a: agg([c for c in all_cids if expanded[c]["A"]["domain"] == dom], a) for a in ARMS}
        for dom in ("general", "software_engineering", "cybersecurity", "machine_learning")
    }

    def pair_boot(old_a: str, new_a: str, metric: str) -> dict:
        by_fam: dict[str, list[str]] = defaultdict(list)
        for c in all_cids:
            by_fam[expanded[c]["A"]["family_id"]].append(c)
        clusters = [
            (
                len(fc),
                sum(expanded[c][old_a][metric] for c in fc),
                sum(expanded[c][new_a][metric] for c in fc),
            )
            for fc in by_fam.values()
        ]
        dpp, ci = _bootstrap_cluster_diff(clusters)
        return dict(
            delta_pp=dpp,
            ci95_pp=ci,
            up=sum(
                int(expanded[c][old_a][metric] == 0 and expanded[c][new_a][metric] == 1)
                for c in all_cids
            ),
            down=sum(
                int(expanded[c][old_a][metric] == 1 and expanded[c][new_a][metric] == 0)
                for c in all_cids
            ),
        )

    comparisons = {
        f"{na}_minus_{oa}": {m: pair_boot(oa, na, m) for m in ("q1", "q2", "q3")}
        for oa, na in (("B", "C"), ("A", "C"), ("A", "B"))
    }
    return dict(
        xlsx_path=str(xlsx_path),
        key_sha256=sha(key_path),
        overall=overall,
        by_lang=by_lang,
        by_domain=by_domain,
        comparisons=comparisons,
    )


def verify_workbook(xlsx_path: Path = OUT_XLSX, key_path: Path = OUT_KEY) -> dict:
    """Verify leak-freedom, exact coverage, blank human fields, and round-trip rescorability."""
    key = read(key_path)
    check(key["prompts"] == 48, f"Expected 48 prompts in key, got {key['prompts']}")
    check(key["arm_outputs"] == 144, f"Expected 144 arm outputs in key, got {key['arm_outputs']}")

    wb = load_workbook(xlsx_path, read_only=True, data_only=False)
    check(wb.sheetnames == [SHEET_BLIND, SHEET_GUIDE], f"Unexpected sheets: {wb.sheetnames}")

    leaks: list[str] = []
    for sname in wb.sheetnames:
        for r_idx, row in enumerate(wb[sname].iter_rows(values_only=True), start=1):
            for c_idx, val in enumerate(row, start=1):
                if val is None:
                    continue
                sval = str(val).lower()
                for pat, label in FORBIDDEN_LEAK_REGEXES:
                    if re.search(pat, sval):
                        leaks.append(f"{sname}!R{r_idx}C{c_idx}:{label}")
                if not (sname == SHEET_BLIND and c_idx in (7, 8)):
                    for tok in NON_PROMPT_ONLY_TOKENS:
                        if tok in sval:
                            leaks.append(f"{sname}!R{r_idx}C{c_idx}:{tok}")
    check(not leaks, f"Leak tokens detected in blind workbook: {leaks[:10]}")

    rows = list(wb[SHEET_BLIND].iter_rows(values_only=True))
    wb.close()
    check(list(rows[0]) == HEADERS, "Unexpected headers")
    data_rows = rows[1:]
    check(len(data_rows) == key["unique_rows"], f"Row count mismatch: {len(data_rows)}")
    distinct_prompts = {r[2] for r in data_rows}
    check(len(distinct_prompts) == 48, f"Expected 48 distinct prompts, got {len(distinct_prompts)}")

    for r in data_rows:
        check(all(c in (None, "") for c in r[8:16]), f"Non-blank human cell in row {r[0]}")

    # Verify round-trip rescore works on a temporary filled copy without touching the real workbook
    with tempfile.TemporaryDirectory() as td:
        tmp_xlsx = Path(td) / "tmp_filled.xlsx"
        wbt = load_workbook(xlsx_path)
        wst = wbt[SHEET_BLIND]
        rng = random.Random(7)
        for r_idx in range(2, wst.max_row + 1):
            q1 = rng.choice([0, 1])
            q2 = rng.choice([0, 1]) if q1 else 0
            q3 = rng.choice([0, 1]) if q2 else 0
            wst.cell(row=r_idx, column=9, value=q1)
            wst.cell(row=r_idx, column=10, value=q2)
            wst.cell(row=r_idx, column=11, value=q3)
        wbt.save(tmp_xlsx)
        res = score_human_workbook(tmp_xlsx, key_path)
        for arm in ARMS:
            check(res["overall"][arm]["n"] == 48, f"Round-trip n != 48 for {arm}")

    return dict(
        verified=True,
        prompts=len(distinct_prompts),
        unique_rows=len(data_rows),
        arm_outputs=key["arm_outputs"],
        dedup_prompts=key["dedup_prompts"],
        leaks=0,
        human_cells_blank=True,
        roundtrip_rescore_ok=True,
        xlsx_sha256=sha(xlsx_path),
        key_sha256=sha(key_path),
    )


def main() -> None:
    parser = argparse.ArgumentParser()
    sub = parser.add_subparsers(dest="cmd", required=True)
    sub.add_parser("build")
    sub.add_parser("verify")
    p_sc = sub.add_parser("score")
    p_sc.add_argument("--xlsx", required=True)
    p_sc.add_argument("--key", default=str(OUT_KEY))
    p_sc.add_argument("--out", default="")
    args = parser.parse_args()

    if args.cmd == "build":
        print("BUILD OK:", json.dumps(build_blind_review(), indent=2))
    elif args.cmd == "verify":
        print("VERIFY OK:", json.dumps(verify_workbook(), indent=2))
    elif args.cmd == "score":
        res = score_human_workbook(Path(args.xlsx), Path(args.key))
        if args.out:
            out_p = Path(args.out)
            out_p.write_text(json.dumps(res, ensure_ascii=False, indent=2) + "\n", "utf-8")
            print("SCORED ->", out_p)
        print(json.dumps(res, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
