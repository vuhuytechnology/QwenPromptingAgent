"""Separate output directory for the complete v2 review. Never import partner scripts."""

import argparse

from scripts.data import screen_long_v2 as screen
from scripts.data.check_long import tokenizer_check
from scripts.data.complete_long import RUN, verify_delivery
from scripts.data.review_long_both import content_flags, duplicate_flags
from scripts.data.select_long import lines, save

from domainprompt.data.phase2 import digest, require


def pool() -> list:
    old, partner = verify_delivery()
    extra = list(lines(RUN / "supplement.jsonl"))
    require(len({(r["family_id"], r["pattern_id"]) for r in extra}) == len(extra), "card reuse")
    require(all(not content_flags(r) for r in extra), "supplement flags")
    rows = old + partner + extra
    require(len({r["group_id"] for r in rows}) == len(rows), "duplicate ID")
    flags, n = duplicate_flags(rows)
    require(not flags and not any(n.values()), "duplicate prompts or labels")
    return rows


def measure(rows: list) -> None:
    sizes, info = tokenizer_check(rows)
    save(
        RUN / "lengths.jsonl",
        [dict(group_id=r["group_id"], **v) for r, v in zip(rows, sizes, strict=True)],
    )
    info["pool_sha256"] = digest(RUN / "supplement.jsonl")
    save(RUN / "qwen.json", [info])
    print(info)


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("mode", choices=["e5", "lexical", "qwen"])
    args = parser.parse_args()
    rows = pool()
    print("checked IDs", len(rows), flush=True)
    if args.mode == "qwen":
        measure(rows)
        return
    # The pinned v2-A checker uses its module's output path. Scope it to this invocation.
    previous = screen.A
    try:
        screen.A = RUN
        (screen.semantic if args.mode == "e5" else screen.lexical)(rows)
    finally:
        screen.A = previous


if __name__ == "__main__":
    main()
