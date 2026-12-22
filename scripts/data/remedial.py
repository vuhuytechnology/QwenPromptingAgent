"""Deterministic E02-v2 internal train overlay. Never touch base data, test or raw."""

import hashlib
import json
import random
import re
from collections import Counter, defaultdict
from pathlib import Path

from domainprompt.data.e5_review import encode, grams, jaccard
from domainprompt.data.phase2 import normalized
from domainprompt.training.inputs import PIN, ROOT, SPLIT, check, sha, verify_split

OUT = ROOT / "experiments/E02_sft_qlora/E02_v2_20261222T113845+0700"
DATA = ROOT / "data/interim/e02-remedial-v2"
OLD = ROOT / "experiments/E02_sft_qlora/DP018_pilot_v1"
PILOT = ROOT / "experiments/E01_prompt_engineering/pilot_validation.json"
ANCHOR = re.compile(
    r" \((?:mã đầu|bảng bắt đầu bằng|first ID|first code|first row) ([A-Z]\d{2})\)(?=,)"
)
DOMAIN = dict(G="general", C="cybersecurity", S="software_engineering", M="machine_learning")


def read(path: Path) -> dict:
    return json.loads(path.read_bytes())


def digest(s: str) -> str:
    return hashlib.sha256(s.encode()).hexdigest()


def correction(row: dict) -> str | None:
    if row["action"] != "clarify":
        return None
    old = row["target"]
    m = ANCHOR.search(old)
    if not m or not re.search(r"\b" + m[1] + r"\b", row["prompt"]):
        return None
    new = old[: m.start()] + old[m.end() :]
    check(new.endswith("?") and new.count("?") == old.count("?"), "Question drift")
    return new


def variants(c: dict) -> list:
    vi = c["lang"] == "vi"
    g = c["group"]
    n = (int(g[1:]) + list(DOMAIN).index(g[0])) % 4
    task, data, rule, fmt, a, b = (
        c[k] for k in ("task", "data", "rule", "format", "need_data", "need_rule")
    )
    lead = (
        [
            "Mình đang gom lại các ý còn rời rạc để bàn giao. Nhờ bạn giúp việc sau.",
            "Mình cần gửi kết quả cho cả nhóm sau cuộc họp. Đây là phần việc mình phụ trách.",
            "Mình ghi lại yêu cầu cuối cùng của nhóm ở đây "
            "để tránh nhầm với nội dung thảo luận trước.",
            "Nhờ bạn xử lý giúp yêu cầu dưới đây. Mình chỉ muốn dùng các thông tin đã chốt.",
        ]
        if vi
        else [
            "I am pulling together some scattered notes before handover. "
            "Please help with this task.",
            "I need to send the result to the team after the meeting. Here is my part of the work.",
            "I am writing down the final request so it is not confused with earlier discussion.",
            "Please help me with the following request. I want to use only the agreed information.",
        ]
    )[n]
    intro = "Thông tin đã có: " if vi else "Available information: "
    req = "Yêu cầu đầu ra: " if vi else "Output requirements: "
    both = a + (" và " if vi else " and ") + b
    missing = [
        f"Tôi chưa gửi {both}. Đừng tự đoán." if vi else f"I have not sent {both}. Do not guess.",
        f"Nhớ dựa vào {both} trong tài liệu đính kèm."
        if vi
        else f"Use {both} from the attachment.",
        f"Phần còn thiếu là {both}." if vi else f"The missing details are {both}.",
        f"Tài liệu về {both} sẽ được gửi sau." if vi else f"I will send {both} separately.",
    ][n]
    ask_both = f"Bạn có thể cung cấp {both} không?" if vi else f"Could you provide {both}?"
    ask_one = f"Bạn vui lòng cho biết {b}?" if vi else f"Could you specify {b}?"
    only = f"Tôi chưa nêu {b}." if vi else f"I have not specified {b}."
    alt = (
        "Viết ngắn gọn bằng văn bản thuần, không dùng bảng hoặc lời mở đầu."
        if vi
        else "Use concise plain text without a table or introductory remarks."
    )
    # Two fully specified requests, a two-gap case, then its single-gap counterpart.
    rows = [
        (
            "full",
            "rewrite",
            " ".join([lead, task, fmt, data, rule] if n % 2 else [lead, data, rule, task, fmt]),
            "\n".join([task, intro + data, rule, req + fmt]),
        ),
        (
            "plain",
            "rewrite",
            " ".join([alt, data, task, rule] if n < 2 else [task, rule, alt, data]),
            " ".join([task, data, rule, alt]),
        ),
        (
            "both",
            "clarify",
            " ".join([lead, task, fmt, missing] if n % 2 else [task, missing, fmt]),
            ask_both,
        ),
        (
            "one",
            "clarify",
            " ".join([data, task, fmt, only] if n % 2 else [lead, task, data, only, fmt]),
            ask_one,
        ),
    ]
    result = []
    for variant, action, prompt, target in rows:
        if action == "rewrite":
            check(
                all(
                    x in target and x in prompt
                    for x in (task, data, rule, fmt if variant == "full" else alt)
                ),
                "Dropped clause",
            )
            check(
                Counter(re.findall(r"\d+", prompt)) == Counter(re.findall(r"\d+", target)),
                "Number drift",
            )
        else:
            check(
                target.endswith("?")
                and b in target
                and (a in target) == (variant == "both")
                and not re.search(r"\d", target),
                "Clarification drift",
            )
        result.append(
            dict(
                group_id="R2-" + g + "-" + variant,
                lang=c["lang"],
                domain=DOMAIN[g[0]],
                family=g,
                action=action,
                prompt=prompt,
                target=target,
                origin="Codex 2026-12-22",
                split="validation" if g.endswith("08") else "train",
            )
        )
    return result


