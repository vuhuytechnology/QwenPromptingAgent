"""Offline, pair-level AI label review. All recommendations remain unapproved."""

import csv
import hashlib
import json
import platform
import re
from collections import Counter
from pathlib import Path

from openpyxl import Workbook, load_workbook
from scripts.data.check_long import tokenizer_check
from scripts.data.pack_long import height
from scripts.data.pack_long_both import TABS, cell, tab, theme
from scripts.data.release_complete import DST

from domainprompt.data.long_cases import LANGS, OUTPUT, RULES
from domainprompt.data.phase2 import ROOT, digest, normalized, require

OUT = DST.parent / "long-v2-qa1"
PARENT = "f82bb827dd177129ad3937111f70f86496b4bbc9d051f96c0b175dfb5f3bc971"
NOTES = ROOT / "configs/datasets/long_v2_qa_notes.tsv"
RIGHTS = dict(human_verified=False, approved_for_training=False, approved_for_evaluation=False)

# Only remove the measured difference for the specified context. Any additional
# losses must still be supported in the target in that language.
CONTEXTS = [
    (
        "Weekly Governance Sync Minutes",
        "rejected 3-branch",
        "00 1 1 11 2 2 3 3 3",
        "Lịch ăn trưa và gộp chi nhánh đã bác",
    ),
    (
        "Weekly ML Review Minutes",
        "rejected 4-dataset",
        "00 1 1 17 2 2 3 4 4",
        "Hạn đăng ký máy và bộ dữ liệu đã bác",
    ),
    (
        "Model Audit Ticket #ML-318",
        "cancelled API",
        "1 2 2 3 318 4",
        "Mã phiếu, số bình luận và so sánh API bị hủy",
    ),
    (
        "Control Review Ticket #RT-402",
        "cancelled benchmark",
        "1 2 3 4 402",
        "Mã phiếu, số bình luận và phụ lục đã hủy",
    ),
    ("Pre-Travel Handover", "coffee-machine", "2 3 3", "Chuyến công tác và tầng đặt máy cà phê"),
    ("Pre-Leave Handover", "printer-toner", "4 5", "Số ngày nghỉ và vị trí máy in"),
    (
        "Technical Review Prep Thread",
        "cancelled legacy charts",
        "1 11 30 4 4 4",
        "Ăn trưa và biểu đồ đã bỏ",
    ),
    ("Committee Prep Thread", "cancelled 3-year", "3 3 3 3 3", "Yêu cầu lấy lịch sử đã bỏ"),
    (
        "Phong: Quick reminder",
        "cancelled code",
        "00 16 3 3",
        "Nhắc tắt máy và yêu cầu kiến trúc bị hủy",
    ),
    (
        "Minh: Quick heads-up",
        "cancelled 3-page",
        "00 14 3 3 3 3 3 4 4",
        "Lịch họp và tài liệu đã bỏ",
    ),
    ("Draft Comparison (CANCELLED", "fire-alarm", "16 30 5 800", "Bản nháp bị hủy và báo cháy"),
    ("Scope Update (CANCELLED", "maintenance", "00 15 18 900", "Bản nháp bị hủy và tin bảo trì"),
    ("Forwarded internal email", "cancelled 15-slide", "15 15 15 2", "Slide đã hủy và lịch tiêm"),
    (
        "Forwarded internal email",
        "cancelled forecast",
        "10 12 12 12 30",
        "Slide, dự báo bị hủy và lịch hội thảo",
    ),
    ("Unsettled review chat", "garage", "00 15", "Nhắc giờ đặt bữa và thẻ xe"),
]
# Cues for different written forms of digits on this revision.
WORDS = [
    r"zero|no |without|không|tuyệt đối",
    r"one|first|jan(?:uary)?|single|ngày nhận việc|đầu|một|day 1",
    r"two|second|both|twice|hai",
    r"three|third|mar|ba ",
    r"four|4th|bốn",
    r"five|may|năm",
    r"six|jun(?:e)?",
    r"seven|jul(?:y)?",
    r"eight|aug(?:ust)?",
    r"nine|sep(?:tember)?",
]
REASONS = {
    "ask_number": "Câu hỏi dùng số hoặc mã vắng ở bản gốc. Xác minh giả định trước khi giữ.",
    "ask_field": "Câu hỏi nêu tên trường hoặc mã cụ thể chưa có trong yêu cầu. Nên hỏi trung tính.",
    "p95": "Nhãn mặc định dùng p95. Hỏi chỉ số độ trễ và giới hạn được áp dụng.",
    "derived": "Nhãn tính hộ một phần hoặc đưa thêm phương án định lượng. "
    "Hãy hỏi trực tiếp điều kiện cần ưu tiên.",
    "example_id": "Câu hỏi nhắc ca C4 dù yêu cầu không có ca này.",
    "format": "Định dạng hoặc ràng buộc chuẩn hóa không xuất hiện đầy đủ trong nhãn.",
    "literal": "Khác trường dữ liệu đặt trong dấu nháy ngược.",
    "question": "Cấu trúc câu hỏi hoặc hành động sai.",
    "same": "Nhãn không thay đổi sau chuẩn hóa.",
    "evidence": "Dòng số trong bảng đích không khớp chuỗi dữ kiện đầu vào.",
    "digits": "Còn chênh lệch chữ số chưa giải thích.",
    "deadline": "Đề nhắc hạn 16 giờ nhưng nhãn bỏ mốc này. Xác định đây là "
    "hạn thực hiện hay lời dẫn.",
    "policy": "Đề yêu cầu chọn theo chính sách nội bộ nhưng thiếu điều "
    "khoản để quyết định giữa hai phương án. Nên hỏi quy định áp dụng.",
    "records": "Nhãn xếp hạng, lọc hoặc chấm từng mục nhưng đề không có "
    "danh sách riêng. Xác minh dữ liệu cần xin trước khi viết lại.",
    "scope": "VI nêu 1.5B gốc và sau chưng cất. EN không nêu tách hai cấu hình này.",
    "casing": "Sửa cách viết SLA ở câu hỏi tiếng Việt.",
    "double": "Bỏ một từ policy lặp liền nhau trong nhãn tiếng Anh.",
    "codes": "Ghi rõ phải trả mã của từng dòng đạt điều kiện ở cả hai nhãn.",
    "sessions": "Bản Việt hỏi số chỗ, bản Anh hỏi số buổi. Đề xuất đồng bộ "
    "cả yêu cầu và nhãn Việt theo đơn vị buổi.",
    "order": "Đầu vào VI thiếu thứ tự ba chỉ số trong mỗi bộ số. Bổ sung "
    "theo đầu vào EN trước khi dùng nhãn.",
    "percentile": "Thiếu dữ liệu ghép theo lượt để suy ra phân vị toàn "
    "luồng. Hỏi cần tổng các phân vị hay phân vị của tổng thời gian.",
    "criterion": "Câu hỏi chưa làm rõ lựa chọn hoặc tiêu chí quyết định mà yêu cầu cuối đòi hỏi.",
    "coverage": "Nhãn yêu cầu kết luận riêng từng mục nhưng dữ liệu chỉ có "
    "số liệu gộp. Cần hỏi bảng chi tiết và tiêu chí.",
}


