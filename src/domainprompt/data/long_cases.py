"""Paired task families with a shared set of facts, text-only renderers and no model I/O."""

import json
import random

from .phase2 import ROOT, require

CONFIG = ROOT / "configs/datasets"
WORK = ROOT / "data/interim/long_prompts/v1"
OLD = ROOT / "data/processed/dp25-e5-both-v1"
LANGS = ("vi", "en")
DOMAINS = {
    "G": "general",
    "S": "software_engineering",
    "C": "cybersecurity",
    "M": "machine_learning",
}
LIMITS = {
    "schedule": (5, 35),
    "stock": (5, 40),
    "travel": (35, 95),
    "loans": (2, 12),
    "survey": (55, 90),
    "queue": (12, 86),
    "perf": (120, 380),
    "tests": (65, 97),
    "trace": (35, 160),
    "issues": (3, 24),
}


def spec() -> dict:
    return json.loads((CONFIG / "long_v1.json").read_bytes())


def catalog() -> dict:
    topics = {}
    for line in (CONFIG / "long_topics.txt").read_text(encoding="utf8").splitlines():
        if line.startswith("["):
            key, code, vi, en = line[1:-1].split("|")
            topics[key] = dict(code=code, header=(vi, en), subjects=[], tasks=[])
        else:
            topics[key]["subjects"].append(line.split("|"))
    for i, line in enumerate(
        (CONFIG / "long_tasks.tsv").read_text(encoding="utf8").splitlines(), 1
    ):
        key, action, *forms = line.split("\t")
        require(len(forms) == 4 and action in {"R", "C"}, f"task {i}")
        topics[key]["tasks"].append((f"T{i:03}", action, forms))
    return topics


def series(rng: random.Random, items: str, n: int) -> list[str]:
    return rng.sample(items.split(), n)


