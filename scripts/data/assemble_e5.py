"""Assemble a review-only derivative. A missing handoff remains explicitly pending."""

import argparse
import json
import re
import shutil
import tempfile
from collections import Counter
from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile

from openpyxl import Workbook
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter
from openpyxl.worksheet.datavalidation import DataValidation
from scripts.data.assign_e5 import OWNERS, WORK, owner
from scripts.data.qa_e5 import over_budget, validate_results
from scripts.data.screen_e5 import ASSIGN, SCAN, assignments, read_lines, write_lines

from domainprompt.data.e5_review import components, shortlist
from domainprompt.data.expansion import DEST, REV, check_pair
from domainprompt.data.phase2 import MARKETING, PII, ROOT, digest, require

CATEGORIES = {
    "representative": "Ưu tiên rà",
    "similar": "Gần cặp khác",
    "contrast": "Khác hành động",
    "pilot": "Gần pilot",
    "quality": "Cần sửa",
    "partner": "Partner riêng",
    "withheld": "Cách ly",
}


def verify_scan() -> dict:
    meta = json.loads((SCAN / "manifest.json").read_bytes())
    require(digest(ASSIGN) == meta["assignment_sha256"], "assignment")
    for base, key in [(SCAN, "files"), (ROOT, "inputs")]:
        for path, sha in meta[key].items():
            require(digest(base / path) == sha, "scan drift " + path)
    return meta


def reconcile(pairs: dict, scores: dict, qa: dict) -> tuple[dict, dict]:
    """Apply the same final checks across owners. Keep the submitted decisions intact."""
    require(pairs.keys() == qa.keys(), "incomplete combined QA")
    reviewed = {}
    proposals = {}
    article = re.compile(r"\b([Aa]) (?=8\d-(?:word|minute)\b)")
    for g, p in pairs.items():
        q = qa[g]
        issues = set(q["issues"])
        note = q["note"]
        require(not PII.search(note) and not MARKETING.search(note), g + " unsafe note")
        if p["withheld"]:
            note = "Giữ cách ly. Chỉ có thông tin về ID và lý do chặn."
        elif p["origin"] == REV and p["action"] == "rewrite":
            en = p["en"]
            edits = {
                k: article.sub(r"\1n ", en[k])
                for k in ("prompt", "target")
                if article.search(en[k])
            }
            if edits:
                check_pair(
                    g, edits.get("prompt", en["prompt"]), edits.get("target", en["target"]), False
                )
                proposals[g] = dict(
                    group_id=g, parent_id=g + "-en", changes=edits, human_verified=False
                )
                if not issues.intersection({"english_article", "en_article_grammar"}):
                    issues.add("en_article_grammar")
                    note = "Rà chéo phát hiện lỗi mạo từ trước số từ trong bản tiếng Anh."
        if not p["withheld"] and over_budget(scores[g]) and "qwen_length" not in issues:
            issues.add("qwen_length")
            note += " Vượt giới hạn token của Qwen, cần rà độ dài."
        status = "needs_review" if q["status"] == "clear" and issues else q["status"]
        reviewed[g] = dict(q, status=status, issues=sorted(issues), note=note)
    return reviewed, proposals


def add_issues(book: Workbook, decisions: list, proposals: dict) -> None:
    page = book.create_sheet("Cần rà", 1)
    page.freeze_panes = "C2"
    page.append(
        [
            "ID cặp",
            "Bên rà",
            "QA bàn giao",
            "Sau kiểm chéo",
            "Mã cảnh báo",
            "Nhận xét",
            "Đề xuất sửa đầu vào EN",
            "Đề xuất sửa đích EN",
            "Ghi chú người duyệt",
        ]
    )
    for i, w in enumerate((20, 18, 18, 18, 32, 60, 54, 54, 32), 1):
        page.column_dimensions[get_column_letter(i)].width = w
    for r in decisions:
        if r["qa"] == "clear":
            continue
        edits = proposals.get(r["group_id"], {}).get("changes", {})
        page.append(
            [
                r["group_id"],
                r["owner"],
                r["qa_received"],
                r["qa"],
                ", ".join(r["flags"]),
                r["qa_note"],
                edits.get("prompt"),
                edits.get("target"),
                None,
            ]
        )
        page.row_dimensions[page.max_row].height = 105
        for cell in page[page.max_row]:
            if cell.value is not None:
                cell.data_type = "s"
            cell.alignment = Alignment(vertical="top", wrap_text=True)
    page.auto_filter.ref = page.dimensions


