"""Build a local bilingual reviewer workbook and a checksum-verified, review-only archive."""

import json
from collections import Counter
from pathlib import Path
from xml.etree import ElementTree as ET
from zipfile import ZIP_DEFLATED, ZipFile

from openpyxl import Workbook
from openpyxl.cell import WriteOnlyCell
from openpyxl.styles import Alignment, Font, NamedStyle, PatternFill
from openpyxl.utils import get_column_letter
from openpyxl.worksheet.hyperlink import Hyperlink
from scripts.data.pack_long import height
from scripts.data.review_long_both import OBSERVED, OUT, STATES
from scripts.data.select_long import lines

from domainprompt.data.long_cases import LANGS, OLD
from domainprompt.data.phase2 import ROOT, digest, require

BOOK = OUT / "review.xlsx"
ARCHIVE = OUT.parent / "long-v1-review.zip"
STAGE = dict(hold="Tạm giữ", numbers="So số liệu", similar="So trùng", read="Đọc nhãn")
TABS = dict(
    general="General",
    software_engineering="Software",
    cybersecurity="Cybersecurity",
    machine_learning="ML",
)
NAMES = dict(
    special="Token chat",
    pii_rule="Chuỗi nhạy cảm?",
    domain_rule="Chủ đề?",
    digits_vi_en="Số VI/EN",
    digits_rewrite="Số trước/sau",
    multi_digit="Số nhiều chữ số",
    confirmed_gap="Đã thấy lệch",
    e5="E5",
    lexical="Trigram",
    pilot="Pilot",
    exact_prompt="Trùng đề",
    exact_target="Trùng nhãn",
)
NS = "{http://schemas.openxmlformats.org/spreadsheetml/2006/main}"


def theme(wb: Workbook) -> None:
    for name, bg, fg in [
        ("top", "143C54", "FFFFFF"),
        ("body", "FFFFFF", "17354C"),
        ("alt", "EFF5F8", "17354C"),
        ("label", "E5F5EE", "16483B"),
        ("note", "FFF1D8", "794A13"),
        ("link", "E9F2FC", "0B59A1"),
        ("hold", "FFE8E6", "832F29"),
    ]:
        style = NamedStyle(name=name)
        style.font = Font(
            name="Calibri",
            size=11,
            color=fg,
            bold=name == "top",
            underline="single" if name == "link" else None,
        )
        style.fill = PatternFill("solid", fgColor=bg)
        style.alignment = Alignment(vertical="top", wrap_text=True)
        wb.add_named_style(style)


def cell(sh: object, value: object, style: str = "body", link: str = "") -> object:
    c = WriteOnlyCell(sh, value=value)
    if isinstance(value, str):
        c.data_type = "s"
    c.style = "link" if link else style
    if link:
        c.hyperlink = Hyperlink(ref="A1", location=link)
    return c


def tab(wb: Workbook, name: str, headers: list, widths: list, n: int, freeze: str = "C2") -> object:
    sh = wb.create_sheet(name)
    sh.freeze_panes = freeze
    sh.sheet_view.showGridLines = False
    sh.sheet_view.zoomScale = 80
    for j, w in enumerate(widths, 1):
        sh.column_dimensions[get_column_letter(j)].width = w
    sh.row_dimensions[1].height = 34
    if n:
        sh.auto_filter.ref = f"A1:{get_column_letter(len(headers))}{n + 1}"
    sh.append([cell(sh, x, "top") for x in headers])
    return sh


def priority(r: dict) -> tuple:
    return (
        r["group_id"] not in OBSERVED,
        "multi_digit" not in r["flags"],
        "pilot" not in r["flags"],
        STATES.index(r["state"]),
        r["component"],
        r["group_id"],
    )