def table(rng: random.Random, key: str, n: int) -> list[list[str]]:
    """All rows are invented. Identifiers are local to one request."""
    ri = rng.randint
    group = rng.sample(list("ABCDEFHKLMNPRSTUVXY"), rng.randint(2, 4))
    prefix = rng.choice("ABCDFHKLMNPRSTVX")
    ids = [f"{prefix}{i}" for i in rng.sample(range(11, 96), n)]
    if key == "schema":
        ids = series(
            rng,
            "code title label ref rank note total source tags flags icon stage meta "
            "format locale scope group mode position active owner alias state version",
            n,
        )
    if key == "tests":
        ids = series(
            rng,
            "core ui import export sync save search list render init sort config "
            "load restore filter cache format parse retry offline update print validate",
            n,
        )
    if key == "queue":
        ids = series(
            rng,
            "incoming slow fast local batch low normal high nightly manual retry "
            "delayed bulk single small large daily weekly background urgent pending",
            n,
        )
    if key == "trace":
        ids = series(
            rng,
            "init read parse resolve load render sort encode scan fetch unpack collect "
            "combine decode write verify resize merge validate flush close prepare",
            n,
        )
    if key == "perf":
        ids = [f"v{ri(1, 4)}.{i}" for i in rng.sample(range(1, 90), n)]

    def hour(minutes: int) -> str:
        return f"{minutes // 60:02}:{minutes % 60:02}"

    data = []
    starts = rng.sample(range(90, 200), n)
    for i, uid in enumerate(ids):
        unit = rng.choice(group)
        if key == "schedule":
            begin = starts[i] * 5
            fields = [hour(begin), hour(begin + ri(4, 20) * 5), unit]
        elif key == "stock":
            have = ri(12, 95)
            fields = [ri(8, 90), have, ri(0, have // 2)]
        elif key == "moves":
            old = unit
            new = rng.choice(group) if i else next(g for g in group if g != old)
            fields = [old, new, hour(ri(8, 17) * 60 + rng.choice([0, 30]))]
        elif key == "loans":
            fields = [unit, ri(1, 36), rng.choice([5, 7, 10, 14, 21, 28])]
        elif key == "travel":
            fields = [ri(18, 113), ri(0, 4), ri(15, 99)]
        elif key == "survey":
            sent = ri(22, 57)
            got = ri(12, sent)
            fields = [sent, got, ri(0, got // 2)]
        elif key == "queue":
            new, initial = ri(12, 156), ri(3, 98)
            fields = [new, ri(1, new + initial), initial]
        elif key == "perf":
            fields = [ri(43, 493), ri(57, 465), ri(40, 965)]
        elif key == "tests":
            fields = [ri(17, 232), ri(0, 18), ri(0, 13)]
        elif key == "schema":
            types = "string integer boolean array object number".split()
            a, b = rng.sample(types, 2)
            fields = [a, b if i % 3 else a, rng.choice(["true", "false"])]
        elif key == "trace":
            begin = starts[i] - 90
            fields = [begin, begin + ri(7, 162), unit]
        elif key == "issues":
            fields = [f"P{ri(1, 4)}", ri(1, 55), rng.choice(["open", "blocked", "closed", "open"])]
        else:
            raise ValueError(key)
        data.append([uid, *map(str, fields)])
    return data


# Each column holds an informal source instruction and its compact equivalent.
OUTPUT = [
    (
        "để dạng bảng Markdown, không viết đoạn dẫn",
        "Chỉ xuất bảng Markdown, không có lời dẫn.",
        "a Markdown table please, no introduction",
        "Use a Markdown table without an introduction.",
    ),
    (
        "trả JSON dạng mảng, đừng bọc trong khối mã",
        "Chỉ trả mảng JSON, không dùng khối mã.",
        "a JSON array with no code fences please",
        "Return only a JSON array without code fences.",
    ),
    (
        "xuất CSV có tên cột, đừng kèm bình luận",
        "Xuất CSV có dòng tiêu đề, không kèm bình luận.",
        "CSV with headers and no commentary",
        "Return CSV with a header and no commentary.",
    ),
    (
        "cho mình danh sách gạch đầu dòng để dán vào biên bản",
        "Dùng danh sách gạch đầu dòng cho biên bản.",
        "bullets that I can paste into the minutes",
        "Use bullet points suitable for meeting minutes.",
    ),
    (
        "viết như tin nhắn nội bộ, câu ngắn và không dùng biểu tượng",
        "Viết tin nhắn nội bộ bằng câu ngắn, không dùng biểu tượng.",
        "make it an internal message, short sentences and no emoji",
        "Use short sentences in an internal message without emoji.",
    ),
    (
        "gửi dạng bảng phân cách bằng tab, dòng đầu ghi tên cột",
        "Tạo bảng phân cách bằng tab có hàng tiêu đề.",
        "tab-separated table, put column names up top",
        "Use a tab-separated table with column names in the first row.",
    ),
    (
        "mỗi kết quả một dòng văn bản thuần, đừng định dạng Markdown",
        "Mỗi kết quả một dòng văn bản thuần, không dùng Markdown.",
        "one result per line as plain text, no Markdown",
        "Give one result per plain text line without Markdown.",
    ),
    (
        "viết thành ghi chú để đọc trong buổi bàn giao, tránh viết tắt ngoài mã gốc",
        "Soạn ghi chú bàn giao, chỉ viết tắt với mã gốc.",
        "handover notes please, avoid abbreviations except original codes",
        "Draft handover notes using no abbreviations beyond original codes.",
    ),
]
RULES = [
    (
        "bạn đọc kỹ giúp, chỉ dựa vào các dòng mình gửi, chỗ nào thiếu thì đánh dấu chứ "
        "đừng tự điền",
        "Chỉ dùng dữ liệu đã cho. Đánh dấu phần thiếu, không tự điền.",
        "please stick to the entries I sent and mark anything missing instead of filling it "
        "in yourself",
        "Use only the supplied data. Flag missing information without inventing it.",
    ),
    (
        "bên mình sẽ đối chiếu lại, nhớ giữ nguyên mã và chữ hoa chữ thường, đừng thêm lời khuyên",
        "Giữ nguyên mã và kiểu chữ. Không thêm lời khuyên.",
        "we'll check it against the original so preserve exact identifiers including case "
        "and leave out recommendations",
        "Preserve case-sensitive identifiers. Do not add recommendations.",
    ),
    (
        "cần tra ngược lại được nên nhớ ghi rõ mã nguồn của từng kết quả, không đổi tên cho đẹp",
        "Gắn mã bản ghi gốc với từng kết quả. Không đổi tên.",
        "someone needs to trace each result to the input so include the source IDs and "
        "resist the urge to rename them",
        "Link each result to its original record IDs. Do not rename them.",
    ),
    (
        "nếu không có kết quả phù hợp thì báo rõ là không có, đừng chế thêm ví dụ cho đủ",
        "Nếu không có kết quả, báo rõ. Không thêm ví dụ.",
        "if nothing qualifies just say so, don't make up examples to fill the space",
        "State explicitly if nothing qualifies. Do not invent examples.",
    ),
    (
        "số liệu để nguyên đơn vị, đừng đổi sang đơn vị khác dù trông có vẻ dễ đọc hơn",
        "Giữ nguyên đơn vị của dữ liệu gốc.",
        "keep the original units even where converting the figures might look more readable",
        "Keep measurements in the original units.",
    ),
    (
        "lần trước có người thêm nhận định ngoài dữ liệu nên lần này mình chỉ cần kết quả, "
        "không dự đoán",
        "Chỉ nêu kết quả. Không dự đoán.",
        "last time we got speculation beyond the data, this time I only need results, no "
        "predictions",
        "Give only the results without predictions.",
    ),
]
CONTEXT = [
    ("Mình đang chuẩn bị bàn giao phần {x}.", "I'm handing over the work on {x}."),
    ("Nhờ xem giúp chuyện {x} với.", "Could you look at the notes on {x}?"),
    ("Chủ đề buổi họp là {x}.", "The meeting is about {x}."),
    ("Mình đang soát lại dữ liệu về {x}.", "I'm checking the figures for {x}."),
    ("Nhóm vừa nhắn mình về {x}.", "My team just sent me a note about {x}."),
    ("Đây là ghi chép của mình về {x}.", "Here are my notes on {x}."),
    (
        "Cần xử lý gấp phần {x} trước khi gửi nhóm.",
        "I need to finish the section on {x} before sending it to the team.",
    ),
    ("Phần mình nhận là {x}.", "My part of the handover covers {x}."),
]
HANDOFF = [
    (
        "Nhóm trực trước chuyển nguyên bản ghi bên dưới. Lúc mở lại mình thấy phần mô tả và "
        "dữ liệu nằm ở hai chỗ khác nhau nên đã gom vào đây. Toàn bộ các dòng trong tin này "
        "cùng thuộc một đợt.",
        "The previous shift passed along the entries below. When I reopened the handover "
        "the description and the data were in separate places, so I put them together here. "
        "Everything in this message belongs to the same batch.",
    ),
    (
        "Mình đang dùng bản chép từ cuộc họp. Người chủ trì đọc từng mục, còn thư ký bổ "
        "sung yêu cầu về cách trình bày sau khi mọi người đã xem xong danh sách. Mình giữ "
        "cả hai phần trong tin này.",
        "I'm working from meeting notes. The chair read through each entry and the person "
        "taking minutes added the presentation requirements after the group had gone over "
        "the list. Both parts are in this message.",
    ),
    (
        "Phần dưới mình chép lại từ ghi chú trên điện thoại. Bản gửi lên máy tính mất căn "
        "lề nên nhìn hơi rối. Từng mục vẫn đủ dữ liệu và giữ thứ tự ban đầu của bản ghi.",
        "I copied the entries below from my phone notes. When I sent them to my desktop the "
        "column alignment was lost, so they look a bit messy. Each record still has its "
        "data in the original order.",
    ),
    (
        "Đây là nội dung nhóm đã thống nhất sau khi xem lại bản nháp. Mình gom các tin liên "
        "quan vào một chỗ để người nhận khỏi phải mở lại từng tệp. Các dòng ghi riêng đều "
        "nằm trong cùng một danh sách.",
        "This is what the team agreed on after reviewing the draft. I gathered the relevant "
        "messages in one place so the recipient won't need to open each file again. The "
        "separate entries are all part of the same list.",
    ),
]


def upper(s: str) -> str:
    return s[0].upper() + s[1:]


def render_rows(header: str, rows: list, layout: str, idx: int) -> str:
    fields = header.split(",")
    if layout == "csv":
        return "\n".join([header] + [",".join(row) for row in rows])
    if layout == "table":
        return "\n".join(" | ".join(row) for row in [fields, *rows])
    if layout == "tabs":
        return "\n".join("\t".join(row) for row in [fields, *rows])
    if layout == "json":
        return json.dumps([dict(zip(fields, row, strict=True)) for row in rows], ensure_ascii=False)
    if layout == "log":
        return "\n".join(
            " ".join(f"{k}={v}" for k, v in zip(fields, row, strict=True)) for row in rows
        )
    if layout == "list":
        return header + "\n" + "\n".join("- " + " / ".join(row) for row in rows)
    if layout == "notes":
        return "\n".join(
            upper(fields[0])
            + " "
            + row[0]
            + " → "
            + ", ".join(f"{k}: {v}" for k, v in zip(fields[1:], row[1:], strict=True))
            + "."
            for row in rows
        )
    return header + "\n" + " • ".join(" / ".join(row) for row in rows)


def update(key: str, rows: list, header: tuple, rng: random.Random) -> tuple:
    """Late changes create a dependency between the instructions and the raw records."""
    i = rng.randrange(1, len(rows) - 1)
    uid = rows[i][0]
    alt_idx = 0 if i != 0 else len(rows) - 1
    alt = rows[alt_idx][0]
    removal = (
        (
            f"Bên tổng hợp vừa báo một việc nữa. Dòng {uid} là bản ghi thử bị lẫn vào lúc "
            "chuyển tệp. Bảng dưới vẫn có dòng đó vì đã gửi đi trước khi phát hiện. Khi làm "
            "yêu cầu này phải bỏ riêng dòng này trước mọi phép xử lý và giữ nguyên các dòng "
            "khác.",
            f"Trước khi xử lý, loại riêng dòng thử {uid}. Giữ các dòng khác.",
        ),
        (
            f"One more thing came in from the team that assembled the file. Entry {uid} was "
            "a trial record copied in by mistake. It's still in the data because the file "
            "went out before anyone noticed. Leave just that record out before doing any of "
            "the requested work and keep the other entries as they are.",
            f"Exclude only trial record {uid} before processing. Keep the other entries unchanged.",
        ),
    )
    specified = (
        (
            "Quản lý vừa đính chính phạm vi. Trong danh sách có cả dữ liệu của một đợt "
            f"khác. Lần này mình chỉ phụ trách các dòng từ {alt} đến {uid} theo đúng vị trí "
            "xuất hiện, tính cả hai đầu. Các dòng ngoài đoạn đó để nguyên cho nhóm bên "
            "cạnh, đừng đưa vào kết quả của mình.",
            f"Chỉ dùng các dòng từ {alt} đến {uid} theo thứ tự đầu vào, gồm cả hai đầu.",
        ),
        (
            "The coordinator has just corrected the scope. Some entries belong to another "
            f"batch. My assignment only covers rows from {alt} through {uid} in the order "
            "they appear, including both endpoints. The other team will handle the rest. "
            "Please leave everything outside that interval out of my results.",
            f"Use only rows from {alt} through {uid} in input order, inclusive.",
        ),
    )
    swap = (
        (
            f"Lúc nãy bên nhập liệu báo rằng hai dòng {alt} và {uid} đã bị gán nhầm mã cho "
            "nhau. Mọi giá trị còn lại đều đúng ở vị trí hiện tại. Hãy hoán đổi hai mã đó "
            "trước khi xử lý, đừng di chuyển các dòng và cũng đừng thay đổi tên mã nào khác.",
            f"Trước khi xử lý, hoán đổi riêng mã {alt} và {uid}. Giữ nguyên vị trí các dòng "
            "và dữ liệu khác.",
        ),
        (
            f"Data entry just confirmed that the identifiers on rows {alt} and {uid} were "
            "accidentally interchanged. All other values are correct in their present "
            "positions. Swap just those two identifiers before doing the work. Please leave "
            "the rows in place and don't rename any other identifiers.",
            f"First swap only IDs {alt} and {uid}. Preserve row order and all other values.",
        ),
    )
    column = {
        "schedule": 3,
        "stock": 1,
        "moves": 2,
        "loans": 3,
        "travel": 3,
        "survey": 1,
        "queue": 1,
        "perf": 2,
        "tests": 1,
        "schema": 3,
        "trace": 3,
        "issues": 2,
    }[key]
    old = rows[i][column]
    if key in {"schedule", "moves", "trace"}:
        new = next(s for s in "ZYX" if s != old)
    elif key == "schema":
        new = "false" if old == "true" else "true"
    else:
        new = str(int(old) + rng.randint(1, 12))
    vi, en = [h.split(",")[column] for h in header]
    patch = (
        (
            f"Có một thay đổi vừa được xác nhận sau khi chốt bản chép. Ở dòng {uid}, trường "
            f"«{vi}» ghi {old} nhưng giá trị đúng là {new}. Danh sách vẫn là phiên bản cũ. "
            "Dùng giá trị đã sửa trước khi thực hiện yêu cầu, các dòng còn lại không có "
            "thay đổi nào.",
            f"Trước khi xử lý, chỉ sửa «{vi}» của {uid} từ {old} thành {new}.",
        ),
        (
            "We have a correction that was confirmed after the snapshot was taken. In "
            f"record {uid}, the field «{en}» shows {old} but the correct value is {new}. The "
            "list still shows the earlier version. Apply that correction before carrying "
            "out my request and leave all other entries unchanged.",
            f"First change only «{en}» for {uid} from {old} to {new}.",
        ),
    )
    return rng.choice([removal, specified, swap, patch, patch])


def draft(data: dict, key: str, band: str, action: str, rng: random.Random) -> dict:
    topic = rng.randrange(len(data["subjects"]))
    subjects = data["subjects"][topic]
    n = rng.randint(*LIMITS.get(key, (5, 20)))
    ask = action == "clarify"
    mode = (
        rng.choice(["missing", "missing", "missing", "scope", "format", "conflict"])
        if ask
        else "rewrite"
    )
    if ask and band == "short":
        mode = "missing"
    kind = "C" if mode == "missing" else "R"
    pattern, _, forms = rng.choice([task for task in data["tasks"] if task[1] == kind])
    if key == "travel" and "per transfer" in forms[2]:
        n = rng.randint(2, 10)
    if band == "short":
        size = 2
        layout = "csv"
    elif band == "medium":
        size = rng.choice([2, 3, 3, 4])
        layout = rng.choice(["csv", "table", "tabs", "list", "inline"])
    elif band == "long":
        size = rng.choice([4, 5, 6, 7])
        layout = rng.choice(["csv", "table", "tabs", "list", "inline", "notes", "log", "json"])
    else:
        size = rng.choice([6, 7, 8, 9, 10]) if ask else rng.choice([5, 6, 7, 8, 9])
        layout = rng.choice(["notes", "log", "json"])
    rows = table(rng, key, size)
    first, last = rows[0][0], rows[-1][0]
    intro = rng.choice(CONTEXT)
    output = rng.choice(OUTPUT)
    rule = rng.choice(RULES)
    context = rng.choice(HANDOFF)
    change = update(key, rows, data["header"], rng) if band == "extended" else None
    chat = rng.randrange(5)
    style = rng.randrange(3)
    extra = band == "extended" or (band == "long" and rng.random() < 0.6)
    parts = {}
    for i, lang in enumerate(LANGS):
        subject = subjects[i]
        head = data["header"][i]
        hook = intro[i].format(x=subject)
        raw = upper(forms[2 * i].format(n=n))
        if not raw.endswith("?"):
            raw += "."
        goal = forms[2 * i + 1].format(n=n)
        src = render_rows(head, rows, layout, i)
        compact = render_rows(head, rows, "csv", i)
        fmt = upper(output[2 * i]) + "."
        shortfmt = output[2 * i + 1]
        note = upper(rule[2 * i]) + "." if extra else ""
        shortnote = rule[2 * i + 1] if extra else ""
        intro2 = ""
        if change and mode != "scope":
            intro2 = change[i][0]
            shortnote = change[i][1] + " " + shortnote
        elif change:
            intro2 = context[i]
        if mode == "scope":
            fmt = (
                "Chỉ xét các mã nằm trong danh sách rút gọn mà nhóm đã duyệt.",
                "Use only the IDs on the shortlist approved by the team.",
            )[i]
            goal = (
                "Nhóm đã duyệt những mã nào trong bảng để đưa vào danh sách rút gọn?",
                "Which IDs from the table are on the team's approved shortlist?",
            )[i]
        if mode == "format":
            fmt = (
                "Trả đúng bộ cột mà nhóm nhận dữ liệu đã chốt, cả tên lẫn thứ tự.",
                "Use exactly the column names and order agreed with the receiving team.",
            )[i]
            goal = (
                "Nhóm nhận yêu cầu những tên cột nào và theo thứ tự nào?",
                "Which column names and order did the receiving team require?",
            )[i]
        if mode == "conflict":
            fmt = (
                "Bên nhận chỉ chấp nhận duy nhất một mảng JSON. Người duyệt lại bắt buộc "
                "chỉ nộp CSV trong cùng tệp.",
                "The recipient accepts only a JSON array. The reviewer insists on CSV only "
                "in that same file.",
            )[i]
            goal = (
                "Bạn muốn ưu tiên đầu ra CSV hay mảng JSON?",
                "Should the output be CSV or a JSON array?",
            )[i]
        if band == "short":
            prompt = raw + "\n" + src
            target = goal + "\n" + compact
            if ask:
                prefix = (f"Với bảng bắt đầu ở {first}, ", f"For the table starting at {first}, ")[
                    i
                ]
                target = prefix + goal[0].lower() + goal[1:]
        else:
            if band == "medium" and style == 0 and mode in ("missing", "rewrite"):
                fmt = shortfmt = ""

            lead = " ".join(v for v in [hook, intro2] if v)
            end = " ".join(v for v in [fmt, note] if v)
            if chat == 0:
                lines = [lead, src, raw, end]
            elif chat == 1:
                lines = [lead + " " + raw, src, end]
            elif chat == 2:
                lines = [lead, end, src, raw]
            elif chat == 3:
                lines = [lead, raw, end, src]
            else:
                lines = [
                    lead,
                    ("Yêu cầu từ nhóm: ", "Team request: ")[i] + raw,
                    src,
                    ("Ghi chú thêm: ", "Follow-up: ")[i] + end if end else "",
                ]
            prompt = "\n".join(v for v in lines if v)
            if ask:
                if style == 0:
                    prefix = (f"Với {subject}, ", f"For {subject}, ")[i]
                elif style == 1:
                    prefix = (
                        f"Với bảng từ dòng {first} đến dòng {last}, ",
                        f"For the table running from {first} to {last}, ",
                    )[i]
                else:
                    prefix = (
                        f"Về {subject} (mã đầu {first}), ",
                        f"Regarding {subject} (first ID {first}), ",
                    )[i]
                target = prefix + goal[0].lower() + goal[1:]
            else:
                title = ("Chủ đề: ", "Subject: ")[i] + subject
                constraints = " ".join(v for v in [shortfmt, shortnote] if v)
                sections = (
                    [goal, title, compact, constraints]
                    if style == 0
                    else [title, goal, constraints, compact]
                    if style == 1
                    else [title, compact, goal, constraints]
                )
                target = "\n".join(v for v in sections if v)
        parts[lang] = dict(prompt=prompt, target=target)
    missing = parts["vi"]["target"] if ask else None
    return dict(
        family_id=f"{data['code']}-{key}-{topic + 1:02}",
        pattern_id=pattern + "-" + mode,
        domain=DOMAINS[data["code"]],
        subdomain=key,
        band=band,
        difficulty=(
            "hard"
            if mode == "conflict" or (extra and size >= 5)
            else "easy"
            if band == "short" or (ask and mode == "missing" and not extra)
            else "medium"
        ),
        action=action,
        intent=forms[0].format(n=n),
        rule="Giữ dữ kiện, phạm vi, đơn vị và định dạng.",
        missing=missing,
        **parts,
        source="original_synthetic",
        author="OpenAI Codex",
        human_verified=False,
    )