def screen_groups(pairs: dict, scores: dict, edges: list, qa: dict) -> tuple[list, dict]:
    links = [(e["left"], e["right"]) for e in edges]
    clusters = components(list(pairs), links)
    contrasts = {g for a, b in links if pairs[a]["action"] != pairs[b]["action"] for g in (a, b)}
    related = links.copy()
    first = {}
    for g, p in pairs.items():
        for field in ("pattern", "family_id"):
            if p[field]:
                related.append((g, first.setdefault((field, p[field]), g)))
    families = components(list(pairs), related)
    excluded = {}
    for g, p in pairs.items():
        if p["withheld"]:
            excluded[g] = "withheld"
        elif p["origin"] == "partner":
            excluded[g] = "partner"
        elif g in contrasts:
            excluded[g] = "contrast"
        elif scores[g]["pilot_flag"]:
            excluded[g] = "pilot"
        elif g in qa and qa[g]["status"] != "clear":
            excluded[g] = "quality"
    deferred = shortlist(pairs, scores, edges, set(excluded))
    direct = {(a, b): e for (a, b), e in zip(links, edges, strict=True)}
    out = []
    for g, p in pairs.items():
        s = scores.get(g, {})
        checks = qa.get(g, {})
        flags = set(p["issues"]) | set(checks.get("issues", []))
        if over_budget(s):
            flags.add("qwen_length")
        if s.get("pilot_flag"):
            flags.add("pilot_proximity")
        if g in contrasts:
            flags.add("different_action")
        ref = deferred.get(g)
        edge = direct[tuple(sorted((g, ref)))] if ref else {}
        state = excluded.get(g, "similar" if ref else "representative")
        out.append(
            dict(
                group_id=g,
                origin=p["origin"],
                domain=p["domain"],
                action=p["action"],
                difficulty=p.get("difficulty"),
                family_id=p["family_id"],
                pattern=p["pattern"],
                component=clusters[g],
                split_block=families[g],
                owner=owner(p),
                state=state,
                compare_with=ref,
                compare_cosine=edge.get("cosine"),
                compare_jaccard=edge.get("jaccard"),
                nearest=s.get("peer"),
                nearest_cosine=s.get("cosine"),
                translation=s.get("translation"),
                pilot_cosine=s.get("pilot_cosine"),
                pilot_id=s.get("pilot_id"),
                qa=checks.get("status", "pending"),
                method=checks.get("method"),
                flags=sorted(flags),
                human_verified=False,
            )
        )
    core = {g for g, p in pairs.items() if p["origin"] == REV}
    stats = dict(
        states=Counter(r["state"] for r in out),
        qa=Counter(r["qa"] for r in out),
        groups_by_domain={
            d: Counter(r["state"] for r in out if r["domain"] == d)
            for d in sorted({p["domain"] for p in pairs.values()})
        },
        graph_components=len({clusters[g] for g in core}),
        largest_component=max(Counter(clusters[g] for g in core).values()),
        split_blocks=len({families[g] for g in core}),
        representative_pending=sum(
            r["qa"] == "pending" and r["state"] == "representative" for r in out
        ),
    )
    return out, stats


