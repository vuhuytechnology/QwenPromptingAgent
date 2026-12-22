"""Bilingual decision problems, one retained case per setting and decision."""

import random
from collections import Counter
from pathlib import Path

from scripts.data.make_long import eligible
from scripts.data.reconcile_long import A, digits
from scripts.data.select_long import lines, save, texts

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
from domainprompt.data.phase2 import digest, normalized, require

UNITS = {
    "flow": (("phút", "minutes"), ("giây", "seconds")),
    "pack": (("g", "g"), ("MiB", "MiB")),
    "choice": (("phút", "minutes"), ("ms", "ms")),
}
GROUP = (("thùng", "box"), ("ổ", "drive"))


def sections(path: Path) -> dict:
    out = {}
    for line in path.read_text(encoding="utf8").splitlines():
        if line.startswith("["):
            key = tuple(line[1:-1].split("|"))
            out[key] = []
        elif line:
            out[key].append(line.split("|"))
    return out


def bank() -> dict:
    settings = sections(CONFIG / "long_v2_contexts.txt")
    decisions = sections(CONFIG / "long_v2_decisions.txt")
    deck = {}
    for (key, code, vi, en), subjects in settings.items():
        require(len(subjects) == len(set(map(tuple, subjects))) == 20, key)
        for ix, subject in enumerate(subjects, 1):
            for j, (kind, raw, source, goal, answer) in enumerate(decisions[key,], 1):
                deck[code, key, ix, j] = ((vi, en), subject, kind, (raw, source), (goal, answer))
    require(len(deck) == 2200, "setting and decision count")
    return deck


def records(key: str, size: int, rng: random.Random) -> list:
    ri = rng.randint
    ids = [rng.choice("AKTRWFPHUV") + str(v) for v in rng.sample(range(11, 96), size)]
    groups = rng.sample(list("ABCDEFJKLMNP"), 2 if size < 6 else 3)
    labels = (groups * size)[:size]
    rng.shuffle(labels)
    result = []
    for i, uid in enumerate(ids):
        if key == "flow":
            parent = rng.choice(ids[:i]) if i and (i == 1 or rng.random() > 0.22) else "-"
            row = [ri(3, 55), parent, labels[i]]
        if key == "choice":
            row = [ri(41, 95), ri(6, 65), labels[i]]
        if key == "pack":
            row = [ri(1, 9), ri(3, 75), labels[i]]
        if key == "balance":
            start, added = ri(20, 80), ri(6, 35)
            row = [start, added, ri(4, start + added)]
        if key == "series":
            row = [ri(6, 102) for _ in range(3)]
        result.append([uid, *map(str, row)])
    return result


def correction(data: list, key: str, header: tuple, rng: random.Random) -> list:
    pos = rng.randrange(len(data))
    col = 2 if key in {"pack", "choice", "series"} and rng.random() < 0.6 else 1
    old = int(data[pos][col])
    new = old + rng.randint(1, 9)
    other = (pos + 1) % len(data)
    a, b = data[pos][0], data[other][0]
    mode = rng.choice(
        ["patch", "exchange", "increment", "both"] if key != "balance" else ["patch", "increment"]
    )
    delta = new - old
    out = []
    for idx in (0, 1):
        label = header[idx].split(",")[col]
        if mode == "exchange":
            source = (
                f"Người chép vừa báo một lỗi. Ở cột «{label}», hai ô của {a} và {b} đã bị ghi "
                "chéo. "
                "Đổi lại giá trị đúng cho hai dòng trước khi xử lý. Không đổi mã, thứ tự hay "
                "bất cứ ô nào khác.",
                f"The recorder just spotted a transcription error in the entries for {a} and {b}. "
                f"Only their values for «{label}» are reversed. Exchange those two cells before "
                "doing the work. "
                "Don't move either row or change its ID or any other field.",
            )
            target = (
                f"Trước hết chỉ hoán đổi «{label}» giữa {a} và {b}.",
                f"First swap only «{label}» between {a} and {b}.",
            )
        elif mode == "patch":
            source = (
                f"Đính chính của người ký duyệt sau khi xuất danh sách. Dòng {a} có «{label}» "
                f"bằng {old} do lấy số tạm tính. "
                f"Số đã chốt là {new}. Chỉ thay ô này trước khi tính. Đừng coi dòng sửa là một "
                "bản ghi bổ sung.",
                f"A correction from the person who signed off after the export. Row {a} still "
                "shows the provisional "
                f"«{label}» value of {old}. The confirmed value is {new}. Only replace this "
                "cell before processing. "
                "This correction is not another record.",
            )
            target = (
                f"Trước hết chỉ sửa «{label}» của {a} từ {old} thành {new}.",
                f"First change only «{label}» for {a} from {old} to {new}.",
            )
        elif mode == "increment":
            source = (
                f"Tin nhắn sau khi đối soát. Số ở cột «{label}» cho {a} bị ghi thiếu {delta}. "
                "Cộng bù đúng phần thiếu trước khi xử lý. Đây là phần chênh lệch, đừng dùng nó "
                "thay cho cả số cũ.",
                f"Message after reconciliation. In row {a} the value recorded for «{label}» is "
                f"short by {delta}. "
                "Add the missing amount before you proceed and leave the other entries alone. "
                "This is a difference, not the replacement value for the whole field.",
            )
            target = (
                f"Trước hết chỉ cộng {delta} vào «{label}» của {a}.",
                f"First add {delta} only to «{label}» of {a}.",
            )
        else:
            source = (
                f"Lưu ý riêng cho {a} và {b}. Người tổng hợp quên cập nhật cột «{label}» khi "
                "nhận bản đính chính. "
                f"Hãy cộng thêm {delta} vào mỗi ô tương ứng trước khi xử lý. Các dòng khác đã "
                "là bản cuối, không điều chỉnh thêm.",
                f"One detail about records {a} and {b}. The coordinator forgot to update "
                f"«{label}» when merging "
                f"the correction sheet. Add {delta} to each of those two values before applying "
                "the instructions. "
                "All other rows are already final and should be left alone.",
            )
            target = (
                f"Trước hết chỉ tăng «{label}» của {a} và {b} thêm {delta} mỗi dòng.",
                f"First add {delta} to «{label}» for each of {a} and {b} only.",
            )
        out.append((source[idx], target[idx]))
    return out