def workbook() -> None:
    meta = json.loads((OUT / "manifest.json").read_bytes())
    for key, sha in meta["sha256"].items():
        require(digest(OUT / key) == sha, "changed " + key)
    rows = list(lines(OUT / "review.jsonl"))
    content = {r["group_id"]: r for r in lines(OUT / "pending_review.jsonl")}
    require(set(content) == {r["group_id"] for r in rows if r["state"] != "hold"}, "mask")
    pages = {
        name: sorted([r for r in rows if r["domain"] == d and r["state"] != "hold"], key=priority)
        for d, name in TABS.items()
    }
    held = sorted(
        [r for r in rows if r["state"] == "hold"],
        key=lambda r: ("special" not in r["flags"], r["group_id"]),
    )
    addr = {
        r["group_id"]: (page, i * 2 + 2) for page, part in pages.items() for i, r in enumerate(part)
    }
    addr.update({r["group_id"]: ("Giữ", i + 2) for i, r in enumerate(held)})

    def go(g: str, offset: int = 0) -> str:
        title, row = addr[g]
        return f"'{title}'!A{row + (offset if title != 'Giữ' else 0)}"

    wb = Workbook(write_only=True)
    theme(wb)
    home = tab(wb, "Bắt đầu", ["DomainPrompt", "long-v1-review  •  DP-011"], [28, 105], 0, "A2")
    info = [
        ("Phạm vi", "15.000 cặp, mỗi cặp có bản Việt và Anh. Toàn bộ nhãn đang chờ người duyệt."),
        (
            "Cách đọc",
            "Chọn miền. Mỗi ID có hai dòng. Đọc đề và nhãn, so hai bản rồi ghi nhận xét ở cột I.",
        ),
        (
            "Cờ",
            "Các cờ có thể chồng nhau. Màu xanh là liên kết đến ID gần nhất. Gỡ bộ lọc trước "
            "khi bấm.",
        ),
        ("Chưa có cờ", "Vẫn cần rà đúng ý, đúng hành động, dữ kiện, phủ định và định dạng."),
        (
            "Số VI/EN",
            "Đối chiếu số giữa hai bản. Số viết bằng chữ hoặc số thứ tự cũng có thể gây cờ.",
        ),
        (
            "Số trước/sau",
            "So dữ kiện với nhãn viết lại. Chú ý số đã bị hủy, giờ nhắn, mã phiếu và p95.",
        ),
        (
            "So trùng",
            "Kiểm mức gần nghĩa trong cùng họ và khác họ trước khi chia tập. E5 ≥ 0,97 hoặc "
            "trigram ≥ 0,85.",
        ),
        (
            "Pilot",
            "Đã gần ca thăm dò theo E5 ≥ 0,885 hoặc trigram ≥ 0,40. Cần tách khỏi đánh giá độc "
            "lập.",
        ),
        (
            "Giữ",
            "Tạm ẩn nội dung có token chat, từ khóa chủ đề hoặc chuỗi cần xác minh. Chỉ hiển "
            "thị ID và cờ.",
        ),
        (
            "Quyền sử dụng",
            "Không huấn luyện hoặc đánh giá. Lưu nhận xét vào bản riêng. Không sắp xếp lại các "
            "hàng có liên kết.",
        ),
    ]
    cursor = 1
    for label, desc in info:
        cursor += 1
        home.row_dimensions[cursor].height = 39
        home.append([cell(home, label, "alt"), cell(home, desc)])
    for code, note in OBSERVED.items():
        cursor += 1
        home.row_dimensions[cursor].height = 36
        home.append([cell(home, code, link=go(code)), cell(home, note, "note")])
    for title, part in {**pages, "Giữ": held}.items():
        cursor += 1
        home.row_dimensions[cursor].height = 32
        states = Counter(r["state"] for r in part)
        home.append(
            [
                cell(home, title, link=f"'{title}'!A1"),
                cell(
                    home,
                    " • ".join(
                        [str(len(part)) + " cặp"] + [f"{STAGE[k]} {v}" for k, v in states.items()]
                    ),
                    "label",
                ),
            ]
        )
    hold = tab(
        wb,
        "Giữ",
        ["ID", "Miền", "Lý do tạm giữ", "Cờ bổ sung", "Nhận xét"],
        [23, 24, 30, 68, 48],
        len(held),
    )
    for i, r in enumerate(held, 2):
        hold.row_dimensions[i].height = 39
        reasons = {"special", "domain_rule", "pii_rule"}
        hold.append(
            [
                cell(hold, r["group_id"]),
                cell(hold, r["domain"]),
                cell(hold, ", ".join(NAMES[k] for k in r["flags"] if k in reasons), "hold"),
                cell(hold, ", ".join(NAMES[k] for k in r["flags"] if k not in reasons)),
                cell(hold, ""),
            ]
        )
    for title, part in pages.items():
        sh = tab(
            wb,
            title,
            [
                "ID",
                "Bản",
                "Việc rà",
                "Cờ",
                "Yêu cầu gốc",
                "Nhãn AI chờ duyệt",
                "Gần nhất",
                "Cosine",
                "Nhận xét",
                "Khoảng",
                "Token",
                "Hành động",
                "Độ khó",
                "Nguồn",
                "Họ",
                "Khung",
                "Pilot có cờ",
                "Cụm",
                "Số ID",
            ],
            [21, 8, 15, 21, 86, 76, 21, 11, 46, 13, 9, 12, 12, 17, 22, 25, 17, 20, 9],
            len(part) * 2,
        )
        for i, r in enumerate(part):
            g = r["group_id"]
            peer = r["nearest"]
            style = "alt" if i % 2 else "body"
            for j, lang in enumerate(LANGS):
                raw = content[g][lang]
                x, y = raw["prompt"], raw["target"]
                sh.row_dimensions[i * 2 + j + 2].height = max(90, height(x, 68), height(y, 60))
                base = [g, lang.upper(), STAGE[r["state"]]]
                cells = [cell(sh, v, style) for v in base]
                cells.extend(
                    [
                        cell(
                            sh,
                            ", ".join(NAMES[f] for f in r["flags"]),
                            "note" if r["flags"] else style,
                        ),
                        cell(sh, x, style),
                        cell(sh, y, "label"),
                        cell(sh, peer, style, go(peer, j) if "e5" in r["flags"] else ""),
                    ]
                )
                cells.extend(
                    cell(sh, v, style)
                    for v in [
                        round(r["cosine"], 5),
                        r["note"] or "",
                        r["band"],
                        r["lengths"][lang],
                        r["action"],
                        r["difficulty"],
                        r["batch"],
                        r["family_id"],
                        r["pattern_id"],
                        r["pilot_id"] if "pilot" in r["flags"] else "",
                        r["component"],
                        r["component_size"],
                    ]
                )
                sh.append(cells)
    tmp = BOOK.with_suffix(".part.xlsx")
    require(not tmp.exists() and not BOOK.exists(), "existing book")
    wb.save(tmp)
    wb.close()
    tmp.rename(BOOK)
    print("workbook", len(content), len(held), flush=True)