def build() -> tuple:
    verify_split()
    source = [json.loads(line) for line in (SPLIT / "train.jsonl").read_bytes().splitlines()]
    original = Counter()
    patches = []
    candidates = defaultdict(list)
    for r in source:
        if r["action"] == "clarify" and r["band"] in ("long", "extended"):
            original["long_clarify"] += 1
            original["with_code"] += int(bool(re.search(r"\b[A-Z]\d{2}\b", r["target"])))
        target = correction(r)
        if target:
            update = dict(
                group_id=r["group_id"],
                lang=r["lang"],
                old_sha=digest(r["target"]),
                new_sha=digest(target),
                new_target=target,
            )
            patches.append(update)
            if r["band"] in ("long", "extended"):
                candidates[r["group_id"]].append(
                    dict(r, target=target, family=r["family_id"], origin="e02-long-v1/train")
                )
    check(len(patches) == 1242, "Unexpected correction count")
    pairs = Counter(r["group_id"] for r in patches)
    check(all(v == 2 for v in pairs.values()), "Incomplete patch pair")
    fields = read(OUT / "scenarios.json")
    samples = [row for c in fields for row in variants(c)]
    randomizer = random.Random(42)
    keys = sorted(candidates)
    randomizer.shuffle(keys)
    retained = set()
    for k in keys:
        group = candidates[k]
        if len(group) == 2 and group[0]["family"] not in retained:
            retained.add(group[0]["family"])
            samples += group
            if len(retained) == 32:
                break
    check(len(samples) == 320, "Unexpected sample count")
    check(len({normalized(r["prompt"]) for r in samples}) == len(samples), "Duplicate prompt")
    for part in ("train", "validation"):
        groups = defaultdict(set)
        for r in samples:
            if r["split"] == part:
                groups[r["group_id"]].add(r["lang"])
        check(all(v == {"en", "vi"} for v in groups.values()), "Unpaired")
    return source, samples, patches, dict(original)


def main() -> None:
    source, rows, patches, audit = build()
    old = read(OLD / "development.json")
    pilots = read(PILOT)["cases"] + old["long"] + old["controls"] + read(OUT / "fresh.json")
    train = [r for r in rows if r["split"] == "train"]
    val = [r for r in rows if r["split"] == "validation"]
    check(not {r["family"] for r in train} & {r["family"] for r in val}, "Family leak")
    refs = train + source
    review = val + pilots
    texts = [r["prompt"] for r in review + refs]
    check(
        len(
            {normalized(t) for t in texts[: len(review)]}
            & {normalized(t) for t in texts[len(review) :]}
        )
        == 0,
        "Pilot or validation repeated",
    )
    print("E5", len(texts), flush=True)
    vectors, encoder = encode(texts, batch_size=24)
    n = len(review)
    sims = vectors[:n] @ vectors[n:].T
    audit_rows = {}
    for name, start, end in (("corrective", 0, len(train)), ("parent", len(train), len(refs))):
        scores, idx = sims[:, start:end].max(1)
        matches = []
        for i, score in enumerate(scores.tolist()):
            r = refs[idx[i].item() + start]
            matches.append(
                dict(
                    query=review[i].get("id") or review[i]["group_id"] + "-" + review[i]["lang"],
                    ref=r["group_id"] + "-" + r["lang"],
                    score=score,
                    trigram=jaccard(grams(texts[i]), grams(r["prompt"])),
                )
            )
        audit_rows[name] = matches
        print(name, max(scores.tolist()), flush=True)
    DATA.mkdir(exist_ok=False)
    for key, group in [("patch", patches), ("train", train), ("validation", val)]:
        (DATA / (key + ".jsonl")).write_text(
            "".join(json.dumps(r, ensure_ascii=False) + "\n" for r in group), encoding="utf8"
        )
    manifest = dict(
        revision="e02-remedial-v2",
        seed=42,
        source_sha=PIN,
        scope="internal_sft_only",
        human_verified=False,
        official_evaluation=False,
        patches=len(patches),
        train=len(train),
        validation=len(val),
        audit=audit,
        files={p.name: sha(p) for p in DATA.glob("*.jsonl")},
        code=sha(Path(__file__)),
        scenarios=sha(OUT / "scenarios.json"),
        encoder=encoder,
        actions={
            k: dict(Counter(r["action"] for r in v))
            for k, v in [("train", train), ("validation", val)]
        },
    )
    for name, item in [("data.json", manifest), ("e5.json", audit_rows)]:
        (OUT / name).write_text(json.dumps(item, indent=2) + "\n", encoding="utf8")


if __name__ == "__main__":
    main()