def make(card: tuple, details: tuple, band: str, rng: random.Random) -> dict:
    code, key, topic, j = card
    header, subject, kind, raw, goal = details
    ask = kind == "C"
    soft = int(code == "S")
    size = rng.choice(
        {"short": [2], "medium": [2, 3, 4], "long": [4, 5, 6, 7], "extended": [6, 7, 8, 9, 10]}[
            band
        ]
    )
    data = records(key, size, rng)
    fmt = rng.choice(OUTPUT)
    rule = rng.choice(RULES)
    layout = rng.choice(
        {
            "short": ["csv"],
            "medium": ["csv", "inline", "tabs", "list"],
            "long": ["notes", "log", "table", "json"],
            "extended": ["json", "notes", "log"],
        }[band]
    )
    change = correction(data, key, header, rng) if band == "extended" else None
    start = rng.randrange(size - 1)
    first = data[start][0]
    second = next(r[-1] for r in data if r[-1] != data[start][-1]) if key == "pack" else data[-1][0]
    limit = rng.randint(180, 740) if key == "pack" else rng.randint(12, 80)
    style = rng.randrange(4)
    parts = {}
    for i, lang in enumerate(LANGS):
        params = dict(
            i=first,
            j=second,
            n=limit,
            b=GROUP[soft][i],
            u=UNITS.get(key, (("", ""), ("", "")))[soft][i],
        )
        request = upper(raw[i].format(**params)) + "."
        intent = goal[i].format(**params)
        rows = render_rows(header[i], data, layout, i)
        compact = render_rows(header[i], data, "csv", i)
        tag = subject[i]
        if band == "short":
            prompt = request + "\n" + rows
            target = intent + "\n" + compact
        else:
            lead = [
                (f"Mình đang lo phần {tag}.", f"I'm working on {tag}."),
                (f"Đây là ghi chú về {tag}.", f"Here are my working notes on {tag}."),
                (f"Nhờ xem giúp phần {tag}.", f"Can you look at the figures for {tag}?"),
                (f"Tin từ nhóm phụ trách {tag}.", f"Message from the team handling {tag}."),
            ][style][i]
            end = upper(fmt[2 * i]) + "." if band != "medium" or style == 1 else ""
            final = fmt[2 * i + 1] if end else ""
            if band == "extended" or (band == "long" and style in (0, 2)):
                end += " " + upper(rule[2 * i]) + "."
                final += " " + rule[2 * i + 1]
            note, patch = change[i] if change else ("", "")
            source = [
                [lead, request, rows, end, note],
                [lead, rows, request, note, end],
                [lead, end, rows, note, request],
                [lead, request, end, rows, note],
            ][style]
            prompt = "\n".join(t for t in source if t)
            if ask:
                prefix = (
                    f"Về {tag} (bảng bắt đầu bằng {data[0][0]}), ",
                    f"For {tag} (first row {data[0][0]}), ",
                )[i]
                target = prefix + intent + "?"
            else:
                order = (
                    [upper(tag), intent, patch, compact, final]
                    if style % 2
                    else [upper(tag), compact, patch, intent, final]
                )
                target = "\n".join(v for v in order if v)
        parts[lang] = dict(prompt=prompt, target=target)
    return dict(
        family_id=f"{code}2-{key}-{topic:02}",
        pattern_id=f"{code}2-{key}-{j:02}",
        domain=DOMAINS[code],
        subdomain=key,
        action="clarify" if ask else "rewrite",
        band=band,
        difficulty="hard"
        if change or (key == "flow" and not ask)
        else "medium"
        if not ask
        else "easy",
        intent=upper(
            raw[0].format(
                **{
                    **params,
                    "u": UNITS.get(key, (("", ""), ("", "")))[soft][0],
                    "b": GROUP[soft][0],
                }
            )
        ),
        rule="Giữ số liệu, phụ thuộc và đính chính. Không giải hộ.",
        missing=parts["vi"]["target"] if ask else None,
        source="original_synthetic",
        author="OpenAI Codex",
        human_verified=False,
        approved_for_training=False,
        approved_for_evaluation=False,
        state="pending_review",
        **parts,
    )