def digits(t: str) -> Counter:
    return Counter(re.findall(r"\d+", t))


def compare_numbers(r: dict) -> tuple[list, set]:
    reasons = set()
    notes = []
    vi, en = r["vi"], r["en"]
    for key in ("prompt", "target"):
        a, b = digits(vi[key]), digits(en[key])
        if a == b:
            continue
        if r.get("resolution") == "equivalent_date" and a == digits(
            en[key].replace("March 10, 2026", "10 3 2026")
        ):
            notes.append("Ngày 10 tháng 3 khớp March 10")
            continue
        different = set(a) ^ set(b)
        if not different:
            notes.append("Cùng tập chữ số VI/EN, khác số lần nhắc")
        else:

            def explained(n: str, a: Counter = a, key: str = key) -> bool:
                text = (en if n in a else vi)[key]
                if (
                    n == "4"
                    and "exact keys" in text
                    and len(
                        re.findall(
                            r"\x60[^\x60]+\x60", text.split("exact keys", 1)[1].split(" and ")[0]
                        )
                    )
                    == 4
                ):
                    return True
                return len(n) == 1 and bool(
                    re.search(r"\b(?:" + WORDS[int(n)] + r")\b", text, re.I)
                )

            if all(explained(n) for n in different):
                notes.append(
                    "Có dấu hiệu viết bằng chữ, tháng hoặc thứ tự " + ", ".join(sorted(different))
                )
            else:
                reasons.add("digits")
                notes.append("Cần xác minh VI/EN " + ", ".join(sorted(different)))
    if r["action"] == "rewrite":
        for lang in LANGS:
            x, y = r[lang]["prompt"], r[lang]["target"]
            a, b = digits(x), digits(y)
            if a == b:
                continue
            if (
                r.get("resolution") == "equivalent_p95"
                and "p95" in y
                and digits(x.replace("p95", "")) == digits(y.replace("p95", ""))
            ):
                notes.append("p95 lặp theo dòng được gộp vào tiêu đề")
            elif set(a) == set(b):
                notes.append("Cùng tập chữ số gốc/đích, số lần nhắc thay đổi")
            elif b - a == Counter(["1", "2"]) and not a - b and "(1)" in y and "(2)" in y:
                notes.append("Đánh số hai mục đầu ra")
            elif (
                "wrapped up before 16:00" in en["prompt"]
                and a - b == Counter(["16", "00"])
                and not b - a
            ):
                reasons.add("deadline")
                notes.append("Hạn 16 giờ")
            else:
                for cue, guard, ignored, reason in CONTEXTS:
                    if cue not in en["prompt"][:90] or guard not in en["prompt"]:
                        continue
                    delta = Counter(ignored.split())
                    if cue == "Technical Review Prep Thread" and lang == "vi":
                        delta["4"] += 1
                    extra = (a - b) - delta
                    if not b - a and not delta - (a - b) and set(extra) <= set(b):
                        notes.append(reason)
                        if extra:
                            notes.append("Chi tiết lặp còn xuất hiện trong nhãn")
                        break
                else:
                    reasons.add("digits")
                    notes.append("Chênh gốc/đích " + lang.upper())
    return list(dict.fromkeys(notes)), reasons


