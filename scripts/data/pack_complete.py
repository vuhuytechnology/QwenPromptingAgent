"""Internal QA workbook and checksum-verified archive. No training export or approval step."""

import argparse
import csv
import hashlib
import json
from collections import Counter
from zipfile import ZIP_DEFLATED, ZipFile

from openpyxl import Workbook, load_workbook
from scripts.data.complete_long import CONTEXTS, FINAL, TASKS, B
from scripts.data.pack_long import height
from scripts.data.pack_long_both import TABS, cell, tab, theme
from scripts.data.pack_long_v2 import EXPLAIN, REASONS
from scripts.data.reconcile_long import digits
from scripts.data.release_complete import DST
from scripts.data.select_long import lines

from domainprompt.data.long_cases import LANGS, OLD
from domainprompt.data.phase2 import ROOT, digest, require

BOOK = DST / "review.xlsx"
QUEUE = DST / "number_review.csv"
ZIP = DST.parent / "long-v2-combined.zip"
BATCH = {
    "gemini_new": "Gemini mới",
    "codex_supplement": "Codex bổ sung",
    "long-v2-a": "Đã giữ từ A",
}
NOTES = dict(EXPLAIN, new_b="Gemini mới", supplement="Codex bổ sung")
EXCLUDED = dict(REASONS, hold_filter="Cần xem phạm vi")


def check() -> dict:
    meta = json.loads((DST / "manifest.json").read_bytes())
    for folder, table in ((ROOT, meta["inputs"]), (DST, meta["sha256"])):
        for name, sha in table.items():
            require(digest(folder / name) == sha, "checksum " + name)
    require(
        not any(
            meta[k] for k in ("approved_for_evaluation", "approved_for_training", "human_verified")
        ),
        "review-only",
    )
    return meta


