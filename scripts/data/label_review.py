"""Prepare a blank, paired content review. No approval or SFT export path."""

import json
from collections import defaultdict
from pathlib import Path
from random import Random

from openpyxl import Workbook, load_workbook
from openpyxl.formatting.rule import CellIsRule
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter
from openpyxl.worksheet.datavalidation import DataValidation
from scripts.data.screen_e5 import read_lines

from domainprompt.data.phase2 import ROOT, digest, require

BASE = ROOT / "data/processed/dp25-e5-both-v1"
OUTPUT = ROOT / "evaluation/human_evaluation/Phieu_duyet_nhan_dp25-e5-both-v1.xlsx"
MANIFEST = "746642ad6df4a8f3e39ed6c1b0623c93c51ffb5bda3356845b56e64a14b09f27"
PAGES = ("Chấm thử", "Còn lại")


def load_pairs() -> tuple[dict, dict]:
    require(digest(BASE / "manifest.json") == MANIFEST, "manifest drift")
    checksums = json.loads((BASE / "manifest.json").read_bytes())["files"]
    for name in ("candidate.jsonl", "review.jsonl"):
        require(digest(BASE / name) == checksums[name], name)
    info = {
        r["group_id"]: r
        for r in read_lines(BASE / "review.jsonl")
        if r["state"] == "representative" and r["qa"] == "clear" and r["origin"] == "dp25-v1"
    }
    pairs = defaultdict(dict)
    for row in read_lines(BASE / "candidate.jsonl"):
        gid, lang = row["id"].rsplit("-", 1)
        require(gid in info and lang == row["language"] and lang not in pairs[gid], gid)
        require(
            row["clarification_required"] == (info[gid]["action"] == "clarify"), gid + " action"
        )
        pairs[gid][lang] = (
            row["original_prompt"],
            row["optimized_prompt"] or row["clarification_questions"][0],
        )
    require(
        len(pairs) == 5828
        and pairs.keys() == info.keys()
        and all(set(pair) == {"vi", "en"} for pair in pairs.values()),
        "coverage",
    )
    return info, pairs


def order(info: dict) -> tuple[list, list]:
    cells = defaultdict(list)
    for gid, r in sorted(info.items()):
        cells[r["domain"], r["action"], r["difficulty"]].append(gid)
    rng = Random(42)
    first = []
    seen = set()
    for ids in sorted(cells.values(), key=lambda group: len({info[g]["pattern"] for g in group})):
        rng.shuffle(ids)
        gid = next((g for g in ids if info[g]["pattern"] not in seen), ids[0])
        first.append(gid)
        seen.add(info[gid]["pattern"])
    require(len(first) == 24, "sample cells")
    return first, sorted(info.keys() - set(first))


def header(ws, widths: list) -> None:
    ws.sheet_view.showGridLines = False
    ws.row_dimensions[1].height = 35
    for cell, width in zip(ws[1], widths, strict=True):
        ws.column_dimensions[get_column_letter(cell.column)].width = width
        cell.fill = PatternFill("solid", fgColor="15465E")
        cell.font = Font(bold=True, color="FFFFFF")
        cell.alignment = Alignment(wrap_text=True, vertical="center")


