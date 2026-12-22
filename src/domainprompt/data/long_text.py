"""Generate original bilingual handovers and small, inert Python review cases."""

import random

from .long_cases import DOMAINS, LANGS

EVENTS = [
    ("đêm xem sao", "stargazing night"),
    ("ngày đổi sách", "book swap"),
    ("lớp vẽ ký họa", "sketching workshop"),
    ("hội chợ đồ cũ", "secondhand fair"),
    ("ngày hội làm vườn", "gardening day"),
    ("buổi đọc truyện", "story hour"),
    ("lớp gấp giấy", "origami class"),
    ("đêm nhạc mộc", "acoustic concert"),
    ("buổi tập hợp xướng", "choir rehearsal"),
    ("lớp làm diều", "kite workshop"),
    ("giải cờ vua", "chess tournament"),
    ("triển lãm gốm", "pottery exhibition"),
    ("buổi hướng dẫn phân loại rác", "recycling workshop"),
    ("lớp thư pháp", "calligraphy class"),
    ("buổi gặp mặt cựu học viên", "alumni gathering"),
    ("lớp đan len", "knitting class"),
    ("ngày làm sạch bờ hồ", "lakeside cleanup"),
    ("buổi chiếu phim", "film screening"),
    ("trò chơi tìm kho báu", "treasure hunt"),
    ("lớp làm bánh", "baking workshop"),
    ("hội diễn múa rối", "puppet show"),
    ("cuộc thi kể chuyện", "storytelling contest"),
    ("lớp in tranh", "printmaking class"),
    ("ngày hội cờ bàn", "board game day"),
]
G_JOBS = [
    (
        "viết tin nhắn gửi nhóm trực, tách phần đã chốt và việc cần kiểm tra",
        "write a message to the duty team separating confirmed details from checks",
    ),
    (
        "làm kịch bản bàn giao bằng lời cho người dẫn, theo thứ tự thời gian",
        "draft a spoken handover for the host in chronological order",
    ),
    (
        "soạn phần hỏi đáp cho nhóm đón khách, mỗi mục xử lý một vấn đề",
        "prepare a reception team FAQ, one issue per entry",
    ),
    (
        "chuyển ghi chú thành checklist trước giờ mở cửa, đánh dấu việc có điều kiện",
        "turn the notes into a pre-opening checklist and mark conditional tasks",
    ),
    (
        "lập bảng hai cột gồm quyết định và ảnh hưởng đến người trực",
        "make a two-column table of decisions and their impact on volunteers",
    ),
    (
        "viết email cho nhóm điều phối, nêu việc gấp trước và tránh giọng ra lệnh",
        "draft an email to coordinators with urgent items first and avoid giving orders",
    ),
]
G_GAPS = [
    (
        "Nhớ ghi đúng cả giờ kết thúc đã duyệt.",
        "Include the approved closing time as well.",
        "giờ kết thúc nào đã được duyệt",
        "what closing time was approved",
    ),
    (
        "Nhất định phải có tên đội chịu trách nhiệm mở cửa theo phân công.",
        "Include the assigned team responsible for unlocking the venue.",
        "đội nào được phân công mở cửa",
        "which team was assigned to unlock the venue",
    ),
    (
        "Bản cuối cần ghi đúng chính sách nhận khách chưa đăng ký.",
        "The final version must cover the actual walk-in policy.",
        "quy định nhận khách chưa đăng ký là gì",
        "what is the walk-in policy",
    ),
    (
        "Cần có cả hạn chót xác nhận của người trực theo lịch chung.",
        "Include the official deadline for volunteers to confirm attendance.",
        "hạn xác nhận của người trực là khi nào",
        "when must volunteers confirm attendance",
    ),
]


