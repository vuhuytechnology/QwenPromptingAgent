"""Prepare a pinned handoff and additional paired, synthetic decision problems for review."""

import json
import random
import re
from collections import Counter

from scripts.data.apply_long_repairs import PATCH_SHA, RETURN
from scripts.data.assign_long_v2 import ROOT2
from scripts.data.extend_long import fit, sections
from scripts.data.reconcile_long import digits
from scripts.data.release_long_v2 import FINAL, group
from scripts.data.review_long_both import content_flags
from scripts.data.select_long import lines, save

from domainprompt.data.expansion_audit import BASE, E5
from domainprompt.data.long_cases import (
    CONFIG,
    DOMAINS,
    LANGS,
    OUTPUT,
    RULES,
    render_rows,
    spec,
    upper,
)
from domainprompt.data.phase2 import ROOT, digest, normalized, require

B = ROOT2 / "gemini_neon"
RUN = ROOT2 / "integration"
A_MANIFEST = "b786bcd5b04eb81a3fc0981ff1d839522568f564150211ea2156a93b60124ee9"
B_MANIFEST = "31e76cd82e6675baae0ffb665f11c0bcc0c3c2f3eea786c057337cb92597e1f4"
CONTEXTS = CONFIG / "v2_supplement_contexts.txt"
TASKS = CONFIG / "v2_supplement_tasks.txt"
HOLD = {"domain_rule", "pii_rule", "special", "digits_vi_en", "value_change"}


def verify_delivery() -> tuple:
    require(
        digest(FINAL / "manifest.json") == A_MANIFEST and digest(B / "manifest.json") == B_MANIFEST,
        "handoff revision",
    )
    parent = json.loads((FINAL / "manifest.json").read_bytes())
    partner = json.loads((B / "manifest.json").read_bytes())
    for folder, files in ((FINAL, parent["sha256"]), (B, partner["files"])):
        for name, v in files.items():
            require(
                re.fullmatch(r"[a-z0-9_]+\.(jsonl|md|py)", name) is not None, "unexpected filename"
            )
            path = folder / name
            sha = v["sha256"] if isinstance(v, dict) else v
            require(digest(path) == sha, name + " digest")
            if isinstance(v, dict):
                require(path.stat().st_size == v["bytes"], name + " size")
    require(digest(RETURN) == PATCH_SHA == parent["partner_repairs"], "repair file changed")
    old = list(lines(FINAL / "candidate_pairs.jsonl"))
    require(
        len(old) == 11761
        and all(
            not r["human_verified"]
            and not r["approved_for_training"]
            and not r["approved_for_evaluation"]
            for r in old
        ),
        "A eligibility",
    )
    fresh = []
    for code in "CM":
        d = DOMAINS[code]
        file = B / (d + ".jsonl")
        batch = list(lines(file))
        require(len(batch) == partner["shortfalls"][d]["delivered"] == 100, "B count")
        for i, r in enumerate(batch, 1):
            g = r["group_id"]
            require(
                g == f"LP2-{code}-{i:05d}"
                and r["domain"] == d
                and r["source"] == "original_synthetic"
                and r["author"] == "Gemini Neon"
                and r["human_verified"] is False,
                g + " lineage",
            )
            require(
                r["band"] in ("medium", "long", "extended")
                and r["difficulty"] in ("easy", "medium", "hard")
                and all(
                    isinstance(r[k], str) and r[k].strip()
                    for k in ("intent", "rule", "subdomain", "family_id", "pattern_id")
                ),
                g + " schema",
            )
            require(
                (r["action"] == "rewrite" and r["missing"] is None)
                or (
                    r["action"] == "clarify"
                    and isinstance(r["missing"], str)
                    and r["missing"].strip()
                ),
                g,
            )
            flags = content_flags(r)
            for lang in LANGS:
                require(
                    set(r[lang]) == {"prompt", "target"}
                    and all(isinstance(v, str) and v.strip() for v in r[lang].values()),
                    g,
                )
                x, y = r[lang]["prompt"], r[lang]["target"]
                if r["action"] == "rewrite":
                    if set(digits(x)) != set(digits(y)):
                        flags.add("value_change")
                    require(normalized(x) != normalized(y), g)
                else:
                    require(y.endswith("?") and y.count("?") == 1, g)
            r.update(
                resolution="new_b",
                parent_file=file.relative_to(ROOT).as_posix(),
                parent_manifest=B_MANIFEST,
                notation_flags=sorted(flags),
                state="pending_review",
                approved_for_training=False,
                approved_for_evaluation=False,
            )
        fresh.extend(batch)
    require(len({r["group_id"] for r in old + fresh}) == len(old + fresh), "overlapping IDs")
    return old, fresh


