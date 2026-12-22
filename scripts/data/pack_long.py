"""Create a review copy of new labels only. Never rewrite reviewer decisions."""

import json
import textwrap
from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile

from openpyxl import Workbook, load_workbook
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter
from openpyxl.worksheet.hyperlink import Hyperlink
from scripts.data.select_long import DEST, lines

from domainprompt.data.long_cases import LANGS, spec
from domainprompt.data.phase2 import ROOT, digest, require


def height(s: str, width: int) -> int:
    count = sum(max(1, len(textwrap.wrap(line, width))) for line in s.splitlines())
    return max(42, min(408, 17 * (count + 1)))


def format_sheet(sheet: object, widths: list) -> None:
    sheet.freeze_panes = "C2"
    sheet.sheet_view.showGridLines = False
    sheet.sheet_view.zoomScale = 80
    sheet.auto_filter.ref = sheet.dimensions
    for j, width in enumerate(widths, 1):
        sheet.column_dimensions[get_column_letter(j)].width = width
    sheet.row_dimensions[1].height = 30
    for cell in sheet[1]:
        cell.font = Font(name="Calibri", size=11, bold=True, color="FFFFFF")
        cell.fill = PatternFill("solid", fgColor="153D57")
        cell.alignment = Alignment(vertical="center", horizontal="center")


def workbook(path: Path, stats: dict) -> None:
    wb = Workbook()
    cover = wb.active
    cover.title = "Hướng dẫn"
    cover.append(["DomainPrompt", "long-v1 • Nhãn AI chờ duyệt"])
    cover.append(["Phạm vi", "Chỉ có 5.321 cặp mới của Codex. Không dùng để train hoặc đánh giá."])
    cover.append(
        ["Cách đọc", "Mỗi ID gồm hai dòng VI và EN. Lọc cột khoảng và hành động để xem cùng loại."]
    )
    cover.append(
        [
            "Khoảng",
            "Token Qwen. Short 10–63, medium 64–127, long 128–255, extended 256–640.",
        ]
    )
    cover.append(
        [
            "Rewrite",
            "Kiểm dữ kiện, yêu cầu mới nhất, phạm vi, phủ định và định dạng. Nhãn không giải hộ.",
        ]
    )
    cover.append(
        ["Clarify", "Chỉ một câu hỏi về dữ kiện thiếu hoặc xung đột thật sự ảnh hưởng kết quả."]
    )
    cover.append(
        [
            "Cờ sàng lọc",
            "E5 ≥ 0,97 hoặc Jaccard ≥ 0,85. Với pilot dùng 0,885 và 0,40. Không cờ vẫn cần duyệt.",
        ]
    )
    cover.append(
        [
            "Đối chiếu",
            "ID gần nhất được tính bằng E5. Dòng cũ có tiền tố DP25 nằm trong dp25-e5-both-v1.",
        ]
    )
    cover.append(
        [
            "Quyết định",
            "Ghi nhận xét ở cột cuối. Lưu bản riêng. Bảng này không tự thay đổi bất kỳ quyền nào.",
        ]
    )
    cover.append(
        [
            "Kết quả",
            f"{stats['flags_new']['any']} cặp có cờ. Bấm ID màu xanh để xem cặp gần nhất.",
        ]
    )
    cover.append(
        [
            "Thứ tự rà",
            "Ưu tiên extended, sau đó long. Đọc lại phiên bản đính chính, số liệu và phạm vi.",
        ]
    )
    format_sheet(cover, [25, 96])
    for cells in list(cover.rows)[1:]:
        cover.row_dimensions[cells[0].row].height = 46
        for cell in cells:
            cell.alignment = Alignment(wrap_text=True, vertical="center")
            cell.fill = PatternFill("solid", fgColor="E5F4F0" if cell.column == 1 else "F1F6FB")
    audit = {r["group_id"]: r for r in lines(DEST / "review.jsonl")}
    counts = {}
    for domain, title in zip(
        spec()["owners"]["codex"], ("General", "Software Engineering"), strict=True
    ):
        sheet = wb.create_sheet(title)
        sheet.append(
            [
                "ID",
                "Bản",
                "Khoảng",
                "Token",
                "Hành động",
                "Yêu cầu gốc",
                "Nhãn AI chờ duyệt",
                "Độ khó",
                "Chủ đề",
                "Cờ",
                "Gần nhất",
                "Cosine",
                "Họ",
                "Khung",
                "Nhận xét",
            ]
        )
        batch = list(lines(DEST / (domain + ".jsonl")))
        order = {"extended": 0, "long": 1, "medium": 2, "short": 3}
        batch.sort(key=lambda r: (order[r["band"]], r["group_id"]))
        positions = {row["group_id"]: 2 + 2 * idx for idx, row in enumerate(batch)}
        for i, r in enumerate(batch):
            gid = r["group_id"]
            info = audit[gid]
            for j, lang in enumerate(LANGS):
                x, y = r[lang]["prompt"], r[lang]["target"]
                sheet.append(
                    [
                        gid,
                        lang.upper(),
                        r["band"],
                        info["tokens"][lang],
                        r["action"],
                        x,
                        y,
                        r["difficulty"],
                        r["subdomain"],
                        ", ".join(info["flags"]),
                        info["nearest"],
                        round(info["cosine"], 5),
                        r["family_id"],
                        r["pattern_id"],
                        None,
                    ]
                )
                number = 2 + 2 * i + j
                sheet.row_dimensions[number].height = max(height(x, 71), height(y, 66))
                for cell in next(
                    sheet.iter_rows(min_row=number, max_row=number, min_col=1, max_col=15)
                ):
                    if cell.value is not None and isinstance(cell.value, str):
                        cell.data_type = "s"
                    cell.alignment = Alignment(wrap_text=True, vertical="top")
                    color = "EDF5FA" if i % 2 else "FFFFFF"
                    if cell.column == 7:
                        color = "E0F3ED" if i % 2 else "F1FAF6"
                    if cell.column == 10 and info["flags"]:
                        color = "FFE5B2"
                    cell.fill = PatternFill("solid", fgColor=color)
                    if cell.column == 11 and info["flags"] and info["nearest"] in positions:
                        addr = positions[info["nearest"]] + j
                        cell.hyperlink = Hyperlink(
                            ref=cell.coordinate, location=f"'{title}'!A{addr}"
                        )
                        cell.font = Font(color="0466B5", underline="single")
        counts[title] = 2 * len(batch)
        format_sheet(sheet, [21, 8, 14, 10, 15, 91, 84, 13, 17, 20, 22, 13, 24, 26, 40])
    require(sum(counts.values()) == stats["new"]["rows"], "export count")
    temp = path.with_suffix(".part.xlsx")
    require(not path.exists() and not temp.exists(), "existing workbook")
    wb.save(temp)
    wb.close()
    check = load_workbook(temp, read_only=True)
    for sheet, n in counts.items():
        require(check[sheet].max_row == n + 1, "workbook rows")
    check.close()
    temp.rename(path)