def event(band: str, ask: bool, rng: random.Random) -> tuple:
    ix = rng.randrange(len(EVENTS))
    place, backup = rng.sample("ABCDGHKMNP", 2)
    hour = rng.randint(9, 18)
    cap = rng.randint(20, 65)
    hold = rng.randint(2, 8)
    delay = rng.choice([10, 15, 20, 25, 30])
    j = rng.randrange(len(G_JOBS))
    gap = rng.choice(G_GAPS)
    facts = [
        (
            f"Điểm tập trung ở sảnh {place}, mọi người nhớ tới lúc {hour}:00 để kịp gặp nhóm trực.",
            f"Everyone should meet the duty team in lobby {place} at {hour}:00.",
            f"Hẹn nhóm trực tại sảnh {place} lúc {hour}:00.",
            f"Meet duty team in lobby {place} at {hour}:00.",
        ),
        (
            f"Sức chứa tối đa là {cap} người tính cả {hold} người hỗ trợ, đừng cộng thêm nhóm "
            "này vào tổng.",
            f"The venue holds at most {cap} people including the {hold} helpers, so don't count "
            "them twice.",
            f"Tối đa {cap} người kể cả {hold} hỗ trợ.",
            f"Capacity {cap} including {hold} helpers.",
        ),
    ]
    if band != "medium":
        more = [
            (
                f"Nếu trời mưa thì người trực chuyển điểm hẹn sang sảnh {backup}, còn giờ vẫn "
                "như cũ. Đừng thông báo đổi chỗ khi chưa mưa.",
                "Only if it rains should the duty team move the meeting point to lobby "
                f"{backup}. Keep the same time and don't announce a move before it rains.",
                f"Chỉ khi mưa mới báo chuyển sang sảnh {backup}, giữ giờ.",
                f"Only if raining announce a move to lobby {backup}, same time.",
            ),
            (
                f"Có bạn đề nghị chờ người đi muộn, nhưng nhóm đã thống nhất sau {delay} phút "
                "sẽ trả các chỗ trống cho ban tổ chức.",
                "Someone suggested waiting for late arrivals. The agreed policy is to release "
                f"unused places back to the organizers after {delay} minutes.",
                f"Sau {delay} phút trả chỗ trống cho ban tổ chức.",
                f"Release unused places to organizers after {delay} minutes.",
            ),
            (
                "Lưu ý với đội trực là khách đi xe đạp vào từ phía đông, lối phía nam đang sửa "
                "nên không chỉ ai qua lối ấy.",
                "Tell volunteers to direct cyclists to the east entrance. The south entrance "
                "is under repair and must not be used.",
                "Hướng xe đạp vào phía đông, tránh cửa nam đang sửa.",
                "Direct cyclists east. Avoid south entrance under repair.",
            ),
            (
                "Chuyện điểm danh, mọi người thống nhất chỉ ghi tổng từng nhóm, bỏ hẳn ý định "
                "ghi tên từng khách từ bản nháp nhé.",
                "For check-in we agreed to record only totals by group. Drop the earlier "
                "suggestion of taking down every visitor's name.",
                "Điểm danh chỉ ghi tổng theo nhóm, không ghi tên.",
                "Check-in by group totals only, no names.",
            ),
            (
                "Bên hậu cần dặn phải chừa lối xe lăn cạnh bàn đón tiếp ngay cả khi có người "
                "chờ xếp hàng.",
                "The logistics team asked us to keep the wheelchair route by reception clear "
                "even if a line forms.",
                "Giữ lối xe lăn cạnh bàn đón thông thoáng cả khi xếp hàng.",
                "Keep reception wheelchair access clear even during queuing.",
            ),
            (
                "Trước khi mở cửa phải kiểm tra loa, nếu không dùng được thì lấy bảng viết "
                "tay. Không có loa dự phòng.",
                "Before opening, check the speaker. There is no spare, so if it fails, use the "
                "handwritten signs instead.",
                "Trước mở cửa thử loa, hỏng dùng bảng viết tay vì không có loa dự phòng.",
                "Test speaker before opening. If broken use handwritten signs, no spare.",
            ),
            (
                "Nếu hết chỗ, quầy trực ghi số người còn chờ rồi báo điều phối, tuyệt đối "
                "không hứa sẽ có thêm suất.",
                "If full, the desk should count those still waiting and notify the "
                "coordinator. Do not promise extra places.",
                "Hết chỗ thì báo điều phối số người chờ, không hứa thêm suất.",
                "If full, report waiting count to coordinator. Promise no extra places.",
            ),
            (
                "Khi ra về, đội trực gom lại thẻ và bàn giao cho bàn lễ tân. Thẻ hỏng phải để "
                "riêng để tránh phát lại.",
                "On departure volunteers must return badges to reception and separate damaged "
                "ones to keep them out of circulation.",
                "Cuối buổi trực trả thẻ cho lễ tân, tách thẻ hỏng.",
                "Volunteers return badges to reception at end, separate damaged ones.",
            ),
        ]
        facts += rng.sample(more, rng.choice([3, 4]) if band == "long" else 6)
    rng.shuffle(facts)
    revision = rng.choice([5, 10, 15])
    if band == "extended":
        facts.append(
            (
                "Điều phối vừa gọi lại sau cuộc họp. Giờ tập trung ở trên đã được gửi nhầm, "
                f"phải lùi {revision} phút cho tất cả các nhóm. Chỉ đưa giờ đã điều chỉnh vào "
                "bản gửi đi. Những mốc tương đối vẫn tính từ lúc tập trung thực tế.",
                "The coordinator just called after the meeting. The gathering time in the "
                f"earlier note went out by mistake. Move it {revision} minutes later for every "
                "group. In the version you send, show only the corrected time. All relative "
                "deadlines still run from the actual gathering.",
                f"Đính chính cho mọi nhóm: lùi giờ hẹn {revision} phút, chỉ nêu giờ mới và tính "
                "mốc tương đối từ đó.",
                f"Correction for all: meet {revision} minutes later. Show only corrected time "
                "and base relative deadlines on it.",
            )
        )
    parts = {}
    chat = rng.choice([True, False])
    for i, lang in enumerate(LANGS):
        name = EVENTS[ix][i]
        job = G_JOBS[j][i]
        request = (f"Nhờ bạn {job} cho {name} nhé.", f"For the {name}, please {job}.")[i]
        pieces = [s[i] for s in facts]
        if chat:
            speakers = [("Trực", "Duty team"), ("Điều phối", "Coordinator")]
            pieces = [speakers[k % 2][i] + ": " + p for k, p in enumerate(pieces)]
        raw = [request, *pieces] if j % 2 else [*pieces, request]
        if ask:
            raw.append(gap[i])
            target = (
                f"Với {name} (sảnh {place}, sức chứa {cap}), {gap[2]}?",
                f"For the {name} (lobby {place}, capacity {cap}), {gap[3]}?",
            )[i]
        else:
            target = (f"Hãy {job} cho {name}.\n", f"For the {name}, {job}.\n")[i]
            target += " ".join(f[i + 2] for f in facts)
        parts[lang] = dict(prompt=("\n" if chat else " ").join(raw), target=target)
    return (
        f"event-{ix:02}",
        f"handover-{j}",
        G_JOBS[j][0],
        "Giữ các điều kiện và áp dụng đính chính cuối nếu có.",
        parts,
    )