def review_book(
    path: Path, decisions: list, pairs: dict, stats: dict, proposals: dict | None = None
) -> None:
    book = Workbook()
    info = book.active
    info.title = "Hướng dẫn"
    info.column_dimensions["A"].width = 27
    info.column_dimensions["B"].width = 100
    info.append(["DomainPrompt · E5", "Đợt rà nội bộ · Không cấp quyền SFT"])
    info.append(["Đơn vị", "Mỗi dòng là một cặp Việt–Anh. Dữ liệu partner nằm riêng."])
    info.append(
        ["Đọc trước", "Lọc theo Trạng thái. Mở bản Excel dp25-v1 để đối chiếu đích theo ID."]
    )
    info.append(["Đối chiếu", "Ưu tiên ID đại diện. Nếu trống, hiển thị hàng xóm gần nhất."])
    info.append(
        ["Ngưỡng", "Cosine ≥ 0,97 hoặc Jaccard ≥ 0,85 chỉ báo gần nhau. Rà riêng khác hành động."]
    )
    info.append(["Cảnh báo pilot", "Cosine ≥ 0,885 hoặc Jaccard ≥ 0,40. Không dùng làm ví dụ."])
    if proposals is not None:
        info.append(
            [
                "QA",
                "Đã nhận cả hai phần. Mở trang Cần rà để xem các cờ và đề xuất sửa chưa áp dụng.",
            ]
        )
        info.append(["Kiểm chéo", "clear chỉ có nghĩa chưa phát hiện lỗi trong phạm vi kiểm tra."])
        add_issues(book, decisions, proposals)
    else:
        info.append(["QA", "pending là chờ bàn giao. clear vẫn cần con người rà nhãn và quyền."])
    for k, v in stats["states"].items():
        info.append([CATEGORIES[k], v])
    for partner in (False, True):
        sheet = book.create_sheet("Partner" if partner else "DP25")
        sheet.freeze_panes = "D2"
        sheet.append(
            [
                "ID cặp",
                "Trạng thái",
                "Miền",
                "Thao tác",
                "Bên rà",
                "QA",
                "Cờ",
                "ID đối chiếu",
                "Cosine",
                "Jaccard với đại diện",
                "VI–EN",
                "Pilot",
                "Khung",
                "Kết luận về cặp",
                "Ghi chú",
                "Đầu vào VI",
                "Đối chiếu VI",
                "Input EN",
                "Peer EN",
            ]
        )
        for i, width in enumerate(
            [19, 21, 24, 13, 17, 16, 28, 20, 13, 16, 13, 13, 10, 23, 36, 62, 62, 62, 62], 1
        ):
            sheet.column_dimensions[get_column_letter(i)].width = width
        data = [x for x in decisions if (x["origin"] == "partner") == partner]
        for x in sorted(
            data, key=lambda r: (r["state"], -(r["compare_cosine"] or 0), r["group_id"])
        ):
            g = x["group_id"]
            peer = x["compare_with"] or x["nearest"]
            texts = [
                pairs[k][lang]["prompt"] if k and not pairs[k]["withheld"] else None
                for lang in ("vi", "en")
                for k in (g, peer)
            ]
            sheet.append(
                [
                    g,
                    CATEGORIES[x["state"]],
                    x["domain"],
                    x["action"],
                    x["owner"],
                    x["qa"],
                    ", ".join(x["flags"]),
                    peer,
                    x["compare_cosine"] if x["compare_with"] else x["nearest_cosine"],
                    x["compare_jaccard"],
                    x["translation"],
                    x["pilot_cosine"],
                    x["pattern"],
                    None,
                    None,
                    *texts,
                ]
            )
        sheet.auto_filter.ref = sheet.dimensions
        dropdown = DataValidation(
            type="list", formula1='"Cùng ý định,Khác ý định,Cần xem lại"', allow_blank=True
        )
        sheet.add_data_validation(dropdown)
        dropdown.add(f"N2:N{sheet.max_row}")
        for row in sheet.iter_rows(min_row=2):
            sheet.row_dimensions[row[0].row].height = 70 if not partner else 140
            for cell in row:
                if cell.column in (9, 10, 11, 12):
                    cell.number_format = "0.0000"
                if cell.column in (14, 15):
                    cell.fill = PatternFill("solid", fgColor="FFF0C2")
                if cell.column >= 16 and cell.value:
                    cell.data_type = "s"
                cell.alignment = Alignment(vertical="top", wrap_text=True)
    for page in book:
        page.row_dimensions[1].height = 30
        for cell in page[1]:
            cell.font = Font(bold=True, color="FFFFFF")
            cell.fill = PatternFill("solid", fgColor="164B62")
            cell.alignment = Alignment(vertical="center", wrap_text=True)
    book.save(path)