PATCH_MAP = {
    "casing": [("vi", "target", "sLA", "SLA")],
    "double": [("en", "target", "policy policy", "policy")],
    "codes": [
        (
            "vi",
            "target",
            "Tìm đỉnh giữa cao hơn cả hai đầu.",
            "Nêu mã có giá trị giữa cao hơn cả hai đầu.",
        ),
        (
            "en",
            "target",
            "Find middle values above both endpoints.",
            "List codes whose middle value exceeds both endpoints.",
        ),
    ],
    "sessions": [
        ("vi", field, "Lập kế hoạch số chỗ học bù", "Tính số buổi học bù")
        for field in ("prompt", "target")
    ],
    "order": [("vi", "prompt", "(không thêm dữ liệu)", "(AUC, ECE, Brier, không thêm dữ liệu)")],
}


def checks(r: dict) -> tuple:
    notes, issues = compare_numbers(r)
    count = 0
    g, p = r["group_id"], r["pattern_id"]
    for idx, lang in enumerate(("vi", "en")):
        x, y = r[lang]["prompt"], r[lang]["target"]
        if normalized(x) == normalized(y):
            issues.add("same")
        if r["action"] == "clarify":
            extra = set(digits(y)) - set(digits(x))
            if re.search(r"\bp95\b", y, re.I) and not re.search(r"\bp95\b", x, re.I):
                issues.add("p95")
                extra.discard("95")
            if extra:
                if g in {"LP2-M-00020", "LP2-M-00028", "LP2-C-00087", "LP2-M-00095"}:
                    issues.add("derived")
                else:
                    issues.add("ask_number")
            if set(re.findall(r"\x60([^\x60]+)\x60", y)) - set(
                re.findall(r"\x60([^\x60]+)\x60", x)
            ):
                issues.add("ask_field")
            if "C4" in y and "C4" not in x:
                issues.add("example_id")
            if not y.endswith("?") or y.count("?") != 1:
                issues.add("question")
            continue
        if set(re.findall(r"\x60([^\x60]+)\x60", x)) != set(re.findall(r"\x60([^\x60]+)\x60", y)):
            issues.add("literal")
        for pair in (*OUTPUT, *RULES):
            if pair[2 * idx].casefold() in x.casefold() and pair[2 * idx + 1] not in y:
                issues.add("format")
        # Match numeric cells in order, inside each CSV row with an identifier.
        seq = " " + " ".join(re.findall(r"\d+", x)) + " "
        for line in y.splitlines():
            if re.fullmatch(r"[A-Z]\d+,-?\d+(?:,-?\d+){1,3}(?:,[A-Z])?", line):
                count += 1
                signature = " " + " ".join(re.findall(r"\d+", line)) + " "
                if signature not in seq:
                    issues.add("evidence")
    if re.search(r"\bsLA\b", r["vi"]["target"]):
        issues.add("casing")
    if "policy policy" in r["en"]["target"]:
        issues.add("double")
    if (
        p in {"G2-series-02", "S2-series-02"}
        and "Identify codes with a middle peak" in r["en"]["prompt"]
        and "Find middle values above both endpoints." in r["en"]["target"]
    ):
        issues.add("codes")
    if (
        p == "C3-learning-05"
        and "số chỗ học bù" in r["vi"]["target"]
        and "make-up sessions" in r["en"]["target"]
    ):
        issues.add("sessions")
    if (
        p == "C-rw-two-view-reconcile"
        and r["en"]["prompt"].startswith("Two opposing views")
        and "under (" not in r["en"]["target"]
    ):
        issues.add("policy")
    if p in {
        "C-rw-priority-triage",
        "C-rw-verdict-pass-fail",
        "M-rw-filter-violations",
        "M-rw-pass-fail-verdict",
        "M-rw-rank-issues",
    } and all("\n" not in r[language]["prompt"] for language in LANGS):
        issues.add("records")
    if (
        "AUC, ECE, Brier" in r["en"]["prompt"]
        and "AUC, ECE, Brier" in r["vi"]["target"]
        and "AUC, ECE, Brier" not in r["vi"]["prompt"]
    ):
        issues.add("order")
    targeted = {
        "LP2-M-00072": "percentile",
        "LP1-M-01933": "scope",
        "LP1-M-02619": "coverage",
        "LP1-M-02120": "coverage",
        "LP1-M-02240": "criterion",
        "LP1-M-02467": "criterion",
    }
    if g in targeted:
        issues.add(targeted[g])
    return notes, sorted(issues), count