def main() -> None:
    manifest = json.loads((DEST / "manifest.json").read_bytes())
    for key, sha in manifest["sha256"].items():
        require(digest(DEST / key) == sha, key)
    summary = DEST / "summary.md"
    if not summary.exists():
        info = manifest["new"]
        body = [
            "# DomainPrompt · long-v1-codex · DP-011",
            "Nhãn AI nội bộ chờ duyệt. Chưa huấn luyện, đánh giá hoặc phê duyệt.",
            f"Đã tạo {info['pairs']} cặp, tương đương {info['rows']} mẫu. "
            f"Có {manifest['flags_new']['any']} cặp cần đối chiếu gần trùng.",
            "Mỗi dòng JSONL gồm hai bản vi và en. Xem review.xlsx để đọc nhãn. "
            "Tệp short_selection.jsonl chỉ chứa ID và thông tin nguồn của các cặp cũ.",
            "## Số cặp mới theo khoảng token",
            "| Miền | 10–63 | 64–127 | 128–255 | 256–640 |\n|---|---:|---:|---:|---:|",
        ]
        rows = [
            "| " + d + " | " + " | ".join(str(q.get(k, 0)) for k in spec()["bands"]) + " |"
            for d, q in info["by_domain"].items()
        ]
        body[-1] += "\n" + "\n".join(rows)
        body += ["## SHA-256", "\n".join(f"- {k} · {v}" for k, v in manifest["sha256"].items())]
        summary.write_text("\n\n".join(body) + "\n", encoding="utf8")
    path = DEST / "review.xlsx"
    workbook(path, manifest)
    archive = ROOT / "data/processed/long-v1-codex.zip"
    inputs = [DEST / k for k in manifest["sha256"]] + [
        DEST / "manifest.json",
        DEST / "summary.md",
        path,
        ROOT / "planning/GEMINI_NEON_LONG.md",
        ROOT / "scripts/data/pack_long.py",
    ]
    inputs += [ROOT / k for k in manifest["inputs"]]
    with ZipFile(archive, "x", compression=ZIP_DEFLATED) as z:
        for p in inputs:
            z.write(p, p.relative_to(ROOT).as_posix())
    with ZipFile(archive) as z:
        require(z.testzip() is None, "zip CRC")
    print(path.name, digest(path), archive.name, digest(archive))


if __name__ == "__main__":
    main()
