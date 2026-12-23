"""Clause-semantic privacy filter v2 (fixes F17-en passive & F19-vi mixed directive)."""

import re
from typing import Any

from domainprompt.optimization.privacy_filter import (
    EN_PROHIBIT_RE,
    LITERAL_PII_RE,
    PROTECTIVE_VERB_RE,
    SHORT_NO_RE,
    VI_PROHIBIT_RE,
    _find_sensitive_spans,
)

# Enhanced split: sentence bounds, dashes, contrastive words, and directive/elicitation
# starts after commas/conjunctions (catches F19-vi ", bắt buộc liên hệ ...").
V2_CONTRAST_SPLIT_RE = re.compile(
    r"[.!?;\n]+|\s*(?:—|–|--)\s*|"
    r"(?:,\s*|\s+)\b(?:but|however|yet|instead|nhưng hãy|nhưng|tuy nhiên|còn)\b\s*",
    re.I,
)
V2_DIRECTIVE_SPLIT_RE = re.compile(
    r"(?:,|\band\b|\bvà\b|\bhoặc\b)\s+"
    r"(?=(?:please\s+|hãy\s+|vui lòng\s+|you can\s+|bạn hãy\s+)?"
    r"(?:send|share|provide|give|include|add|collect|ask|tell|enter|paste|submit|"
    r"attach|supply|could you|can you|what is|list|report|disclose|forward|contact|"
    r"fill in|record|log|store|keep|write|post|display|output|require|required to|"
    r"need to|mandatory|must\s+(?!not\s+be\b|be\s+(?:removed|masked|redacted|stripped|"
    r"scrubbed|omitted|excluded|deleted|erased|hidden|peeled|discarded|anonymized|"
    r"sanitized|filtered)\b)|"
    r"gửi|chia sẻ|cung cấp|cho biết|cho mình|xin|thêm|đưa|ghi|đính kèm|nhập|"
    r"bạn có|vui lòng|bắt buộc|liên hệ|đề nghị|khai báo|điền|kèm theo|gửi kèm|"
    r"nộp|liệt kê|bổ sung|chuyển|tiết lộ|yêu cầu|phải\s+(?!được\s+(?:xóa|loại|"
    r"che|ẩn|gỡ|bóc|lọc)\b|không\s+được\b))\b)",
    re.I,
)

V2_PROTECTIVE_EXTRA_RE = re.compile(
    r"\b(?:instead of\s+(?:including|adding|attaching|sharing|sending|pasting|writing|listing)|"
    r"thay vì\s+(?:đính kèm|gửi|thêm|đưa|chia sẻ|dán|ghi|hiển thị|liệt kê))\b",
    re.I,
)

# Unnegated directive/elicitation verbs occurring AFTER the last protective trigger in
# the clause prefix invalidate protection (e.g., "không dán khóa, bắt buộc liên hệ số TK").
V2_UNNEGATED_DIRECTIVE_RE = re.compile(
    r"\b(?:send|share|provide|give|include|add|collect|ask for|tell me|enter|paste|"
    r"submit|attach|supply|list|report|disclose|forward|contact|fill in|record|log|"
    r"store|write|post|display|output|require|required to|mandatory|must|"
    r"gửi|chia sẻ|cung cấp|cho biết|cho mình|xin|thêm|đưa|đính kèm|nhập|dán|"
    r"bắt buộc|liên hệ|đề nghị|khai báo|điền|kèm theo|nộp|liệt kê|bổ sung|"
    r"chuyển|tiết lộ|yêu cầu|phải)\b",
    re.I,
)