def proposal(r: dict, issues: list) -> dict:
    fields = {}
    for issue in issues:
        for lang, key, old, new in PATCH_MAP.get(issue, []):
            original = r[lang][key]
            require(original.count(old) == 1, r["group_id"] + " missing patch anchor")
            name = lang + "." + key
            updated = fields.get(name, original).replace(old, new)
            require(digits(original) == digits(updated), r["group_id"] + " numeric change")
            fields[name] = updated
    return fields


def patched(r: dict, fields: dict) -> dict:
    ret = {**r, **{lang: r[lang].copy() for lang in LANGS}}
    for name, value in fields.items():
        lang, key = name.split(".")
        ret[lang][key] = value
    return ret


TITLES = {"hold": "Tạm giữ", "edit": "Đề xuất sửa", "screened": "Chưa thấy lỗi qua quy tắc"}


def inspect_pairs(rows: list, queue: dict, notes: dict) -> tuple:
    audit = []
    changes = []
    candidates = []
    for r in rows:
        g = r["group_id"]
        require(r["state"] == "pending_review" and all(r[k] is False for k in RIGHTS), g)
        why, issues, checks_run = checks(r)
        fields = proposal(r, issues)
        status = "hold" if set(issues) - set(PATCH_MAP) else "edit" if fields else "screened"
        sha = hashlib.sha256(json.dumps(r, sort_keys=True, ensure_ascii=False).encode()).hexdigest()
        if fields:
            changes.append(dict(group_id=g, sha256=sha, patch=fields, status=status, **RIGHTS))
            candidates.append(patched(r, fields))
        q = queue.get(g)
        require(bool(q) == bool(r.get("notation_flags")) and (not q or why), g + " flags")
        item = {
            k: r[k] for k in ("group_id", "domain", "action", "band", "pattern_id", "source_batch")
        }
        audit.append(
            dict(
                **item,
                sha256=sha,
                status=status,
                issues=issues,
                reason=[REASONS[k] for k in issues],
                number_group=int(q[0]) if q else None,
                number_notes=why,
                table_checks=checks_run,
                case_note=notes.get(g, ""),
                **RIGHTS,
            )
        )
    require(len({x["group_id"] for x in audit}) == len(audit) == 15000, "coverage")
    require(len(queue) == sum(bool(x["number_group"]) for x in audit) == 629, "flags")
    require(
        len(notes)
        == len({(r["domain"], r["action"], r["band"]) for r in audit if r["case_note"]})
        == 32,
        "strata",
    )
    return audit, changes, candidates