def catalog() -> dict:
    topics = sections(CONTEXTS)
    deck = {}
    for (code, key, vi, en), tasks in sections(TASKS).items():
        require(len(tasks) == 10 and len(topics[code,]) == 80, key)
        for i, subject in enumerate(topics[code,], 1):
            for j, (mode, *words) in enumerate(tasks, 1):
                require((mode == "R" and len(words) == 2) or (mode == "C" and len(words) == 4), key)
                deck[code, key, i, j] = (subject, (vi, en), mode, words)
    require(len(deck) == 12800, "catalog size")
    return deck


def table(key: str, size: int, rng: random.Random) -> list:
    ri = rng.randint
    groups = rng.sample(list("DEFGHJKLNPRT"), min(size, ri(2, 4)))

    def team() -> str:
        return rng.choice(groups)

    def codes() -> str:
        return "+".join(sorted(rng.sample(list("ABCDJKL"), ri(1, 3))))

    result = []
    for num in rng.sample(range(11, 96), size):
        idx = rng.choice("QWTHKXRVN") + str(num)
        match key:
            case "retention":
                cap = rng.choice((14, 30, 45, 60, 90, 120))
                vals = [ri(2, cap + 65), cap, rng.choice(("Y", "N", "N"))]
            case "authority":
                vals = [team(), team(), team()]
            case "return":
                issued = ri(12, 95)
                done = ri(3, issued)
                vals = [issued, done, ri(0, issued - done)]
            case "waiver" | "temporal":
                begin = ri(1, 45)
                vals = [begin, begin + ri(1, 18), team() if key == "waiver" else ri(15, 370)]
            case "drill":
                goal = rng.choice((15, 30, 45, 55, 60, 90))
                vals = [goal, ri(6, goal + 40), team()]
            case "learning" | "evidence":
                count = ri(20, 99)
                seen = ri(8, count)
                vals = [count, seen, ri(1, seen) if key == "learning" else ri(0, seen // 2)]
            case "access":
                vals = [codes(), codes(), codes()]
            case "confusion":
                vals = [ri(15, 192), ri(0, 54), ri(1, 45)]
            case "agreement":
                vals = [ri(9, 96), ri(12, 150), ri(1, 42)]
            case "calibration":
                count = ri(30, 240)
                pred = ri(10, 90)
                vals = [count, max(0, min(count, round(count * (pred + ri(-14, 14)) / 100))), pred]
            case "serving":
                vals = [rng.choice([4, 8, 16, 32, 64, 128]), ri(8, 140), ri(180, 900)]
            case "drift":
                n = ri(30, 370)
                vals = [ri(30, 330), n, ri(5, n - 1)]
            case "paired":
                vals = [ri(22, 250), ri(2, 44), ri(1, 42), ri(0, 56)]
            case "transfer":
                vals = [ri(70, 99), ri(50, 92), ri(4, 98)]
            case _:
                raise ValueError(key)
        result.append([idx, *map(str, vals)])
    return result


def amend(rows: list, head: tuple, rng: random.Random) -> tuple:
    a, b = rng.sample(rows[1:] if len(rows) > 2 else rows, 2)
    choice = rng.randrange(4)
    if choice == 0:
        return (
            (
                f"Đính chính sau khi chốt danh sách. Dòng {a[0]} là bản mô phỏng bị nhập lẫn vào "
                "phiên thật. Hãy bỏ dòng này trước khi áp dụng yêu cầu. Giữ nguyên các dòng khác "
                "kể cả những dòng có giá trị gần giống.",
                f"Correction after sign-off. Entry {a[0]} belongs to a rehearsal that was mixed "
                "into this round during import. Exclude it before applying the request. Keep every "
                "other record, even if some of its figures happen to be similar.",
            ),
            (f"Loại riêng {a[0]} trước khi xử lý.", f"Exclude only {a[0]} before processing."),
        )
    if choice == 1:
        return (
            (
                f"Người phụ trách vừa báo dữ liệu hai dòng {a[0]} và {b[0]} đúng nhưng mã bị "
                "gán ngược khi xuất. Hoán đổi hai mã đó trước khi tính. Không tráo các ô khác, "
                "không sắp lại thứ tự và dùng mã đã sửa khi ghi kết quả.",
                f"The owner just confirmed that {a[0]} and {b[0]} were assigned each other's "
                "identifiers during export. Swap just those identifiers before processing. Do not "
                "move any other values or reorder entries. Refer to the corrected codes in the "
                "result.",
            ),
            (
                f"Chỉ hoán đổi mã {a[0]} và {b[0]} trước khi xử lý. Dùng mã đã sửa.",
                f"Swap only IDs {a[0]} and {b[0]} first. Report corrected codes.",
            ),
        )
    if choice == 2:
        a = rows[rng.randint(1, len(rows) - 2)]
        return (
            (
                f"Chủ trì đã thay đổi phạm vi sau cuộc họp. Chỉ xử lý từ dòng đầu đến hết dòng "
                f"{a[0]} theo thứ tự được gửi. Phần ở sau thuộc kỳ sau và không được dùng để so, "
                "lập mốc hay tính tổng cho kỳ hiện tại.",
                "The chair changed the scope after our meeting. Only process the entries from "
                f"the first through {a[0]}, inclusive, in the sequence shown. Later records "
                "belong to the next cycle and must be excluded from comparisons, baselines and "
                "totals.",
            ),
            (
                f"Chỉ xét từ dòng đầu đến hết {a[0]} theo thứ tự gốc.",
                f"Use only the prefix ending at {a[0]} inclusive, in input order.",
            ),
        )
    return (
        (
            f"Biên bản bổ sung yêu cầu làm hai lần. Giữ nguyên toàn bộ dữ liệu ở lần đầu. Sau đó "
            f"loại đồng thời {a[0]} và {b[0]} rồi làm lại cùng yêu cầu. Chỉ rõ kết luận nào "
            "thay đổi "
            "khi bỏ hai mã ấy và không ghép số liệu giữa hai lần.",
            "The revised brief calls for two passes. Use the entire input first. Then exclude "
            f"{a[0]} and {b[0]} together and repeat the same task. Identify conclusions that "
            "change when these two entries are left out. Keep the calculations for the two "
            "passes separate.",
        ),
        (
            f"Làm toàn bảng rồi làm lại khi bỏ {a[0]} và {b[0]}. Tách kết quả, nêu thay đổi.",
            f"Run on all rows, then without {a[0]} and {b[0]}. Keep results separate and state "
            "changes.",
        ),
    )


def draw(card: tuple, details: tuple, band: str, rng: random.Random) -> dict:
    code, key, topic, task = card
    subject, header, mode, words = details
    ask = mode == "C"
    count = rng.choice(
        {"medium": [2, 3, 3, 4], "long": [4, 5, 6, 7], "extended": [6, 7, 8, 9, 10]}[band]
    )
    rows = table(key, count, rng)
    style = rng.randrange(6)
    layout = rng.choice(
        {
            "medium": ["tabs", "list", "inline", "csv"],
            "long": ["notes", "json", "log", "table", "tabs"],
            "extended": ["notes", "log", "json"],
        }[band]
    )
    constraint = rng.choice(RULES)
    fmt = rng.choice(OUTPUT)
    revision = (
        amend(rows, header, rng)
        if band == "extended" or (count >= 5 and band == "long" and style == 4)
        else None
    )
    n = rng.randint(4, 26)
    if key in ("learning", "drift"):
        n = rng.randint(50, 90)
    if key == "serving":
        n = rng.randint(330, 850)
    if key == "calibration":
        n = rng.randint(2, 10)
    if key == "confusion" or key == "transfer" and task == 6:
        n = rng.randint(2, 8)
    lead = rng.choice(
        [
            ("Mình đang rà phần", "I'm reviewing"),
            ("Chủ đề cuộc họp là", "The meeting covers"),
            ("Đây là ghi chép về", "Here are my notes on"),
            ("Nhờ xem giúp phần", "Please take a look at"),
            ("Bên mình đang đối soát phần", "Our team is reconciling the records for"),
        ]
    )
    question = rng.randrange(3)
    output = {}
    args = dict(a=rows[0][0], n=n)
    for idx, lang in enumerate(LANGS):
        topic_text = subject[idx]
        context = (lead[idx] + " " + topic_text + ".") if style != 1 else upper(topic_text)
        raw = render_rows(header[idx], rows, layout, idx)
        compact = render_rows(header[idx], rows, "csv", idx)
        job = words[idx].format(**args)
        source = [
            ("Ý cần xử lý: ", "What we need: "),
            ("", ""),
            ("Nhóm nhắn: ", "Team message: "),
            ("Bên duyệt muốn như sau. ", "The reviewer asked for this. "),
            ("", ""),
            ("Đầu việc của mình là thế này. ", "This is my assignment. "),
        ][style][idx] + job
        fmt_in = upper(fmt[2 * idx]) + "." if band != "medium" or style in (0, 1, 5) else ""
        fmt_out = fmt[2 * idx + 1] if fmt_in else ""
        note = (
            upper(constraint[2 * idx]) + "."
            if band == "extended" or band == "long" and style % 2
            else ""
        )
        short = constraint[2 * idx + 1] if note else ""
        if key == "retention":
            legend = ("Y là có, N là không.", "Y means yes, N means no.")[idx]
        elif key == "access":
            legend = ("Dấu + ngăn các mã.", "A plus sign separates codes.")[idx]
        else:
            legend = ""
        late, patch = (revision[0][idx], revision[1][idx]) if revision else ("", "")
        pieces = [
            [context, source, legend, raw, note, late, fmt_in],
            [context, legend, raw, source, fmt_in, note, late],
            [context, fmt_in, source, raw, legend, late, note],
            [context, note, raw, legend, source, late, fmt_in],
            [context, legend, source, fmt_in, late, raw, note],
            [context, fmt_in, raw, legend, note, late, source],
        ][style]
        prompt = "\n".join(v for v in pieces if v)
        if ask:
            ref = rows[0][0]
            prefix = [
                (f"Với {topic_text}, ", f"For {topic_text}, "),
                (f"Trong bảng bắt đầu từ {ref}, ", f"For the list starting at {ref}, "),
                (
                    f"Về {topic_text} (mã đầu {ref}), ",
                    f"Regarding {topic_text} (first code {ref}), ",
                ),
            ][question][idx]
            target = prefix + words[2 + idx] + "?"
        else:
            heading = ("Phạm vi: ", "Scope: ")[idx] + topic_text
            req = ("Yêu cầu: ", "Task: ")[idx] + job
            tail = " ".join(v for v in (fmt_out, short) if v)
            parts = [
                [heading, patch, req, legend, compact, tail],
                [req, heading, legend, compact, patch, tail],
                [heading, legend, compact, patch, req, tail],
            ][(style + 1) % 3]
            target = "\n".join(v for v in parts if v)
        output[lang] = dict(prompt=prompt, target=target)
    return dict(
        family_id=f"{code}3-{key}-{topic:02}",
        pattern_id=f"{code}3-{key}-{task:02}",
        domain=DOMAINS[code],
        subdomain=key,
        action="clarify" if ask else "rewrite",
        band=band,
        difficulty="hard"
        if revision or key in ("paired", "calibration") and not ask
        else "easy"
        if ask and not note
        else "medium",
        source="original_synthetic",
        author="OpenAI Codex",
        intent=words[0].format(**args),
        missing=output["vi"]["target"] if ask else None,
        rule="Giữ nguyên số liệu, đơn vị, phạm vi, đính chính và định dạng.",
        resolution="supplement",
        human_verified=False,
        approved_for_training=False,
        approved_for_evaluation=False,
        state="pending_review",
        **output,
    )


def quotas() -> Counter:
    cfg = spec()
    q = Counter()
    for code in "CM":
        d = DOMAINS[code]
        for band in ("medium", "long", "extended"):
            n = cfg["quotas"][d][band]
            q[d, band, "rewrite"] = round(n * 0.7)
            q[d, band, "clarify"] = n - round(n * 0.7)
    return q


def build(old: list, partner: list) -> list:
    from transformers import AutoTokenizer

    require(digest(BASE / "tokenizer.json") == spec()["tokenizer_sha256"], "Qwen hash")
    tok = AutoTokenizer.from_pretrained(BASE, local_files_only=True, trust_remote_code=False)
    e5 = AutoTokenizer.from_pretrained(E5, local_files_only=True, trust_remote_code=False)
    deck = catalog()
    seeds = old + partner
    required = quotas() - Counter(group(r) for r in old)
    rng = random.Random(2242)
    seen = {
        key: {normalized(r[lang][key]) for r in seeds for lang in LANGS}
        for key in ("prompt", "target")
    }
    used = set()
    out = []
    for code in "CM":
        number = 0
        for band in ("extended", "long", "medium"):
            for action in ("rewrite", "clarify"):
                count = required[DOMAINS[code], band, action]
                want = round(count * dict(medium=1.58, long=1.75, extended=2.4)[band])
                got = 0
                for _ in range(35):
                    cards = [
                        k
                        for k, v in deck.items()
                        if k[0] == code and k not in used and v[2] == action[0].upper()
                    ]
                    rng.shuffle(cards)
                    cards = cards[: max(40, min(360, 2 * (want - got)))]
                    attempts = [draw(k, deck[k], band, rng) for k in cards]
                    available = {id(r) for r in fit(attempts, band, tok, e5)}
                    for k, r in zip(cards, attempts, strict=True):
                        if id(r) not in available or content_flags(dict(r, group_id="draft")):
                            continue
                        forms = {key: {normalized(r[lang][key]) for lang in LANGS} for key in seen}
                        if any(len(forms[key]) < 2 or forms[key] & seen[key] for key in seen):
                            continue
                        for key in forms:
                            seen[key].update(forms[key])
                        used.add(k)
                        number += 1
                        r["group_id"] = f"LP2X-{code}-{number:05}"
                        out.append(r)
                        got += 1
                        if got >= want:
                            break
                    if got >= want:
                        break
                print(code, band, action, count, got, flush=True)
    return out


if __name__ == "__main__":
    old, partner = verify_delivery()
    RUN.mkdir(parents=True, exist_ok=True)
    new = build(old, partner)
    save(RUN / "supplement.jsonl", new)