def verify_book() -> None:
    """Check all 30,000 row assignments, links, text round trips and hold exclusions."""
    content = {r["group_id"]: r for r in lines(OUT / "pending_review.jsonl")}
    held = {r["group_id"] for r in lines(OUT / "hold_ids.jsonl")}
    lookup = {}
    links = []
    audited = set()
    with ZipFile(BOOK) as z:
        require(z.testzip() is None, "book CRC")
        for idx, name in enumerate(["Bắt đầu", "Giữ", *TABS.values()], 1):
            with z.open(f"xl/worksheets/sheet{idx}.xml") as f:
                for _, el in ET.iterparse(f, events=("end",)):
                    if el.tag == NS + "f":
                        raise ValueError("unexpected formula")
                    if el.tag == NS + "hyperlink" and idx > 2:
                        links.append((name, el.get("ref"), el.get("location")))
                    if el.tag != NS + "row":
                        continue
                    n = int(el.get("r"))
                    if idx >= 2 and n > 1:
                        cells = {c.get("r")[0]: "".join(c.itertext()) for c in el}
                        gid = cells["A"]
                        lookup[f"'{name}'!A{n}"] = gid
                        if idx == 2:
                            require(gid in held, "hold")
                            held.remove(gid)
                        else:
                            lang = cells["B"].lower()
                            raw = content[gid][lang]
                            require(
                                cells["E"] == raw["prompt"] and cells["F"] == raw["target"], gid
                            )
                            require((gid, lang) not in audited, "repeat")
                            audited.add((gid, lang))
                            lookup[f"'{name}'!G{n}"] = cells["G"]
                    el.clear()
    require(not held and len(audited) == 2 * len(content), "missing review rows")
    for name, ref, loc in links:
        require(lookup[f"'{name}'!{ref}"] == lookup[loc], "broken review link")
    print("verified", len(audited), len(links), flush=True)


def package() -> None:
    verify_book()
    files = [p for p in OUT.iterdir() if p.suffix in {".json", ".jsonl", ".xlsx"}]
    files.extend(
        [
            OLD / "sources.json",
            OLD / "manifest.json",
            *sorted((OLD / "licenses").glob("*.txt")),
            ROOT / "reports/LONG_REVIEW.md",
            ROOT / "configs/datasets/long_v1.json",
            ROOT / "scripts/data/scan_long_both.py",
            ROOT / "scripts/data/review_long_both.py",
            Path(__file__).resolve(),
        ]
    )
    require(all(p.is_file() for p in files), "missing artifact")
    with ZipFile(ARCHIVE, "x", compression=ZIP_DEFLATED) as z:
        for p in files:
            z.write(p, p.relative_to(ROOT).as_posix())
    with ZipFile(ARCHIVE) as z:
        require(z.testzip() is None and len(z.namelist()) == len(files), "package")
    print("archive", digest(ARCHIVE), flush=True)


if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser()
    parser.add_argument("mode", choices=["workbook", "package", "verify"])
    cmd = parser.parse_args().mode
    {"workbook": workbook, "package": package, "verify": verify_book}[cmd]()