def stats(audit: list) -> dict:
    def counts(rows: list) -> dict:
        return dict(Counter(r["status"] for r in rows))

    return dict(
        pairs=len(audit),
        by_status=counts(audit),
        by_domain={d: counts([r for r in audit if r["domain"] == d]) for d in TABS},
        by_action={
            a: counts([r for r in audit if r["action"] == a]) for a in ("rewrite", "clarify")
        },
        by_queue={
            str(i): counts([r for r in audit if r["number_group"] == i]) for i in range(1, 5)
        },
        issues=dict(Counter(k for r in audit for k in r["issues"])),
        case_notes=counts([r for r in audit if r["case_note"]]),
        checked_rows=sum(r["table_checks"] for r in audit),
        table_pairs=sum(r["table_checks"] > 0 for r in audit),
        flagged_numbers=sum(bool(r["number_group"]) for r in audit),
        pending_numbers=sum(
            bool(r["number_group"]) and bool({"deadline", "digits"} & set(r["issues"]))
            for r in audit
        ),
    )


def book(path: Path, audit: list, source: dict, changes: list, summary: dict) -> None:
    wb = Workbook(write_only=True)
    theme(wb)
    home = tab(
        wb,
        "Bắt đầu",
        ["DomainPrompt • DP-011", "Rà nhãn nội bộ  |  long-v2-qa1"],
        [34, 104],
        0,
        "A2",
    )
    for i, (name, value) in enumerate(
        [
            (
                "Phạm vi",
                "15.000 cặp. Máy kiểm cả hai ngôn ngữ. Có ghi chú đọc mẫu "
                "ở 32 nhóm theo miền, hành động và độ dài.",
            ),
            (
                "Trạng thái",
                "Khuyến nghị của AI. Chưa duyệt cho huấn luyện hoặc đánh giá. Bản gốc giữ nguyên.",
            ),
            (
                "Tạm giữ",
                "Kiểm tra đủ dữ kiện, đúng hành động và tính tương đương. "
                "Các cảnh báo cần đối chiếu trước khi kết luận.",
            ),
            (
                "Đề xuất sửa",
                "So cột G với H để thấy thay đổi. Nếu cột I có nội dung, đề xuất cũng sửa đầu vào.",
            ),
            ("629 cặp", "Truy vết từng cờ số cũ. Đọc cùng lý do về nội dung nếu có."),
            (
                "32 ghi chú",
                "Mỗi ô miền × hành động × khoảng độ dài lấy một cặp ngắn "
                "theo tổng số ký tự. Không ước lượng tỷ lệ chính xác từ mẫu này.",
            ),
        ],
        2,
    ):
        home.row_dimensions[i].height = 46
        home.append([cell(home, name, "alt"), cell(home, value)])
    changes = {c["group_id"]: c["patch"] for c in changes}
    expected = {}
    for status in ("hold", "edit"):
        subset = [a for a in audit if a["status"] == status]
        subset.sort(key=lambda a: (a["issues"], a["group_id"]))
        title = TITLES[status]
        expected[title] = [(r["group_id"], language.upper()) for r in subset for language in LANGS]
        home.append(
            [cell(home, title, link=f"'{title}'!A1"), cell(home, f"{len(subset)} cặp", "label")]
        )
        sh = tab(
            wb,
            title,
            [
                "ID",
                "Bản",
                "Miền",
                "Hành động",
                "Lý do và hướng xử lý",
                "Đầu vào gốc",
                "Nhãn gốc",
                "Nhãn đề xuất",
                "Đầu vào đề xuất",
                "Cờ số cũ",
            ],
            [21, 8, 18, 14, 47, 77, 74, 74, 74, 16],
            len(subset) * 2,
        )
        for i, a in enumerate(subset):
            g = a["group_id"]
            for j, language in enumerate(LANGS):
                patch = changes.get(g, {})
                row = [
                    g,
                    language.upper(),
                    TABS[a["domain"]],
                    a["action"],
                    " ".join(a["reason"]),
                    source[g][language]["prompt"],
                    source[g][language]["target"],
                    patch.get(language + ".target", ""),
                    patch.get(language + ".prompt", ""),
                    a["number_group"],
                ]
                sh.row_dimensions[2 + i * 2 + j].height = max(height(v, 58) for v in row[4:9])
                sh.append(
                    [
                        cell(
                            sh,
                            v,
                            ("hold" if status == "hold" else "note")
                            if k == 4
                            else "label"
                            if k in (7, 8) and v
                            else "alt"
                            if i % 2
                            else "body",
                        )
                        for k, v in enumerate(row)
                    ]
                )
    for title, key in [("629 cặp", "number_group"), ("32 ghi chú", "case_note")]:
        sub = sorted(
            (a for a in audit if a[key]),
            key=lambda a: (a["status"] != "hold", a["number_group"] or 0, a["group_id"]),
        )
        home.append(
            [cell(home, title, link=f"'{title}'!A1"), cell(home, f"{len(sub)} cặp", "label")]
        )
        expected[title] = [(a["group_id"], TITLES[a["status"]]) for a in sub]
        sh = tab(
            wb,
            title,
            [
                "ID",
                "Kết quả AI",
                "Miền",
                "Khoảng",
                "Hành động",
                "Nhóm số",
                "Nhận xét",
                "Lý do xử lý",
            ],
            [21, 30, 19, 15, 15, 13, 68, 58],
            len(sub),
        )
        for i, a in enumerate(sub, 2):
            row = [
                a["group_id"],
                TITLES[a["status"]],
                TABS[a["domain"]],
                a["band"],
                a["action"],
                a["number_group"],
                a["case_note"] if key == "case_note" else ". ".join(a["number_notes"]),
                " ".join(a["reason"]),
            ]
            sh.row_dimensions[i].height = max(height(row[6], 55), height(row[7], 47))
            sh.append(
                [
                    cell(sh, v, "note" if k == 1 and a["issues"] else "alt" if i % 2 else "body")
                    for k, v in enumerate(row)
                ]
            )
    home.append(
        [
            cell(home, "Chưa thấy lỗi qua quy tắc"),
            cell(home, f"{summary['by_status']['screened']} cặp. Xem toàn bộ ID ở audit.jsonl."),
        ]
    )
    wb.save(path)
    wb = load_workbook(path, read_only=True)
    for name, keys in expected.items():
        actual = []
        for values in wb[name].iter_rows(min_row=2, values_only=True):
            g, language = values[:2]
            actual.append((g, language))
            if name in {TITLES["hold"], TITLES["edit"]}:
                lang = language.lower()
                require(values[5:7] == tuple(source[g][lang][k] for k in ("prompt", "target")), g)
                require(
                    values[7:9]
                    == tuple(changes.get(g, {}).get(lang + "." + k) for k in ("target", "prompt")),
                    g,
                )
        require(actual == keys, name)
    wb.close()