S_JOBS = [
    (
        "viết test pytest cho hành vi hiện tại, có cả đầu vào rỗng",
        "write pytest tests for current behavior, including empty input",
    ),
    (
        "viết docstring nêu kiểu đầu vào, đầu ra và ví dụ gọi hàm",
        "write a docstring covering input and output types and a sample call",
    ),
    (
        "đề xuất cách viết dễ đọc hơn, giữ nguyên chữ ký và kết quả",
        "propose a more readable implementation with the same signature and result",
    ),
    (
        "mô tả luồng chạy cho lập trình viên mới, chỉ rõ chỗ có thể mất dữ liệu",
        "explain the flow to a new developer and highlight where data may be lost",
    ),
    (
        "lập bảng ca kiểm thử biên với đầu vào, kết quả mong đợi và lý do",
        "make a boundary test table with input, expected result and rationale",
    ),
    (
        "đánh giá chi phí thời gian và bộ nhớ theo độ dài danh sách, giải thích giả định",
        "assess time and memory costs as a function of list length and explain assumptions",
    ),
]
S_GAPS = [
    (
        "Nhớ đối chiếu cả với quy tắc xử lý số âm đã chốt, kể cả khi hàm hiện làm khác.",
        "Also compare against our agreed rule for negatives even if the code behaves differently.",
        "quy tắc đã chốt cho số âm là gì",
        "what rule was agreed for negative inputs",
    ),
    (
        "Bản gửi phải đúng mẫu tài liệu riêng của nhóm.",
        "The submission must follow our team's custom documentation template.",
        "bạn có thể cung cấp mẫu tài liệu của nhóm không",
        "could you share the team's documentation template",
    ),
    (
        "Đánh dấu rõ có vượt giới hạn số phần tử đầu vào trong hợp đồng hay không.",
        "State whether the example exceeds the contract's input length limit.",
        "giới hạn độ dài đầu vào theo hợp đồng là bao nhiêu",
        "what is the contract's input length limit",
    ),
]


