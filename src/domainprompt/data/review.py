"""Build an editable local review copy. Never load private benchmark prompts here."""

import json
import random

from openpyxl import Workbook
from openpyxl.formatting.rule import CellIsRule
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter
from openpyxl.worksheet.datavalidation import DataValidation

from .phase2 import ROOT, require

INK = "17324A"
SEA = "086B67"
PAPER = "EFF5F7"
CREAM = "FFF2CF"
MINT = "D8F5EA"
DISPLAY = ("train", "validation")


def fill(color: str) -> PatternFill:
    return PatternFill("solid", fgColor=color)


def grid(
    book: Workbook,
    title: str,
    columns: list,
    widths: list,
    rows: list,
    verdicts: list,
    height: int,
    freeze: str = "B2",
) -> None:
    sheet = book.create_sheet(title)
    sheet.sheet_view.showGridLines = False
    sheet.sheet_view.zoomScale = 85
    sheet.sheet_properties.pageSetUpPr.fitToPage = True
    sheet.page_setup.orientation = "landscape"
    sheet.page_setup.fitToWidth = 1
    sheet.page_setup.fitToHeight = 0
    sheet.sheet_properties.tabColor = SEA
    sheet.append(columns + ["Quyết định", "Ghi chú hoặc đề xuất sửa", "Mã người duyệt"])
    for row in rows:
        sheet.append([*row, None, None, None])
    for i, w in enumerate(widths + [18, 38, 17], 1):
        sheet.column_dimensions[get_column_letter(i)].width = w
    for r, cells in enumerate(sheet.rows, 1):
        sheet.row_dimensions[r].height = 32 if r == 1 else height
        for i, cell in enumerate(cells):
            writable = i >= len(columns)
            color = SEA if writable else INK
            cell.fill = fill(
                color if r == 1 else CREAM if writable else PAPER if r % 2 == 0 else "FFFFFF"
            )
            cell.font = Font(
                name="Calibri", size=11, bold=r == 1 or i == 0, color="FFFFFF" if r == 1 else INK
            )
            cell.alignment = Alignment(wrap_text=True, vertical="center", indent=1)
            if cell.data_type == "f":
                cell.data_type = "s"
    sheet.freeze_panes = freeze
    sheet.auto_filter.ref = sheet.dimensions
    sheet.print_title_rows = "1:1"
    val = DataValidation(type="list", formula1='"' + ",".join(verdicts) + '"', allow_blank=True)
    val.showErrorMessage = True
    val.error = "Chọn một mục trong danh sách."
    sheet.add_data_validation(val)
    col = get_column_letter(len(columns) + 1)
    area = f"{col}2:{col}{len(rows) + 1}"
    val.add(area)
    sheet.conditional_formatting.add(
        area, CellIsRule(operator="equal", formula=[f'"{verdicts[0]}"'], fill=fill(MINT))
    )


