"""A local review copy with a separate index of excluded IDs and no automatic decisions."""

import json
from zipfile import ZIP_DEFLATED, ZipFile

from openpyxl import Workbook, load_workbook
from scripts.data.pack_long import height
from scripts.data.pack_long_both import TABS, cell, tab, theme
from scripts.data.release_long_v2 import FINAL
from scripts.data.select_long import lines

from domainprompt.data.long_cases import LANGS, OLD
from domainprompt.data.phase2 import ROOT, digest, require

BOOK = FINAL / "review.xlsx"
ARCHIVE = FINAL.parent / "long-v2-a.zip"
EXPLAIN = {
    "repaired": "Sửa số đã xác nhận",
    "gemini_patch": "Gemini sửa",
    "codex_compact": "Bản sửa rút gọn",
    "gemini_equivalent": "Gemini ghi tương đương",
    "equivalent_p95": "Tên chỉ số p95",
    "equivalent_date": "Khác cách ghi ngày",
    "unchanged": "Giữ bản cũ",
    "new": "Bổ sung",
}
REASONS = {
    "near": "Gần trùng",
    "pilot": "Gần pilot",
    "reserve": "Dự phòng",
    "hold_parent": "Giữ từ v1",
    "number_review": "Cần so số",
}


def workbook() -> None:
    meta = json.loads((FINAL / "manifest.json").read_bytes())
    for key, sha in meta["sha256"].items():
        require(digest(FINAL / key) == sha, "changed " + key)
    rows = list(lines(FINAL / "candidate_pairs.jsonl"))
    excluded = [r for r in lines(FINAL / "decisions.jsonl") if r["status"] != "retained"]
    wb = Workbook(write_only=True)
    theme(wb)
    home = tab(wb, "Bắt đầu", ["DomainPrompt", "long-v2-a  •  DP-011"], [28, 102], 0, "A2")
    for i, (tag, value) in enumerate(
        [
            (
                "Tình trạng",
                f"{len(rows)} cặp đang chờ đọc và chấm. Không được dùng để train hoặc đánh giá.",
            ),
            (
                "Đọc theo ID",
                "Mỗi ID có hai dòng VI và EN. Đối chiếu dữ kiện, đơn vị, mục tiêu và nhãn. Ghi "
                "nhận xét ở cột G.",
            ),
            (
                "Số đã sửa",
                "Ưu tiên đọc các bản sửa ở đầu từng trang. Kiểm cả ngữ cảnh và dữ kiện đã hủy.",
            ),
            (
                "Cờ còn lại",
                "notation chỉ khác cách ghi số giữa VI và EN. source_target chỉ khác số giữa "
                "đề và nhãn. Cần đọc để xác minh.",
            ),
            (
                "Danh sách loại",
                "Trang Ngoài lô chỉ có ID và lý do. Cột đối chiếu cho biết ID đại diện nếu có.",
            ),
            (
                "Phạm vi",
                "Đã có bản sửa Gemini. Đang chờ bổ sung Cybersecurity và ML. Lưu nhận xét vào "
                "bản riêng.",
            ),
        ],
        2,
    ):
        home.row_dimensions[i].height = 44
        home.append([cell(home, tag, "alt"), cell(home, value)])
    for d, title in TABS.items():
        part = [r for r in rows if r["domain"] == d]
        part.sort(
            key=lambda r: (
                r.get("resolution", "new") not in {"repaired", "codex_compact", "gemini_patch"},
                r.get("resolution", "new") != "repaired",
                r.get("resolution", "new"),
                r["group_id"],
            )
        )
        home.append(
            [cell(home, title, link=f"'{title}'!A1"), cell(home, f"{len(part)} cặp", "label")]
        )
        sh = tab(
            wb,
            title,
            [
                "ID",
                "Bản",
                "Xử lý",
                "Cờ còn lại",
                "Prompt gốc sau rà",
                "Nhãn chờ duyệt",
                "Nhận xét",
                "Token",
                "Khoảng",
                "Hành động",
                "Họ",
                "Khung",
            ],
            [20, 8, 22, 20, 87, 76, 44, 10, 14, 14, 22, 28],
            2 * len(part),
        )
        for i, r in enumerate(part):
            for j, lang in enumerate(LANGS):
                raw = r[lang]
                x, y = raw["prompt"], raw["target"]
                sh.row_dimensions[2 * i + j + 2].height = max(height(x, 68), height(y, 60), 76)
                style = "body" if i % 2 else "alt"
                flags = ", ".join(r.get("notation_flags", []))
                sh.append(
                    [
                        cell(sh, r["group_id"], style),
                        cell(sh, lang.upper(), style),
                        cell(sh, EXPLAIN[r.get("resolution", "new")], style),
                        cell(sh, flags, "note" if flags else style),
                        cell(sh, x, style),
                        cell(sh, y, "label"),
                        cell(sh, ""),
                        cell(sh, r["lengths"][lang]),
                        cell(sh, r["band"]),
                        cell(sh, r["action"]),
                        cell(sh, r["family_id"]),
                        cell(sh, r["pattern_id"]),
                    ]
                )
    sh = tab(
        wb,
        "Ngoài lô",
        ["ID", "Miền", "Lý do", "Đối chiếu", "Cờ", "Nhận xét"],
        [23, 27, 22, 24, 48, 50],
        len(excluded),
    )
    for i, r in enumerate(excluded, 2):
        sh.row_dimensions[i].height = 36
        sh.append(
            [
                cell(sh, r["group_id"]),
                cell(sh, r["domain"]),
                cell(sh, REASONS[r["status"]], "note"),
                cell(sh, r["peer"] or ""),
                cell(sh, ", ".join(r["remaining"] or r["flags"])),
                cell(sh, ""),
            ]
        )
    tmp = BOOK.with_suffix(".part.xlsx")
    require(not BOOK.exists() and not tmp.exists(), "preserve workbook")
    wb.save(tmp)
    wb.close()
    tmp.rename(BOOK)