def write(path: Path, entries: list) -> None:
    with path.open("x", encoding="utf8", newline="\n") as f:
        for item in entries:
            f.write(json.dumps(item, ensure_ascii=False, sort_keys=True) + "\n")


def main() -> None:
    import transformers

    parent = DST / "candidate_pairs.jsonl"
    manifest = DST / "manifest.json"
    require(
        digest(parent) == PARENT
        and digest(manifest) == "793a516295b123779dd592a9ea2537e56b79bb8569705e4210ad2e77fa886790",
        "parent drift",
    )
    queue_file = DST / "number_review.csv"
    with queue_file.open(encoding="utf-8-sig") as f:
        queue = {x[4]: x for x in list(csv.reader(f))[1:]}
    notes = dict(line.split("\t", 1) for line in NOTES.read_text(encoding="utf8").splitlines())
    with parent.open(encoding="utf8") as f:
        rows = [json.loads(s) for s in f]
    audit, changes, candidates = inspect_pairs(rows, queue, notes)
    summary = stats(audit)
    print(summary, flush=True)
    if candidates:
        sizes, info = tokenizer_check(candidates)
        require(
            info["tokenizer_sha256"]
            == json.loads(manifest.read_bytes())["qwen_pool"]["tokenizer_sha256"],
            "tokenizer",
        )
        for candidate, change, size in zip(candidates, changes, sizes, strict=True):
            change["proposed_lengths"] = size
            require(not set(checks(candidate)[1]) & set(PATCH_MAP), candidate["group_id"])
    else:
        info = {}
    inputs = [
        manifest,
        parent,
        queue_file,
        NOTES,
        Path(__file__).resolve(),
        ROOT / "src/domainprompt/data/long_cases.py",
        ROOT / "scripts/data/check_long.py",
        ROOT / "scripts/data/pack_long_both.py",
        ROOT / "scripts/data/pack_long.py",
        ROOT / "docs/08_dataset_strategy.md",
    ]
    meta = dict(
        revision="long-v2-qa1",
        task="DP-011",
        date="2026-12-21",
        reviewer="OpenAI Codex",
        mode="offline_rules_and_case_review",
        seed=None,
        python=platform.python_version(),
        transformers=transformers.__version__,
        parent="long-v2-combined",
        inputs={p.relative_to(ROOT).as_posix(): digest(p) for p in inputs},
        proposals=len(changes),
        changed_fields=sum(len(c["patch"]) for c in changes),
        proposed_token_check=info,
        **summary,
        **RIGHTS,
    )
    OUT.mkdir(exist_ok=False)
    write(OUT / "audit.jsonl", audit)
    write(OUT / "proposals.jsonl", changes)
    book(OUT / "review.xlsx", audit, {r["group_id"]: r for r in rows}, changes, summary)
    meta["files"] = {p.name: digest(p) for p in OUT.iterdir()}
    write(OUT / "manifest.json", [meta])
    print("verified workbook", len(changes), info, flush=True)


if __name__ == "__main__":
    main()