def write_book(path: Path, info: dict, pairs: dict, batches: tuple) -> None:
    book = Workbook()
    guide = book.active
    guide.title = "Hướng dẫn"
    guide.append(["DomainPrompt", "Duyệt nhãn Việt–Anh  ·  dp25-e5-both-v1"])
    header(guide, [26, 105])
    steps = [
        (
            "Bắt đầu",
            "Mở Chấm thử. Mỗi hàng là một cặp. 24 hàng đại "
            "diện cho 4 miền × 2 hành động × 3 độ khó. "
            "Trang Còn lại có 5.804 cặp khác. Mỗi ID xuất hiện đúng một lần.",
        ),
        (
            "1  ·  Hành động",
            "Đọc yêu cầu gốc. Đủ dữ kiện thì viết lại. Thiếu thông tin quyết định hoặc "
            "điều kiện xung đột thì hỏi làm rõ. Kiểm xem nhãn ở cột C có hợp lý không.",
        ),
        (
            "2  ·  Nội dung",
            "So D với E, rồi G với H. Có giữ mục tiêu, đối tượng, số, đơn vị, thứ tự, "
            "định dạng và điều cấm không? Có trả lời hộ, bịa thêm hoặc đòi dữ liệu riêng tư không?",
        ),
        (
            "3  ·  Viết lại",
            "Câu đích phải rõ hơn và tự nhiên trong ngôn ngữ gốc. Nếu gốc yêu cầu đúng "
            "3 ý và không kèm mã, đổi thành 5 ý hoặc thêm mã đều là lỗi.",
        ),
        (
            "4  ·  Hỏi lại",
            "Chỉ hỏi đúng thông tin còn thiếu. Nếu được nhờ tóm tắt tài liệu nhưng chưa "
            "có tài liệu, hãy hỏi xin nội dung. Không tự tạo bản tóm tắt.",
        ),
        (
            "5  ·  Cột F và I",
            "Chọn Đạt nếu muốn Qwen học chính câu đích này. Chọn Cần sửa nếu có thể "
            "sửa nhãn. Chọn Loại nếu ca sai phạm vi, không "
            "an toàn hoặc không thể dùng. Bỏ trống khi chưa chấm.",
        ),
        (
            "6  ·  Cột J",
            "Hai bản có cùng mục tiêu, dữ kiện và ràng buộc không? Chọn Có, Không hoặc Chưa rõ. "
            "Không yêu cầu dịch sát từng chữ.",
        ),
        (
            "7  ·  Cột K đến N",
            "Ghi lý do ở K khi cần sửa hoặc loại. L là mã người chấm, ví dụ R01. "
            "Đề xuất sửa VI, EN ở M, N nếu cần. Không ghi "
            "tên thật, thông tin riêng hoặc thay văn bản gốc.",
        ),
        (
            "Phạm vi",
            "Phiếu chỉ ghi nhận đánh giá nội dung. Không tự cấp quyền dùng cho huấn luyện, "
            "không suy rộng quyết định từ 24 cặp cho phần "
            "còn lại. Lưu mỗi người chấm một bản riêng.",
        ),
        ("Manifest SHA-256", MANIFEST),
    ]
    for i, (key, value) in enumerate(steps, 2):
        guide.append([key, value])
        guide.row_dimensions[i].height = 52
        for c in guide[i]:
            c.alignment = Alignment(vertical="center", wrap_text=True, indent=1)
            c.fill = PatternFill("solid", fgColor="EEF6F7" if i % 2 == 0 else "F7FAFD")
            c.font = Font(bold=c.column == 1, color="15465E")
    for name, ids in zip(PAGES, batches, strict=True):
        ws = book.create_sheet(name)
        ws.freeze_panes = "D2"
        ws.sheet_view.zoomScale = 75
        ws.append(
            [
                "ID cặp",
                "Miền",
                "Hành động đề xuất",
                "Yêu cầu VI",
                "Nhãn VI",
                "Chấm VI",
                "Yêu cầu EN",
                "Nhãn EN",
                "Chấm EN",
                "VI và EN cùng ý?",
                "Lý do / lỗi",
                "Mã người chấm",
                "Đề xuất sửa VI",
                "Đề xuất sửa EN",
                "Độ khó",
                "Khung",
            ]
        )
        header(ws, [18, 21, 16, 41, 44, 14, 41, 44, 14, 15, 33, 14, 41, 41, 12, 10])
        for i, g in enumerate(ids, 2):
            p = pairs[g]
            r = info[g]
            action = "Viết lại" if r["action"] == "rewrite" else "Hỏi làm rõ"
            ws.append(
                [
                    g,
                    r["domain"],
                    action,
                    *p["vi"],
                    None,
                    *p["en"],
                    None,
                    None,
                    None,
                    None,
                    None,
                    None,
                    r["difficulty"],
                    r["pattern"],
                ]
            )
            ws.row_dimensions[i].height = 125
            for col in range(1, 17):
                c = ws.cell(i, col)
                if c.value is not None:
                    c.data_type = "s"
                c.alignment = Alignment(vertical="top", wrap_text=True)
                color = (
                    "FFF2C9"
                    if col in (6, 9, 10, 11, 12, 13, 14)
                    else ("EAF5F7" if i % 2 == 0 else "F7FAFC")
                )
                c.fill = PatternFill("solid", fgColor=color)
        ws.auto_filter.ref = ws.dimensions
        for col in ("F", "I", "J"):
            values = "Có,Không,Chưa rõ" if col == "J" else "Đạt,Cần sửa,Loại"
            dv = DataValidation(type="list", formula1=f'"{values}"', allow_blank=True)
            dv.showErrorMessage = True
            dv.error = "Chọn một mục trong danh sách hoặc để trống."
            ws.add_data_validation(dv)
            area = f"{col}2:{col}{len(ids) + 1}"
            dv.add(area)
            for label, color in zip(values.split(","), ("CDF1E2", "FFDCC3", "FFC6C6"), strict=True):
                ws.conditional_formatting.add(
                    area,
                    CellIsRule(
                        operator="equal",
                        formula=[f'"{label}"'],
                        fill=PatternFill("solid", fgColor=color),
                    ),
                )
    with path.open("xb") as f:
        book.save(f)


def main() -> None:
    info, pairs = load_pairs()
    batches = order(info)
    require(not OUTPUT.exists(), "preserve existing reviews")
    OUTPUT.parent.mkdir(parents=True, exist_ok=True)
    write_book(OUTPUT, info, pairs, batches)
    saved = load_workbook(OUTPUT, read_only=True)
    try:
        for name, ids in zip(PAGES, batches, strict=True):
            for gid, row in zip(
                ids, saved[name].iter_rows(min_row=2, values_only=True), strict=True
            ):
                require(
                    row[0] == gid
                    and row[3:5] == pairs[gid]["vi"]
                    and row[6:8] == pairs[gid]["en"]
                    and row[5] is None
                    and row[8:14] == (None,) * 6,
                    gid,
                )
    finally:
        saved.close()
    print([len(b) for b in batches], digest(OUTPUT))


if __name__ == "__main__":
    main()