def build() -> None:
    meta = check()
    rows = list(lines(DST / "candidate_pairs.jsonl"))
    outside = [r for r in lines(DST / "decisions.jsonl") if r["status"] != "retained"]
    wb = Workbook(write_only=True)
    theme(wb)
    home = tab(
        wb, "Bắt đầu", ["DomainPrompt", "long-v2-combined • Nhãn AI chờ duyệt"], [29, 104], 0, "A2"
    )
    prompts = [
        ("Phạm vi", f"{len(rows):,} cặp VI–EN. Chưa phê duyệt, huấn luyện hoặc đưa vào đánh giá."),
        (
            "Đọc theo ID",
            "Mỗi ID có hai dòng. Đối chiếu ý định, số liệu, phủ định, định dạng và mọi đính "
            "chính. Ghi nhận xét tại cột G.",
        ),
        (
            "Nhãn viết lại",
            "Phải giữ thông tin cần thiết và toàn bộ dữ liệu cần xử lý, không giải hộ hoặc tự "
            "thêm việc.",
        ),
        (
            "Nhãn hỏi lại",
            "Chỉ hỏi điều còn thiếu hoặc mâu thuẫn thực sự. Không hỏi lại dữ kiện đã được cung "
            "cấp.",
        ),
        (
            "Cột D",
            f"Có {meta['pending_numbers']} cặp cần đọc lại cách ghi số. Ưu tiên đọc các dòng có "
            "cờ trước khi duyệt.",
        ),
        (
            "Cách ghi số",
            "notation so số giữa hai bản ngữ. source_target và digits_rewrite so số trong yêu "
            "cầu gốc với nhãn viết lại.",
        ),
        (
            "Độ dài",
            "Đếm token Qwen của từng yêu cầu gốc. Short 10–63, medium 64–127, long 128–255 và "
            "extended 256–640.",
        ),
        (
            "Nguồn",
            "Lọc cột C để tách các cặp từ bản A, Gemini mới và Codex bổ sung. Trang Ngoài lô "
            "ghi ID và lý do.",
        ),
        (
            "Ghi nhận xét",
            "Lưu bản sao riêng trước khi chấm. Ghi chú trong Excel không tự cấp quyền sử dụng "
            "nhãn.",
        ),
    ]
    for i, (title, description) in enumerate(prompts, 2):
        home.row_dimensions[i].height = 42
        home.append([cell(home, title, "alt"), cell(home, description)])
    for domain, title in TABS.items():
        part = [r for r in rows if r["domain"] == domain]
        part.sort(
            key=lambda r: (
                not bool(r.get("notation_flags")),
                r["source_batch"],
                r["band"],
                r["group_id"],
            )
        )
        home.append(
            [
                cell(home, title, link=f"'{title}'!A1"),
                cell(
                    home,
                    "  •  ".join(
                        f"{BATCH[k]} {n}"
                        for k, n in sorted(Counter(r["source_batch"] for r in part).items())
                    ),
                    "label",
                ),
            ]
        )
        sheet = tab(
            wb,
            title,
            [
                "ID",
                "Bản",
                "Nguồn",
                "Cờ số",
                "Yêu cầu gốc",
                "Nhãn AI chờ duyệt",
                "Nhận xét",
                "Token",
                "Khoảng",
                "Hành động",
                "Độ khó",
                "Xử lý",
                "Chủ đề",
                "Họ",
                "Khung",
            ],
            [22, 8, 20, 20, 87, 76, 44, 10, 14, 15, 12, 25, 24, 24, 31],
            2 * len(part),
        )
        for i, r in enumerate(part):
            for j, lang in enumerate(LANGS):
                x, y = r[lang]["prompt"], r[lang]["target"]
                sheet.row_dimensions[i * 2 + j + 2].height = max(74, height(x, 68), height(y, 60))
                color = "body" if i % 2 else "alt"
                f = ", ".join(r.get("notation_flags", []))
                line = [
                    cell(sheet, v, color)
                    for v in (r["group_id"], lang.upper(), BATCH[r["source_batch"]])
                ]
                line.extend(
                    [
                        cell(sheet, f, "note" if f else color),
                        cell(sheet, x, color),
                        cell(sheet, y, "label"),
                        cell(sheet, ""),
                    ]
                )
                line.extend(
                    cell(sheet, v, color)
                    for v in (
                        r["lengths"][lang],
                        r["band"],
                        r["action"],
                        r["difficulty"],
                        NOTES[r.get("resolution", "new")],
                        r.get("subdomain", "dp25"),
                        r["family_id"],
                        r["pattern_id"],
                    )
                )
                sheet.append(line)
    sh = tab(
        wb,
        "Ngoài lô",
        ["ID", "Miền", "Nguồn", "Lý do", "Cặp đối chiếu", "Cờ", "Nhận xét"],
        [22, 26, 20, 24, 24, 40, 50],
        len(outside),
    )
    for i, r in enumerate(
        sorted(
            outside, key=lambda r: (r["source_batch"] != "gemini_new", r["status"], r["group_id"])
        ),
        2,
    ):
        sh.row_dimensions[i].height = 36
        sh.append(
            [
                cell(sh, v, "note" if j == 3 else "body")
                for j, v in enumerate(
                    [
                        r["group_id"],
                        r["domain"],
                        BATCH[r["source_batch"]],
                        EXCLUDED[r["status"]],
                        r["peer"] or "",
                        ", ".join(r["remaining"]),
                        "",
                    ]
                )
            ]
        )
    tmp = BOOK.with_suffix(".part.xlsx")
    require(not tmp.exists() and not BOOK.exists(), "preserve review workbook")
    wb.save(tmp)
    wb.close()
    tmp.rename(BOOK)


def verify() -> None:
    rows = {r["group_id"]: r for r in lines(DST / "candidate_pairs.jsonl")}
    seen = set()
    wb = load_workbook(BOOK, read_only=True)
    for title in TABS.values():
        for row in wb[title].iter_rows(min_row=2, values_only=True):
            g, lang = row[0], row[1].lower()
            r = rows[g]
            require(
                TABS[r["domain"]] == title
                and row[4] == r[lang]["prompt"]
                and row[5] == r[lang]["target"]
                and row[7] == r["lengths"][lang]
                and row[2] == BATCH[r["source_batch"]]
                and (g, lang) not in seen,
                g,
            )
            seen.add((g, lang))
    outside = {r[0] for r in wb["Ngoài lô"].iter_rows(min_row=2, values_only=True)}
    require(
        len(seen) == len(rows) * 2
        and outside
        == {r["group_id"] for r in lines(DST / "decisions.jsonl") if r["status"] != "retained"},
        "coverage",
    )
    wb.close()
    print("verified workbook", len(seen), len(outside), flush=True)