def snippet(band: str, ask: bool, rng: random.Random) -> tuple:
    names = (
        "sizes waits totals scores levels offsets samples"
        + " widths counts weights ranks depths ages"
    )
    var = rng.choice(names.split())
    n = rng.randint(3, 45)
    m = rng.randint(2, 9)
    bodies = [
        ("cap", f"[min(x, {n}) for x in {var}]"),
        ("above", f"[x for x in {var} if x > {n}]"),
        ("first", f"{var}[:{n}]"),
        ("scale", f"[x * {m} for x in {var} if x <= {n}]"),
        ("rank", f"sorted({var}, reverse=True)[:{n}]"),
        ("total", f"sum(x for x in {var} if x >= {n})"),
        ("stride", f"{var}[::{m}]"),
        ("offset", f"[x - {n} for x in {var}]"),
        ("select", f"[x for x in {var} if x % {m} == 0]"),
        ("bound", f"[max(-{n}, min(x, {n})) for x in {var}]"),
        ("dedup", f"sorted(set({var}))[:{n}]"),
        ("count", f"sum(x < {n} for x in {var})"),
    ]
    op, body = rng.choice(bodies)
    fn = f"{op}_{var}"
    code = f"def {fn}({var}):\n    return {body}"
    sample = [n, 0, n - 1, n + 1, n, -m, rng.randint(47, 99)]
    rng.shuffle(sample)
    j = rng.randrange(len(S_JOBS))
    gap = rng.choice(S_GAPS)
    options = [
        (
            "Đừng đề xuất thư viện khác. Môi trường bên mình đã khóa danh sách phụ thuộc và "
            "đợt này sẽ không thay đổi.",
            "Don't recommend any new libraries. Our environment has a frozen dependency list "
            "and that won't change for this release.",
            "Không thêm thư viện.",
            "No new libraries.",
        ),
        (
            "Đầu vào có thể chứa các phần tử trùng nhau. Đừng giả định dữ liệu đã được sắp xếp "
            "từ trước ở nơi gọi.",
            "The input can have duplicates. Please don't assume that the caller already sorted "
            "the list before passing it in.",
            "Có thể trùng và chưa sắp xếp.",
            "Allow unsorted input and duplicates.",
        ),
        (
            "Mấy bạn đọc bản này đang học Python, nếu dùng thuật ngữ khó thì giải thích ngắn "
            "ngay khi dùng lần đầu.",
            "The readers are learning Python. If a technical term comes up, give a brief "
            "explanation the first time you use it.",
            "Giải thích thuật ngữ khó khi mới dùng.",
            "Explain unfamiliar terms on first use.",
        ),
        (
            "Không chạy mã. Nhóm chỉ muốn phân tích tĩnh và không muốn có số đo tốc độ tự ước "
            "chừng trong bản trả lời.",
            "Don't run anything. The team only wants static analysis and does not want guessed "
            "timings presented as measurements.",
            "Chỉ phân tích tĩnh, không bịa thời gian chạy.",
            "Static analysis only, no invented timings.",
        ),
        (
            "Nếu bạn đề cập việc hàm có làm thay đổi danh sách ban đầu hay không, chỉ ra biểu "
            "thức làm căn cứ cho nhận định đó.",
            "If you say whether the original list is modified, point to the expression "
            "supporting that claim in the function.",
            "Dẫn biểu thức nếu nói về thay đổi đầu vào.",
            "Cite expression if discussing input mutation.",
        ),
        (
            "Bỏ qua tình huống có chuỗi hoặc số thực, đó là đầu việc riêng do người phụ trách "
            "kiểm tra kiểu dữ liệu làm.",
            "Leave out strings and floating point values. They are a separate task for the "
            "developer working on type validation.",
            "Bỏ qua chuỗi và số thực.",
            "Exclude strings and floats.",
        ),
        (
            "Đừng tự đặt ý nghĩa nghiệp vụ cho tên biến. Bên mình đã đổi tên trong ví dụ, chỉ "
            "quan tâm tới hành vi đoạn mã.",
            "Don't infer business meaning from variable names. We renamed them for this "
            "example and only care about what the code does.",
            "Không đoán nghiệp vụ từ tên.",
            "Infer no business meaning from names.",
        ),
        (
            "Phần giải thích sẽ được đưa vào tài liệu dạng Markdown. Đặt tên hàm và tên biến "
            "trong dấu backtick khi nhắc trong văn bản.",
            "The explanation goes in Markdown documentation. Wrap function and variable names "
            "in backticks when referring to them in prose.",
            "Markdown, tên trong văn xuôi dùng backtick.",
            "Use Markdown, backticks for names in prose.",
        ),
        (
            "Nếu đề cập đầu vào âm, nhớ phân biệt điều quan sát được từ mã với quy tắc mong "
            "muốn mà nhóm sản phẩm đưa ra.",
            "If discussing negative values, distinguish what the implementation does from any "
            "desired rule provided by the product team.",
            "Phân biệt hành vi và yêu cầu với số âm.",
            "Separate behavior from requirements for negatives.",
        ),
    ]
    selected = rng.sample(options, dict(medium=0, long=3, extended=8)[band])
    parts = {}
    for i, lang in enumerate(LANGS):
        job = S_JOBS[j][i]
        lead = (
            "Đồng nghiệp gửi mình hàm Python này. Đầu vào là danh sách số nguyên.",
            "A colleague sent me this Python function. It takes a list of integers.",
        )[i]
        request = (f"Bạn giúp mình {job} nhé.", f"Could you {job}?")[i]
        fixture = (
            f"Nhớ dùng cả ví dụ này trong câu trả lời: {sample}.",
            f"Please include this example in the response too: {sample}.",
        )[i]
        notes = [s[i] for s in selected]
        if band == "extended":
            notes.append(
                (
                    "Người duyệt vừa sửa một ý sau khi đọc bản nháp. Nếu có đề xuất chỉnh mã, "
                    "hãy tách nó khỏi mô tả hiện trạng bằng tiêu đề riêng để người mới không "
                    "nhầm giữa hai phiên bản.",
                    "The reviewer just changed one detail after reading the draft. If changes "
                    "to the code are suggested, put them under a separate heading from the "
                    "description of current behavior so that new developers can tell the "
                    "versions apart.",
                )[i]
            )
        lines = (
            [lead, code, fixture, request] if j % 2 else [request, lead, code, fixture]
        ) + notes
        if ask:
            lines.append(gap[i])
            target = (
                f"Với hàm {fn} và mẫu {sample}, {gap[2]}?",
                f"For {fn} with sample {sample}, {gap[3]}?",
            )[i]
        else:
            goal = (
                f"Hãy {job} cho hàm Python nhận danh sách số nguyên. Dùng cả mẫu {sample}.",
                f"For this Python function taking a list of integers, {job}. Include sample "
                f"{sample}.",
            )[i]
            sections = [goal, code] + [s[i + 2] for s in selected]
            if band == "extended":
                sections.append(
                    (
                        "Nếu có sửa mã, tách đề xuất và hiện trạng bằng tiêu đề riêng.",
                        "Use separate headings for proposed edits, if any, and current behavior.",
                    )[i]
                )
            target = "\n".join(sections)
        parts[lang] = dict(prompt="\n".join(lines), target=target)
    return (
        f"python-{op}",
        f"code-{j}",
        S_JOBS[j][0],
        "Giữ mã nguồn và mẫu đầu vào khi viết lại.",
        parts,
    )


def text_case(data: dict, key: str, band: str, action: str, rng: random.Random) -> dict:
    code = data["code"]
    ask = action == "clarify"
    family, pattern, intent, rule, parts = (event if code == "G" else snippet)(band, ask, rng)
    return dict(
        family_id=f"{code}-{family}",
        pattern_id=f"{code}-{pattern}-{action}",
        domain=DOMAINS[code],
        subdomain="events" if code == "G" else "python",
        band=band,
        difficulty="hard"
        if band == "extended" or ("code-5" in pattern and not ask)
        else "medium"
        if not ask or band == "long"
        else "easy",
        action=action,
        intent=intent,
        rule=rule,
        missing=parts["vi"]["target"] if ask else None,
        **parts,
        source="original_synthetic",
        author="OpenAI Codex",
        human_verified=False,
    )
