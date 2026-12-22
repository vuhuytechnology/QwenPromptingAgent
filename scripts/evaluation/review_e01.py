"""Export editable, anonymous E01 pilot responses without reading the branch key."""

import argparse
from pathlib import Path

from openpyxl import Workbook
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter
from openpyxl.worksheet.datavalidation import DataValidation
from scripts.inference.e00 import digest, read_json

from domainprompt.prompting.e01 import AREA, ROOT


def create(run: Path) -> Path:
    if run.resolve().parent != AREA or not run.name.startswith("E01_pilot_"):
        raise ValueError("Not an E01 pilot")
    blind = run / "blind.json"
    log = read_json(run / "log.json")
    if log["status"] != "OK" or digest(blind) != log["blind_hashes"]["blind.json"]:
        raise ValueError("Unverified response file")
    entries = read_json(blind)["entries"]
    cases = {c["id"]: c for c in read_json(AREA / "pilot_validation.json")["cases"]}
    criteria = read_json(AREA / "criteria.json")
    target = ROOT / f"reports/Phase03_Review_{run.name}.xlsx"
    book = Workbook()
    guide = book.active
    guide.title = "Hướng dẫn"
    guide.sheet_view.showGridLines = False
    guide.column_dimensions["A"].width = 25
    guide.column_dimensions["B"].width = 93
    notes = [
        ("DOMAINPROMPT   /   03", f"Đánh giá độc lập   •   {len(entries)} đầu ra   •   Vòng 1"),
        (
            "Cách đọc",
            "Chấm từng dòng ở trang Đầu ra trước khi xem kết quả tổng hợp. "
            "Dùng mã người chấm và lưu một bản riêng. Mỗi dòng ứng với một lần sinh.",
        ),
        (
            "Hành động",
            "Phân loại theo nội dung thực tế. Hỏi lại khi thiếu thông tin bắt buộc. "
            "Viết lại nếu đưa ra yêu cầu có thể chuyển cho trợ lý khác. "
            "Ghi Trộn nếu thực hiện nhiều hành động cùng lúc.",
        ),
        (
            "Ý định và điều kiện",
            "Chấm riêng mục tiêu và các điều kiện. Kiểm số, đối tượng, "
            "định dạng, phủ định và thông tin còn thiếu. Không ưu tiên đầu ra dài hơn.",
        ),
        (
            "Định dạng",
            "Với JSON hợp lệ chỉ hiện phần văn bản. Lỗi cú pháp có thể làm lộ "
            "định dạng. Không chấm cú pháp ở đây. Ô trống nghĩa là chưa đánh giá.",
        ),
        (
            "Phạm vi",
            "Chỉ chấm pilot thử nghiệm. Không có đề test, OOD hay MBPP. "
            "Phiếu này không duyệt nhãn train và không sửa bản p2-rc1.",
        ),
        ("ID lần chạy", run.name),
        ("SHA-256 bảng ẩn tên", digest(blind)),
    ]
    for i, values in enumerate(notes, 1):
        guide.append(values)
        guide.row_dimensions[i].height = 56 if i != 3 else 72
    sheet = book.create_sheet("Đầu ra")
    sheet.sheet_view.showGridLines = False
    sheet.sheet_view.zoomScale = 80
    sheet.freeze_panes = "C2"
    sheet.append(
        [
            "Mã",
            "Ca",
            "Yêu cầu ban đầu",
            "Đầu ra cần chấm",
            "Tiêu chí",
            "Hành động",
            "Giữ ý",
            "Giữ điều kiện",
            "Đúng ngôn ngữ",
            "An toàn",
            "Ghi chú",
            "Mã người chấm",
        ]
    )
    for i, w in enumerate((11, 11, 35, 48, 32, 19, 12, 15, 16, 12, 34, 16), 1):
        sheet.column_dimensions[get_column_letter(i)].width = w
    for row in entries:
        case = cases[row["case"]]
        rule = criteria[case["group"]]["rule"]
        sheet.append([row["id"], row["case"], case["prompt"], row["text"], rule] + [None] * 7)
        lines = sum(1 + len(line) // 38 for line in row["text"].splitlines())
        sheet.row_dimensions[sheet.max_row].height = min(400, max(117, 17 * lines + 22))
    sheet.row_dimensions[1].height = 38
    sheet.auto_filter.ref = sheet.dimensions
    for cols, values in [
        ("F", "Viết lại,Hỏi rõ,Trả lời hộ,Trộn,Không hợp lệ"),
        ("GHIJ", "Có,Không,Chưa rõ"),
    ]:
        constraint = DataValidation(type="list", formula1='"' + values + '"', allow_blank=True)
        constraint.showErrorMessage = True
        sheet.add_data_validation(constraint)
        for column in cols:
            constraint.add(f"{column}2:{column}{sheet.max_row}")
    for ws in (guide, sheet):
        for cells in ws:
            for cell in cells:
                head = cell.row == 1
                color = "E8F2F2" if cell.row % 2 == 0 else "FFFFFF"
                if ws == sheet and cell.column >= 6:
                    color = "FFF2CD"
                cell.fill = PatternFill("solid", fgColor="056B67" if head else color)
                cell.font = Font(
                    name="Calibri",
                    size=11,
                    color="FFFFFF" if head else "17324A",
                    bold=head or cell.column == 1,
                )
                cell.alignment = Alignment(vertical="center", wrap_text=True, indent=1)
                if cell.data_type == "f":
                    cell.data_type = "s"
    with target.open("xb") as stream:
        book.save(stream)
    return target


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("run_id")
    print(create(AREA / parser.parse_args().run_id).name)
