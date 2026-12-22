"""Optional conservative post-edit for single-turn VI/EN requests. No reference labels."""

import re
from collections import Counter
from typing import Any

GAP = re.compile(
    r"\b(?:chưa (?:gửi|đính kèm|cung cấp|cho biết|chia sẻ|nêu|có)|"
    r"(?:have not|haven't|has not|hasn't|not yet|not) "
    r"(?:sent|attached|provided|shared|given|specified|included)|"
    r"(?:is|are) missing)\b",
    re.I,
)
NEG = re.compile(
    r"\b(?:không|đừng|tránh|cấm|no|never|without|avoid|not|don't|exclude|omit)\b", re.I
)
LITERAL = re.compile(r"\d+(?:[.,:/-]\d+)*|[A-Za-z]+[A-Z_][A-Za-z_]+|\x60[^\x60\n]+\x60")
WORD = re.compile(r"[^\W_]+", re.U)
LEAD = re.compile(
    r"^(?:(?:nhờ bạn|giúp mình|làm ơn|bạn hãy|hãy giúp tôi|mình cần bạn|"
    r"could you please|can you please|please|i need you to)\s+)",
    re.I,
)


def losses(prompt: str, text: str) -> list[str]:
    reasons = []
    if Counter(LITERAL.findall(prompt)) - Counter(LITERAL.findall(text)):
        reasons.append("literal")
    if len(NEG.findall(text)) < len(NEG.findall(prompt)):
        reasons.append("negation")
    words = {w for w in WORD.findall(prompt.casefold()) if len(w) > 2}
    if len(words) >= 8 and len(words.intersection(WORD.findall(text.casefold()))) < 0.65 * len(
        words
    ):
        reasons.append("coverage")
    return reasons


def protect(prompt: str, draft: str, tok: Any, stopped: bool) -> tuple[str, str]:
    """Preserve ordered clauses when a rewrite loses anchors. Never cut to fit."""
    if not stopped or not draft.strip():
        return draft, "invalid"
    if GAP.search(prompt) or draft.rstrip().endswith("?") or "?" in prompt:
        return draft, "question"
    reasons = losses(prompt, draft)
    if not reasons:
        return draft, "unchanged"
    if any(x in prompt for x in ("\n", "\x60\x60\x60", "<|", "|>")):
        return draft, "layout"
    parts = re.split(r"(?<=[.!])\s+(?=[A-ZÀ-ÝĐẠ-Ỹ])", prompt.strip())
    if len(parts) < 2 or not all(
        p.count('"') % 2 == 0 and p.count("“") == p.count("”") and p.count("\x60") % 2 == 0
        for p in parts
    ):
        return draft, "layout"
    first = LEAD.sub("", parts[0])
    if not first or not first[0].isalpha():
        return draft, "layout"
    if first != parts[0]:
        first = first[0].upper() + first[1:]
    # Keep quoted content, numbers, and condition order verbatim.
    edited = first + "\n" + "\n".join("- " + s for s in parts[1:])
    if len(tok.encode(edited, add_special_tokens=False)) + 1 > 256:
        return draft, "budget"
    return edited, "+".join(reasons)