def build(folder: Path, combined: bool) -> dict:
    scan = verify_scan()
    pairs = assignments()
    scores = {r["group_id"]: r for r in read_lines(SCAN / "scores.jsonl")}
    require(scores.keys() == {g for g, r in pairs.items() if not r["withheld"]}, "scores missing")
    edges = read_lines(SCAN / "edges.jsonl")
    require(len(edges) == scan["edges"], "incomplete scan")
    qa = {}
    hashes = {}
    for name in OWNERS if combined else OWNERS[:1]:
        path = WORK / name / "checks.jsonl"
        require(path.resolve().parent == (WORK / name).resolve(), "invalid path")
        batch = {g: p for g, p in pairs.items() if owner(p) == name}
        sha = digest(path)
        qa.update(validate_results(batch, read_lines(path)))
        require(sha == digest(path), "handoff changed")
        hashes[name] = sha
    received = qa
    proposals = None
    if combined:
        qa, proposals = reconcile(pairs, scores, received)
        write_lines(folder / "article_fixes.jsonl", list(proposals.values()))
    out, stats = screen_groups(pairs, scores, edges, qa)
    if combined:
        for row in out:
            g = row["group_id"]
            row["qa_received"] = received[g]["status"]
            row["qa_note"] = qa[g]["note"]
        stats["qa_received"] = Counter(r["qa_received"] for r in out)
        stats["qa_updated"] = sum(r["qa_received"] != r["qa"] for r in out)
        stats["article_proposals"] = len(proposals)
    keep = {r["group_id"] for r in out if r["state"] == "representative"}
    for e in edges:
        require(not {e["left"], e["right"]} <= keep, "conflict retained")
    write_lines(folder / "review.jsonl", out)
    retained = []
    for path in sorted(DEST.glob("*/*/optimized.jsonl")):
        for r in read_lines(path):
            if r["id"][:-3] in keep:
                retained.append(r)
    require(Counter(r["id"][:-3] for r in retained) == dict.fromkeys(keep, 2), "pair loss")
    write_lines(folder / "candidate.jsonl", retained)
    write_lines(
        folder / "lineage.jsonl",
        [t for t in read_lines(DEST / "lineage.jsonl") if t["group_id"] in keep],
    )
    stats.update(
        candidate_rows=len(retained),
        candidate_topics=len({pairs[g]["family_id"] for g in keep}),
        candidate_frames=len({pairs[g]["pattern"] for g in keep}),
        composition=Counter(
            f"{r['domain']}/{r['language']}/{r['difficulty']}/"
            f"{'clarify' if r['clarification_required'] else 'rewrite'}"
            for r in retained
        ),
    )
    shutil.copytree(DEST / "licenses", folder / "licenses")
    shutil.copyfile(DEST / "sources.json", folder / "sources.json")
    shutil.copyfile(SCAN / "manifest.json", folder / "scan.json")
    for key in scan["files"]:
        shutil.copyfile(SCAN / key, folder / key)
    review_book(folder / "review.xlsx", out, pairs, stats, proposals)
    (folder / "README.md").write_text(
        "# Bản rà soát E5 nội bộ\n\n"
        "candidate.jsonl là tập đại diện tạm thời từ dp25-v1. Không dùng cho huấn luyện, "
        "làm ví dụ, đánh giá hay công bố. Chưa có xác nhận của người duyệt. "
        "review.jsonl ghi trạng thái từng ID. Nếu có, article_fixes.jsonl chỉ là đề xuất sửa. "
        "Không xem điểm E5 là quyết định trùng hay tự chia các dòng thành train và validation. "
        "Đối chiếu nguồn ở lineage.jsonl, sources.json và licenses/. Partner chỉ để đối chiếu. "
        "Dữ liệu có tên địa danh Natural Earth, mã NIST OSCAL, tên mô-đun CPython và API "
        "scikit-learn. Yêu cầu và nhãn do AI soạn, các tình huống là giả định.\n",
        encoding="utf-8",
        newline="\n",
    )
    stats.update(
        revision=folder.name,
        created_for="DP-011",
        parent=scan["parent_manifest"],
        scan=digest(SCAN / "manifest.json"),
        qa_sha256=hashes,
        assembler=digest(Path(__file__)),
        approved_for_training=False,
        approved_for_evaluation=False,
        human_verified=0,
        split=None,
        files={
            p.relative_to(folder).as_posix(): digest(p) for p in folder.rglob("*") if p.is_file()
        },
    )
    (folder / "manifest.json").write_text(
        json.dumps(stats, indent=2, sort_keys=True) + "\n", encoding="utf-8", newline="\n"
    )
    return stats


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--combined", action="store_true", help="require both validated QA files")
    combined = parser.parse_args().combined
    dest = DEST.parent / ("dp25-e5-both-v1" if combined else "dp25-e5-preview-v1")
    archive = dest.with_suffix(".zip")
    require(not dest.exists() and not archive.exists(), "preserve previous results")
    with tempfile.TemporaryDirectory(dir=dest.parent) as tmp:
        folder = Path(tmp) / dest.name
        folder.mkdir()
        stats = build(folder, combined)
        pack = Path(tmp) / archive.name
        with ZipFile(pack, "x", compression=ZIP_DEFLATED) as z:
            for key in ["manifest.json", *stats["files"]]:
                z.write(folder / key, folder.name + "/" + key)
        with ZipFile(pack) as z:
            require(z.testzip() is None, "zip")
        folder.rename(dest)
        pack.rename(archive)
    print(dest, stats["states"], stats["qa"], stats["candidate_rows"])


if __name__ == "__main__":
    main()
