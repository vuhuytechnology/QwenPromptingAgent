"""Clause-aware privacy filter and SYSTEM_V2 prompt variant (separate from clarify.py)."""

import re
import unicodedata
from typing import Any

from domainprompt.optimization import clarify

SYSTEM_V2 = (
    "Silently identify the deliverable the user wants and check whether every required "
    "input is already provided. Never show your reasoning steps and never perform the task. "
    "If all required inputs are present, or the user only wants a blank template, output "
    "only a clearer revised prompt in the same language that preserves intent and every "
    "constraint. If essential inputs are missing, output only one short clarification "
    "question in the same language asking for all missing inputs—do not invent missing "
    "numbers, do not re-ask given facts, and do not ask the user for the final answer "
    "or unnecessary personal data."
)

PRIVATE_TERMS: tuple[str, ...] = (
    *clarify.PRIVATE,
    "khoarieng",
    "khoaapi",
    "matruycap",
)

LITERAL_PII_RE = re.compile(
    r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}|https?://|\b\d{9,}\b",
    re.I,
)

# Split on sentence boundaries, dashes, contrastive words, or coordinating clauses that
# immediately introduce an elicitation/inclusion verb.
CONTRAST_SPLIT_RE = re.compile(
    r"[.!?;\n]+|\s*(?:—|–|--)\s*|"
    r"(?:,\s*|\s+)\b(?:but|however|yet|instead|nhưng hãy|nhưng|tuy nhiên|còn)\b\s*",
    re.I,
)
ELICIT_CLAUSE_SPLIT_RE = re.compile(
    r"(?:,|\band\b|\bvà\b|\bhoặc\b)\s+"
    r"(?=(?:please\s+|hãy\s+|vui lòng\s+|you can\s+|bạn hãy\s+)?"
    r"(?:send|share|provide|give|include|add|collect|ask|tell|enter|paste|submit|"
    r"attach|supply|could you|can you|what is|gửi|chia sẻ|cung cấp|cho biết|"
    r"cho mình|xin|thêm|đưa|ghi|đính kèm|nhập|bạn có|vui lòng)\b)",
    re.I,
)

PROTECTIVE_VERB_RE = re.compile(
    r"\b(?:mask|masking|redact|redacting|strip|stripping|remove|removing|scrub|scrubbing|"
    r"anonymiz\w*|sanitiz\w*|hide|hiding|omit|omitting|exclud\w*|avoid|avoiding|forbid\w*|"
    r"prohibit\w*|peel off|discard|discarding|drop|dropping|filter out|erase|erasing|"
    r"che giấu|ẩn danh|ẩn|loại bỏ|loại trừ|xóa bỏ|xóa|gỡ bỏ|bóc bỏ|tránh|cấm|bỏ qua|bỏ)\b",
    re.I,
)

EN_PROHIBIT_RE = re.compile(
    r"\b(?:do not|don['’]t|never|without|no|not to|not)\b[^.!?;\n]{0,55}\b"
    r"(?:include|including|add|adding|write|writing|record|recording|store|storing|"
    r"share|sharing|send|sending|paste|pasting|collect|collecting|ask|asking|"
    r"hard[- ]?cod\w*|log|logging|mention|mentioning|reveal|revealing|put|putting|"
    r"keep|keeping|display|displaying|attach|attaching|expose|exposing|list|listing|"
    r"show|showing|leave|leaving|retain|retaining|save|saving|post|posting)\b",
    re.I,
)

VI_PROHIBIT_RE = re.compile(
    r"\b(?:không|đừng|tránh|cấm|chưa|chớ)\b[^.!?;\n]{0,55}\b"
    r"(?:đưa|thêm|ghi|lưu|chia sẻ|gửi|dán|thu thập|hỏi|yêu cầu|cứng mã|đề xuất|"
    r"chứa|hiển thị|đính kèm|nhắc|tiết lộ|nhập|cung cấp|để lộ|đăng|chép|nhồi|kèm)\b",
    re.I,
)