def workbook(settings: dict, screen: dict, fingerprint: str, rights: list) -> None:
    version = settings["version"]
    path = ROOT / f"reports/Phase02_Review_{version}.xlsx"
    require(not path.exists(), "review copy exists, keep reviewer edits")
    book = Workbook()
    home = book.active
    home.title = "Bắt đầu"
    home.sheet_view.showGridLines = False
    home.column_dimensions["A"].width = 26
    home.column_dimensions["B"].width = 93
    info = [
        ("DOMAINPROMPT   /   02", f"Phiếu rà soát {version}     •     36 nhóm mở     •     72 mẫu"),
        (
            "Cách ghi",
            "Điền ô vàng bằng danh sách chọn, ghi lý do khi sửa hoặc loại. Dùng mã người "
            "duyệt thay tên thật. Lưu bản riêng. Phiếu chưa cấp quyền huấn luyện hay công bố.",
        ),
        (
            "01   So cặp",
            "Làm trước khi xem nhãn. Hai yêu cầu có cùng mục tiêu và ràng buộc quyết định "
            "không? Không suy từ vài từ khóa giống nhau. Ghi rõ khi chưa đủ căn cứ.",
        ),
        (
            "02   Nhãn",
            "Rà từng ngôn ngữ và đối chiếu hai hàng cùng nhóm. Kiểm tra PII, số, phủ định, "
            "điều kiện, định dạng và ngôn ngữ. Chỉ hỏi khi thiếu dữ kiện quyết định. Loại "
            "câu trả lời hộ.",
        ),
        (
            "03   Nguồn",
            "Ghi quyết định cho phạm vi rà soát. Năm kho ngoài dự án không cung cấp mẫu cho "
            "bản này. Xem bằng chứng trong data/DATA_LICENSES.md.",
        ),
        (
            "04   Gần nhau",
            "Đối chiếu hai nhóm theo mã. Với ca chỉ có mã, chọn Chuyển kín để người chấm "
            "độc lập kiểm tra. Giữ đề và tham chiếu của test, OOD, MBPP ở khu vực riêng.",
        ),
        (
            "05   Nghiệm thu",
            "Chốt từng hạng mục sau khi có đủ bằng chứng. Mọi sửa đổi tạo revision mới. Tài "
            "liệu chi tiết ở reports/PHASE_02_DATASET_REPORT.md.",
        ),
        ("SHA-256 manifest", fingerprint),
    ]
    for i, row in enumerate(info, 1):
        home.append(row)
        home.row_dimensions[i].height = 50 if i == 1 else 66
        for cell in home[i]:
            cell.font = Font(
                name="Calibri",
                bold=i == 1 or cell.column == 1,
                size=14 if i == 1 else 12,
                color="FFFFFF" if i == 1 else INK,
            )
            cell.fill = fill(SEA if i == 1 else PAPER if i % 2 == 0 else "FFFFFF")
            cell.alignment = Alignment(wrap_text=True, vertical="center", indent=1)
    labels = []
    groups = {}
    for split in DISPLAY:
        src = ROOT / f"data/interim/{version}/{split}.jsonl"
        for line in src.read_bytes().splitlines():
            item = json.loads(line)
            require(item["domain"] != "marketing", "holdout in review")
            gid = item["group_id"]
            groups[gid] = item
            for lang in ("vi", "en"):
                pair = item[lang]
                labels.append(
                    [
                        gid + "-" + lang,
                        split,
                        pair["prompt"],
                        pair["target"],
                        "Hỏi rõ" if item["missing"] else "Viết lại",
                        item["rule"],
                        item["missing"] or "—",
                        item["domain"],
                        item["difficulty"],
                    ]
                )
    pairs = [(c["group_id"], c["group_id"]) for c in screen["controls"]]
    pairs.extend((c["left"], c["right"]) for c in screen["other_controls"])
    random.Random(settings["audit"]["seed"]).shuffle(pairs)
    controls = [
        [f"K{i:02}", groups[a]["vi"]["prompt"], groups[b]["en"]["prompt"]]
        for i, (a, b) in enumerate(pairs, 1)
    ]
    grid(
        book,
        "So cặp",
        ["Ca", "Yêu cầu A", "Yêu cầu B"],
        [10, 48, 48],
        controls,
        ["Cùng ý", "Khác ý", "Chưa rõ"],
        84,
    )
    grid(
        book,
        "Nhãn",
        [
            "Mẫu",
            "Tập",
            "Yêu cầu",
            "Đề xuất của AI",
            "Hành động",
            "Ràng buộc",
            "Còn thiếu",
            "Miền",
            "Độ khó",
        ],
        [16, 14, 37, 42, 14, 32, 24, 22, 13],
        labels,
        ["Duyệt", "Sửa", "Loại", "Chưa rõ"],
        112,
        "C2",
    )
    sources = [
        [settings["source"], version, "Nội bộ", "Chờ rà 44 nhóm về PII, quyền và chất lượng"]
    ]
    reasons = dict(
        unresolved_input_provenance="Chưa đủ hồ sơ nguồn đầu vào",
        pending_upstream_and_teacher_review="Chờ rà vi-FLAN và điều kiện teacher",
        license_review_required="Thiếu giấy phép, tiếp tục cách ly",
        evaluation_reserve_only="Chỉ đối chiếu trùng, dành riêng đánh giá",
    )
    sources.extend(
        [s["id"], s["revision"], s["license"] or "Chưa rõ", reasons[s["reason"]]] for s in rights
    )
    grid(
        book,
        "Nguồn",
        ["Nguồn", "Revision", "Khai báo", "Phạm vi đề xuất"],
        [34, 28, 17, 37],
        sources,
        ["Đồng ý", "Sửa", "Cách ly", "Chưa rõ"],
        77,
    )
    edges = {(v["left"], v["right"]): v["cosine"] for v in screen["review"]}
    for a, val in screen["nearest_across"].items():
        b = val["other"]
        if (b, a) not in edges:
            edges.setdefault((a, b), val["cosine"])
    near = []
    for (a, b), score in edges.items():
        near.append(
            [
                a,
                b,
                score,
                *[
                    groups[g]["vi"]["prompt"] if g in groups else "Chỉ mã • chuyển kín"
                    for g in (a, b)
                ],
            ]
        )
    grid(
        book,
        "Gần nhau",
        ["Nhóm A", "Nhóm B", "Cosine", "Yêu cầu A", "Yêu cầu B"],
        [15, 16, 13, 38, 38],
        near,
        ["Khác ý", "Cùng ý", "Chuyển kín", "Chưa rõ"],
        90,
        "C2",
    )
    checks = [
        ["DP-010", "Có bằng chứng về phạm vi sử dụng, PII và mã người duyệt cho từng nguồn."],
        [
            "DP-011",
            "Có kết luận cho nhãn ở cả hai ngôn ngữ, các cặp khó và ca kín. Không còn họ ý "
            "định giao nhau đã biết.",
        ],
        [
            "DP-012",
            "Đã kiểm hash, phân bố, báo cáo dò trùng, hiệu chuẩn và các ngoại lệ. Đã có xác "
            "nhận độc lập cho phần kín.",
        ],
    ]
    grid(
        book,
        "Nghiệm thu",
        ["Mã việc", "Bằng chứng cần đối chiếu"],
        [16, 76],
        checks,
        ["Đạt", "Cần sửa", "Chờ"],
        74,
    )
    with path.open("xb") as stream:
        book.save(stream)