def verify() -> None:
    rows = {r["group_id"]: r for r in lines(FINAL / "candidate_pairs.jsonl")}
    seen = set()
    wb = load_workbook(BOOK, read_only=True)
    for title in TABS.values():
        for row in wb[title].iter_rows(min_row=2, values_only=True):
            gid, lang = row[0], row[1].lower()
            item = rows[gid][lang]
            require(
                row[4] == item["prompt"] and row[5] == item["target"] and (gid, lang) not in seen,
                gid,
            )
            seen.add((gid, lang))
    excluded = {r[0] for r in wb["Ngoài lô"].iter_rows(min_row=2, values_only=True)}
    require(
        excluded
        == {r["group_id"] for r in lines(FINAL / "decisions.jsonl") if r["status"] != "retained"}
        and len(seen) == len(rows) * 2,
        "Excel",
    )
    wb.close()
    print("verified", len(seen), len(excluded), flush=True)


def package() -> None:
    files = [
        *sorted(FINAL.iterdir()),
        OLD / "sources.json",
        *sorted((OLD / "licenses").glob("*.txt")),
        ROOT / "reports/LONG_V2.md",
        ROOT / "planning/GEMINI_NEON_LONG_V2.md",
    ]
    require(all(f.is_file() for f in files), "missing")
    with ZipFile(ARCHIVE, "x", compression=ZIP_DEFLATED) as z:
        for p in files:
            z.write(p, p.relative_to(ROOT).as_posix())
    with ZipFile(ARCHIVE) as z:
        require(z.testzip() is None, "zip")
    print(digest(ARCHIVE))


if __name__ == "__main__":
    import argparse

    p = argparse.ArgumentParser()
    p.add_argument("mode", choices=["excel", "package"])
    if p.parse_args().mode == "excel":
        workbook()
        verify()
    else:
        package()