def need(old: list) -> Counter:
    total = Counter()
    config = spec()
    for d in config["owners"]["codex"]:
        for band in config["bands"]:
            n = config["quotas"][d][band]
            if band == "short":
                n += config["quotas"][d]["reuse"]
            rw = round(n * 0.70)
            if band == "short" and d == "software_engineering":
                rw = 778
            total[d, band, "rewrite"] = rw
            total[d, band, "clarify"] = n - rw
    total.subtract(
        Counter(
            (r["domain"], r["band"], r["action"])
            for r in old
            if r["domain"] in config["owners"]["codex"]
        )
    )
    require(min(total.values()) >= 0, "negative deficit")
    return +total


def fit(batch: list, band: str, tok: object, e5: object) -> list:
    lo, hi = spec()["bands"][band]
    keep = [
        r
        for r in batch
        if eligible(r)
        and all(digits(r["vi"][k]) == digits(r["en"][k]) for k in ("prompt", "target"))
    ]
    if not keep:
        return []
    items = [r[lang][k] for r in keep for lang in LANGS for k in ("prompt", "target")]
    sizes = list(
        map(len, tok(items, truncation=False, add_special_tokens=False, verbose=False)["input_ids"])
    )
    result = []
    for j, r in enumerate(keep):
        x, y, u, v = sizes[4 * j : 4 * j + 4]
        if lo <= min(x, u) and max(x, u) <= hi and max(y, v) <= 253:
            result.append(r)
    if not result or band != "extended":
        return result
    e5len = list(
        map(
            len,
            e5(["query: " + x for x in texts(result)], truncation=False, verbose=False)[
                "input_ids"
            ],
        )
    )
    return [r for i, r in enumerate(result) if max(e5len[2 * i : 2 * i + 2]) <= 512]


def main() -> None:
    from transformers import AutoTokenizer

    deck = bank()
    rng = random.Random(42)
    require(digest(BASE / "tokenizer.json") == spec()["tokenizer_sha256"], "tokenizer")
    tok = AutoTokenizer.from_pretrained(BASE, local_files_only=True, trust_remote_code=False)
    e5 = AutoTokenizer.from_pretrained(E5, local_files_only=True, trust_remote_code=False)
    current = list(lines(A / "baseline.jsonl"))
    required = need(current)
    prompts = {normalized(s) for s in texts(current)}
    labels = {normalized(r[lang]["target"]) for r in current for lang in LANGS}
    out = []
    taken = set()
    for code in "GS":
        d = DOMAINS[code]
        seq = 0
        for band in ("short", "extended", "medium", "long"):
            for action in ("rewrite", "clarify"):
                n = required[d, band, action]
                if n == 0:
                    continue
                want = round(n * 1.55)
                count = 0
                for _ in range(15):
                    cards = [
                        k
                        for k in deck
                        if k[0] == code and k not in taken and deck[k][2] == action[0].upper()
                    ]
                    rng.shuffle(cards)
                    cards = cards[: max(50, (want - count) * 2)]
                    drafts = [make(k, deck[k], band, rng) for k in cards]
                    winners = {id(r) for r in fit(drafts, band, tok, e5)}
                    for card, r in zip(cards, drafts, strict=True):
                        if id(r) not in winners:
                            continue
                        p = {normalized(r[lang]["prompt"]) for lang in LANGS}
                        t = {normalized(r[lang]["target"]) for lang in LANGS}
                        if len(p) != 2 or len(t) != 2 or p & prompts or t & labels:
                            continue
                        prompts.update(p)
                        labels.update(t)
                        taken.add(card)
                        seq += 1
                        r["group_id"] = f"LP2-{code}-{seq:05}"
                        out.append(r)
                        count += 1
                        if count == want:
                            break
                    if count == want:
                        break
                print(code, band, action, n, count, flush=True)
    save(A / "additions.jsonl", out)


if __name__ == "__main__":
    main()