def number_reason(r: dict) -> tuple:
    if r["action"] == "rewrite":
        missing = set()
        changed = False
        for lang in LANGS:
            x = digits(r[lang]["prompt"])
            y = digits(r[lang]["target"])
            missing.update(set(x) - set(y))
            changed |= set(x) != set(y)
        if any(len(value) > 1 for value in missing):
            return 1, "Kiểm tra chuỗi từ hai chữ số chỉ có trong yêu cầu gốc"
        if changed:
            return 2, "Đối chiếu chữ số đơn lẻ giữa yêu cầu và nhãn"
        if "source_target" in r["notation_flags"] or "digits_rewrite" in r["notation_flags"]:
            return 3, "Đối chiếu số lần nhắc lại trong nhãn"
    return 4, "Đối chiếu cách ghi giữa tiếng Việt và tiếng Anh"


def number_queue() -> None:
    meta = check()
    records = {
        r["group_id"]: r for r in lines(DST / "candidate_pairs.jsonl") if r.get("notation_flags")
    }
    positions = {}
    wb = load_workbook(BOOK, read_only=True)
    for title in TABS.values():
        for i, row in enumerate(wb[title].iter_rows(min_row=2, max_col=4, values_only=True), 2):
            g, lang, _, flags = row
            require(bool(flags) == (g in records), "flag mismatch " + g)
            if g in records:
                require(
                    TABS[records[g]["domain"]] == title
                    and flags == ", ".join(records[g]["notation_flags"]),
                    g,
                )
                require((g, lang) not in positions, "repeated flag " + g)
                positions[g, lang] = i
    wb.close()
    require(len(records) == meta["pending_numbers"] == len(positions) // 2, "coverage")
    entries = []
    for g, r in records.items():
        rank, note = number_reason(r)
        vi, en = positions[g, "VI"], positions[g, "EN"]
        require(abs(vi - en) == 1 and g.startswith(("LP", "DP")), g)
        entries.append(
            (rank, TABS[r["domain"]], vi, en, g, r["action"], ", ".join(r["notation_flags"]), note)
        )
    entries.sort()
    header = ("Ưu tiên", "Trang Excel", "Dòng VI", "Dòng EN", "ID", "Hành động", "Cờ", "Cần rà")
    if not QUEUE.exists():
        with QUEUE.open("x", encoding="utf-8-sig", newline="") as f:
            csv.writer(f).writerows([header, *entries])
    with QUEUE.open(encoding="utf-8-sig", newline="") as f:
        require(
            list(csv.reader(f)) == [list(map(str, row)) for row in [header, *entries]],
            "number review CSV",
        )
    print("verified number review", Counter(x[0] for x in entries))


def package() -> None:
    check()
    share = [
        BOOK,
        QUEUE,
        DST / "candidate_pairs.jsonl",
        DST / "decisions.jsonl",
        DST / "manifest.json",
        FINAL / "manifest.json",
        FINAL / "decisions.jsonl",
        FINAL / "corrections.jsonl",
        B / "manifest.json",
        B / "summary.md",
        OLD / "sources.json",
        *sorted((OLD / "licenses").glob("*.txt")),
        ROOT / "reports/LONG_V2_COMBINED.md",
        ROOT / "reports/LONG_V2.md",
        CONTEXTS,
        TASKS,
        ROOT / "configs/datasets/long_v1.json",
        ROOT / "planning/GEMINI_NEON_LONG_V2.md",
    ]
    share.extend(
        ROOT / "scripts/data" / (n + ".py")
        for n in ("complete_long", "scan_complete", "release_complete", "pack_complete")
    )
    require(all(p.is_file() for p in share), "incomplete")
    with ZipFile(ZIP, "x", compression=ZIP_DEFLATED) as file:
        for path in share:
            file.write(path, path.relative_to(ROOT).as_posix())
    with ZipFile(ZIP) as file:
        require(
            file.testzip() is None
            and all(
                hashlib.sha256(file.read(k)).hexdigest() == digest(ROOT / k)
                for k in file.namelist()
            ),
            "archive check",
        )
    print("verified", len(share), "files", digest(ZIP))


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("mode", choices=["excel", "verify", "numbers", "package"])
    mode = parser.parse_args().mode
    if mode == "excel":
        build()
    if mode == "package":
        package()
    elif mode == "numbers":
        number_queue()
    else:
        verify()
