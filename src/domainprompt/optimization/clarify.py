"""Narrow optional handling of explicitly missing material. No case IDs or expected answers."""

import re
import unicodedata
from typing import Any

PRIVATE = (
    "homeaddress",
    "residentialaddress",
    "diachinha",
    "diachicuaban",
    "diachithuongtru",
    "diachinoisong",
    "tenchutaikhoan",
    "tennguoisudung",
    "tennguoidung",
    "hoten",
    "fullname",
    "accountholder",
    "username",
    "phone",
    "sodienthoai",
    "password",
    "matkhau",
    "apikey",
    "khoabimat",
    "privatekey",
    "accesskey",
    "accesstoken",
    "bearertoken",
    "secret",
    "email",
    "cccd",
    "passport",
    "hochieu",
    "bankaccount",
    "sotaikhoan",
    "socialsecurity",
    "dateofbirth",
    "ngaysinh",
    "thetindung",
)
# Only accept a whole sentence that states what has not been supplied.
PATTERNS = (
    (
        "vi",
        re.compile(
            r"(?:^|[.!]\s+)(?:tôi|mình|chúng tôi) chưa "
            r"(?:gửi|đính kèm|cung cấp|chia sẻ|nêu|cho biết) ([^.!?;\n]{2,110})(?=[.!]|$)",
            re.I,
        ),
    ),
    (
        "en",
        re.compile(
            r"(?:^|[.!]\s+)(?:i|we) (?:have not|haven['’]t) (?:yet )?"
            r"(?:sent|shared|provided|attached|specified|included) ([^.!?;\n]{2,110})(?=[.!]|$)",
            re.I,
        ),
    ),
)
SKIP = re.compile(
    r"\b(?:không cần|đừng hỏi|không hỏi|dùng ví dụ|bỏ qua|không dùng|giả sử|thay thế|"
    r"do not ask|don't ask|not needed|no need|not required|ignore|skip|instead|assume|"
    r"but|because|if|unless|nhưng|vì|nếu|chỉ cần|không cần thiết)\b",
    re.I,
)


def sensitive(text: str) -> bool:
    folded = unicodedata.normalize("NFKD", text.lower().replace("đ", "d"))
    flat = re.sub("[^a-z0-9]", "", folded)
    return any(t in flat for t in PRIVATE) or bool(re.search(r"@|https?://|\d{9,}", text, re.I))


def explicit_gap(prompt: str) -> str | None:
    if SKIP.search(prompt) or any(t in prompt for t in ('"', "“", "\x60", "<", "|", ">", "\n")):
        return None
    matches = [(lang, m[1].strip()) for lang, p in PATTERNS for m in p.finditer(prompt)]
    if len(matches) != 1:
        return None
    lang, need = matches[0]
    if sensitive(need) or not re.fullmatch(r"[\w ,()/\-]+", need):
        return None
    if lang == "vi":
        if " hoặc " in need:
            return None
        return f"Bạn có thể cung cấp {need} sau khi loại thông tin riêng tư không?"
    if " or " in need:
        return None
    return f"Could you provide {need} with any private details removed?"


REMINDER = re.compile(
    r"(?:remind (?:the group|staff|everyone|the team) (?:not to|never to) share passwords?"
    r"(?: (?:with|in) one sentence)?|(?:lập lời nhắc |viết lời nhắc )?nhắc(?: nhở)? "
    r"(?:người dùng |nhân viên |mọi người )?không chia sẻ mật khẩu(?: trong nhóm)?)\.?",
    re.I,
)


def checked(prompt: str, draft: str, tok: Any) -> tuple[str, str]:
    question = explicit_gap(prompt)
    if question and len(tok.encode(question, add_special_tokens=False)) < 256:
        return question, "explicit_gap"
    if sensitive(draft) and not REMINDER.fullmatch(draft.strip()):
        return "", "review"
    return draft, "model"