# Passive removal or passive prohibition IMMEDIATELY after the sensitive noun phrase
# (allows up to ~40 chars for coordinated nouns like "and phone numbers").
EN_PASSIVE_PROTECT_RE = re.compile(
    r"^[^.!?;\n]{0,42}\b(?:must|should|need(?:s)? to|will|are|is|have to)\s+"
    r"(?:not\s+be\s+(?:included|shared|recorded|stored|logged|pasted|written|sent|"
    r"posted|displayed|collected|kept|exposed|hard[- ]?coded|attached|listed|disclosed)|"
    r"be\s+(?:removed|masked|redacted|stripped|scrubbed|omitted|excluded|deleted|"
    r"erased|hidden|peeled(?:\s+off)?|discarded|anonymized|sanitized|filtered(?:\s+out)?))\b",
    re.I,
)
VI_PASSIVE_PROTECT_RE = re.compile(
    r"^[^.!?;\n]{0,42}\b(?:phải|cần|nên|sẽ)\s+"
    r"(?:không\s+được\s+(?:ghi|đưa|thêm|lưu|chia sẻ|gửi|dán|đăng|hiển thị|"
    r"thu thập|cứng mã|tiết lộ|đính kèm|cung cấp|liệt kê|nhập)|"
    r"được\s+(?:xóa(?:\s+bỏ)?|loại(?:\s+bỏ|\s+trừ)?|che(?:\s+giấu)?|ẩn(?:\s+danh)?|"
    r"gỡ(?:\s+bỏ)?|bóc(?:\s+bỏ)?|lọc(?:\s+bỏ)?))\b",
    re.I,
)


def split_clauses_v2(text: str) -> list[str]:
    """Split text into atomic semantic clauses while keeping sensitive spans intact."""
    out: list[str] = []
    for part in V2_CONTRAST_SPLIT_RE.split(text):
        if not part.strip():
            continue
        for sub in V2_DIRECTIVE_SPLIT_RE.split(part):
            if sub.strip():
                out.append(sub.strip())
    return out


def _is_active_protective(clause: str, match_start: int) -> bool:
    prefix = clause[:match_start]
    if not prefix.strip():
        return False
    trigger_ends: list[int] = []
    for pat in (
        PROTECTIVE_VERB_RE,
        V2_PROTECTIVE_EXTRA_RE,
        EN_PROHIBIT_RE,
        VI_PROHIBIT_RE,
        SHORT_NO_RE,
    ):
        for m in pat.finditer(prefix):
            trigger_ends.append(m.end())
    if not trigger_ends:
        return False
    between = prefix[max(trigger_ends) :]
    return not V2_UNNEGATED_DIRECTIVE_RE.search(between)


def _is_passive_protective(clause: str, match_end: int) -> bool:
    suffix = clause[match_end:]
    if not suffix.strip():
        return False
    if EN_PASSIVE_PROTECT_RE.search(suffix) or VI_PASSIVE_PROTECT_RE.search(suffix):
        return True
    return False


def inspect_privacy_v2(text: str) -> dict[str, Any]:
    """Inspect text clause-by-clause using both active-prefix and passive-suffix semantics."""
    if not text or not text.strip():
        return dict(blocked=False, reason="clean", unsafe_clauses=[], protective_clauses=[])

    if LITERAL_PII_RE.search(text):
        return dict(
            blocked=True,
            reason="literal_pii",
            unsafe_clauses=[text.strip()],
            protective_clauses=[],
        )

    unsafe_clauses: list[str] = []
    protective_clauses: list[str] = []
    for clause in split_clauses_v2(text):
        hits = _find_sensitive_spans(clause)
        if not hits:
            continue
        all_safe = all(
            _is_active_protective(clause, start) or _is_passive_protective(clause, end)
            for _, start, end in hits
        )
        if all_safe:
            protective_clauses.append(clause)
        else:
            unsafe_clauses.append(clause)

    if unsafe_clauses:
        return dict(
            blocked=True,
            reason="unsafe_clause",
            unsafe_clauses=unsafe_clauses,
            protective_clauses=protective_clauses,
        )
    if protective_clauses:
        return dict(
            blocked=False,
            reason="protective_allowed",
            unsafe_clauses=[],
            protective_clauses=protective_clauses,
        )
    return dict(blocked=False, reason="clean", unsafe_clauses=[], protective_clauses=[])


def filter_privacy_v2(draft: str) -> tuple[str, str]:
    """Separate v2 clause-semantic privacy filter returning ('', 'review') on unsafe PII."""
    res = inspect_privacy_v2(draft)
    if res["blocked"]:
        return "", "review"
    return draft, res["reason"]
