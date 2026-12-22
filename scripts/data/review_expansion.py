"""Package the verified candidate and write a separate bilingual review workbook."""

import json
from collections import Counter, defaultdict
from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile

from openpyxl import Workbook
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter
from openpyxl.worksheet.datavalidation import DataValidation

from domainprompt.data.expansion import DEST, DOMAINS, LANGUAGES, REV
from domainprompt.data.phase2 import digest, require


def load_rows(path: Path) -> dict:
    rows = {}
    with path.open(encoding="utf-8") as f:
        for line in f:
            row = json.loads(line)
            require(row["id"] not in rows, "duplicate id")
            rows[row["id"]] = row
    return rows


def priority(pair: list[dict]) -> str:
    if max(r["dev_cosine"] for r in pair) >= 0.90:
        return "3 · Gần pilot"
    if max(r["cross_cosine"] for r in pair) >= 0.97:
        return "2 · Gần chủ đề khác"
    return "1 · Xem trước"


def header(sheet, columns: list[str], widths: list[int], freeze: str) -> None:
    sheet.freeze_panes = freeze
    sheet.append(columns)
    sheet.row_dimensions[1].height = 30
    for i, (cell, size) in enumerate(zip(sheet[1], widths, strict=True), 1):
        sheet.column_dimensions[get_column_letter(i)].width = size
        cell.fill = PatternFill("solid", fgColor="13435C")
        cell.font = Font(bold=True, color="FFFFFF")
        cell.alignment = Alignment(vertical="center", wrap_text=True)


def workbook(path: Path, sha: str) -> None:
    trace = load_rows(DEST / "lineage.jsonl")
    neighbors = load_rows(DEST / "neighbors.jsonl")
    groups = defaultdict(list)
    for t in trace.values():
        groups[t["group_id"]].append(t)
    book = Workbook()
    info = book.active
    info.title = "Hướng dẫn"
    header(
        info,
        ["DomainPrompt", REV, "Xem trước", "Gần chủ đề khác", "Gần pilot"],
        [27, 66, 16, 19, 16],
        "A2",
    )
    info.append(["Trạng thái", "Toàn bộ 10.000 cặp do AI soạn, đang chờ duyệt."])
    info.append(["Cách đọc", "Một hàng chứa hai ngôn ngữ. Cuộn sang phải để chấm."])
    info.append(["Thứ tự", "Xem trước nếu hai câu đều dưới cả hai ngưỡng."])
    info.append(["Cảnh báo", "E5 ≥ 0,90 với pilot hoặc ≥ 0,97 với chủ đề khác."])
    info.append(["Quyết định", "Kiểm mục tiêu, điều kiện, phủ định, dữ kiện, tính tự nhiên."])
    info.append(["Chưa cấp quyền", "Ghi nhận góp ý ở đây không tự động cấp quyền SFT."])
    info.append(["Manifest SHA-256", sha])
    for domain, (letter, _, _) in DOMAINS.items():
        data = {lang: load_rows(DEST / domain / lang / "optimized.jsonl") for lang in LANGUAGES}
        sheet = book.create_sheet(domain)
        header(
            sheet,
            [
                "Cặp",
                "Thứ tự",
                "Loại",
                "Khung",
                "Đầu vào VI",
                "Đề xuất VI",
                "Input EN",
                "Target EN",
                "Rà VI",
                "Rà EN",
                "Ghi chú",
                "Người rà",
                "E5 khác chủ đề",
                "ID gần nhất",
                "E5 pilot",
                "ID pilot",
                "Nguồn",
                "Định vị",
                "Độ khó",
                "Thiếu",
            ],
            [19, 22, 12, 9, 48, 48, 48, 48, 15, 15, 32, 18, 14, 22, 12, 20, 14, 32, 12, 25],
            "C2",
        )
        dv = DataValidation(type="list", formula1='"Đạt,Cần sửa,Loại"', allow_blank=True)
        dv.showErrorMessage = True
        sheet.add_data_validation(dv)
        dv.add("I2:J2501")
        counts = Counter()
        items = []
        for gid, pair in groups.items():
            if not gid.startswith("DP25-" + letter):
                continue
            require(
                len(pair) == 2
                and [t["id"] for t in pair] == [gid + "-" + lang for lang in LANGUAGES],
                "pair order",
            )
            matches = [neighbors[t["id"]] for t in pair]
            state = priority(matches)
            counts[state[0]] += 1
            close = max(matches, key=lambda r: r["cross_cosine"])
            dev = max(matches, key=lambda r: r["dev_cosine"])
            texts = []
            for lang in LANGUAGES:
                r = data[lang][gid + "-" + lang]
                texts.extend(
                    [r["original_prompt"], r["optimized_prompt"] or r["clarification_questions"][0]]
                )
            t = pair[0]
            items.append(
                [
                    gid,
                    state,
                    "clarify" if r["clarification_required"] else "rewrite",
                    t["pattern"],
                    *texts,
                    None,
                    None,
                    None,
                    None,
                    close["cross_cosine"],
                    close["nearest"],
                    dev["dev_cosine"],
                    dev["nearest_dev"],
                    t["origin"],
                    t["locator"],
                    r["difficulty"],
                    " ".join(r["missing_information"]),
                ]
            )
        require(len(items) == 2500, "sheet size")
        for i, item in enumerate(sorted(items, key=lambda a: (a[1], a[12], a[0])), 2):
            sheet.append(item)
            sheet.row_dimensions[i].height = 108
            for col in range(1, 21):
                cell = sheet.cell(i, col)
                cell.alignment = Alignment(wrap_text=True, vertical="top")
                if cell.column in (13, 15):
                    cell.number_format = "0.0000"
                if 9 <= cell.column <= 12:
                    cell.fill = PatternFill("solid", fgColor="FFF1C9")
                elif i % 2 == 0:
                    cell.fill = PatternFill("solid", fgColor="EAF4F7")
        sheet.auto_filter.ref = sheet.dimensions
        info.append([domain, "2.500 cặp", counts["1"], counts["2"], counts["3"]])
        print(domain, counts, flush=True)
    with path.open("xb") as f:
        book.save(f)


def main() -> None:
    file = DEST / "manifest.json"
    sha = digest(file)
    manifest = json.loads(file.read_bytes())
    require(not manifest["approved_for_training"], "only unapproved review files")
    for name, expected in manifest["files"].items():
        require(digest(DEST / name) == expected, name)
    archive = DEST.with_suffix(".zip")
    review = DEST.with_name(f"{REV}-review.xlsx")
    if not archive.exists():
        with ZipFile(archive, "x", compression=ZIP_DEFLATED) as z:
            for name in sorted([*manifest["files"], "manifest.json"]):
                z.write(DEST / name, f"{REV}/{name}")
    with ZipFile(archive) as z:
        require(
            z.testzip() is None and z.read(f"{REV}/manifest.json") == file.read_bytes(),
            "archive mismatch",
        )
    require(not review.exists(), "preserve existing decisions")
    workbook(review, sha)


if __name__ == "__main__":
    main()