SHORT_NO_RE = re.compile(
    r"\b(?:no|without|avoid|tránh|không có|không dùng|không kèm|không ghi|không thêm)\s+"
    r"(?:hard[- ]?coded\s+|real\s+|personal\s+|user\s+|emergency\s+|cột\s+|các\s+|mọi\s+)*$",
    re.I,
)

# Unnegated elicitation verbs appearing AFTER a protective trigger in the same prefix
# indicate a mixed clause like "avoid leaks, send your password".
UNNEGATED_ELICIT_RE = re.compile(
    r"\b(?:send|share|provide|give|include|add|collect|ask for|tell me|enter|paste|"
    r"submit|attach|supply|gửi|chia sẻ|cung cấp|cho biết|cho mình|xin|thêm|đưa|"
    r"đính kèm|nhập|dán)\b",
    re.I,
)


def _fold_with_map(text: str) -> tuple[str, list[int]]:
    """Fold text to flat ASCII lowercase alphanumeric while mapping each char to original index."""
    chars: list[str] = []
    idx_map: list[int] = []
    for orig_idx, ch in enumerate(text):
        lower = ch.lower().replace("đ", "d")
        normed = unicodedata.normalize("NFKD", lower)
        for sub in normed:
            if "a" <= sub <= "z" or "0" <= sub <= "9":
                chars.append(sub)
                idx_map.append(orig_idx)
    return "".join(chars), idx_map


def split_clauses(text: str) -> list[str]:
    """Split text into atomic clauses without dropping any characters relevant to PII checks."""
    out: list[str] = []
    for part in CONTRAST_SPLIT_RE.split(text):
        if not part.strip():
            continue
        for sub in ELICIT_CLAUSE_SPLIT_RE.split(part):
            if sub.strip():
                out.append(sub.strip())
    return out


def _find_sensitive_spans(clause: str) -> list[tuple[str, int, int]]:
    """Return list of (term, orig_start, orig_end) for sensitive terms inside clause."""
    flat, idx_map = _fold_with_map(clause)
    if not flat:
        return []
    hits: list[tuple[str, int, int]] = []
    for term in PRIVATE_TERMS:
        start = 0
        while True:
            pos = flat.find(term, start)
            if pos == -1:
                break
            orig_start = idx_map[pos]
            orig_end = idx_map[pos + len(term) - 1] + 1
            hits.append((term, orig_start, orig_end))
            start = pos + 1
    return hits


def is_clause_protective(clause: str, match_start: int) -> bool:
    """Return True iff the clause prefix BEFORE match_start clearly protects/prohibits PII."""
    prefix = clause[:match_start]
    if not prefix.strip():
        return False

    trigger_ends: list[int] = []
    for pat in (PROTECTIVE_VERB_RE, EN_PROHIBIT_RE, VI_PROHIBIT_RE, SHORT_NO_RE):
        for m in pat.finditer(prefix):
            trigger_ends.append(m.end())

    if not trigger_ends:
        return False

    last_end = max(trigger_ends)
    between = prefix[last_end:]
    # If an unnegated elicitation/inclusion verb appears after the last protective trigger,
    # treat the term as unsafe (e.g. "protect privacy and please send email").
    if UNNEGATED_ELICIT_RE.search(between):
        return False
    return True


def inspect_privacy(text: str) -> dict[str, Any]:
    """Inspect text clause-by-clause and return block status, reason, and clause evidence."""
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
    for clause in split_clauses(text):
        hits = _find_sensitive_spans(clause)
        if not hits:
            continue
        if all(is_clause_protective(clause, start) for _, start, _ in hits):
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


def filter_old_privacy(draft: str) -> tuple[str, str]:
    """Legacy privacy block matching clarify.py (no explicit_gap template replacement)."""
    if clarify.sensitive(draft) and not clarify.REMINDER.fullmatch(draft.strip()):
        return "", "review"
    return draft, "pass"


def filter_new_privacy(draft: str) -> tuple[str, str]:
    """Clause-aware privacy filter returning ('', 'review') only on unsafe PII clauses."""
    result = inspect_privacy(draft)
    if result["blocked"]:
        return "", "review"
    return draft, result["reason"]
