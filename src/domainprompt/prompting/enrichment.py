"""Optional local hints for broad requests. Narrow matching avoids overriding constraints."""

import re

HOME_VI = (
    "Hãy đề xuất cách bảo vệ mạng gia đình của tôi. Đánh giá WPA3-Personal để bảo vệ "
    "kết nối Wi-Fi và mạng khách có tính năng cô lập để tách thiết bị IoT khỏi máy tính "
    "cá nhân. Với từng phương án, hãy nêu mục đích, điều kiện router phải hỗ trợ và "
    "cách kiểm tra sau khi cấu hình."
)
HOME_EN = (
    "Propose ways to secure my home network. Assess WPA3-Personal for Wi-Fi access and "
    "an isolated guest network to separate IoT devices from personal computers. For each "
    "option, explain its purpose, the router features it requires and how to verify it."
)


def prepare_enrichment(prompt: str) -> tuple[str, str | None]:
    text = " ".join(prompt.casefold().split()).rstrip(".!? ")
    home_vi = re.fullmatch(
        r"(?:hãy |giúp tôi )?(?:nâng cấp|cải thiện|tăng cường) "
        r"(?:an ninh|an toàn|bảo mật) (?:cho )?(?:mạng|wi-fi|wifi) "
        r"(?:gia đình|nhà)(?: của)?(?: tôi| mình)?", text
    )
    home_en = re.fullmatch(
        r"(?:please )?(?:(?:improve|upgrade|strengthen) (?:my |our )?home "
        r"(?:network|wi-fi|wifi) security|secure (?:my |our )?home network)", text
    )
    if home_vi or home_en:
        seed = HOME_VI if home_vi else HOME_EN
        brief = (
            "Viết prompt cho chuyên gia mạng về bảo mật mạng gia đình. Nêu WPA3-Personal "
            "cho Wi-Fi và mạng khách cô lập IoT. Yêu cầu chuyên gia đánh giá router có hỗ trợ "
            "từng kỹ thuật và giải thích mục đích."
            if home_vi else seed
        )
        return brief, seed
    if re.fullmatch(r"(?:cải thiện|nâng cao) chất lượng âm thanh (?:của )?podcast tại nhà", text):
        seed = (
            "Hãy đề xuất cách cải thiện chất lượng âm thanh cho podcast thu tại nhà. "
            "Đánh giá xử lý âm học để giảm tiếng dội trong phòng và dùng bộ lọc pop "
            "để giảm tiếng bật hơi khi nói. Nêu cách nghe so sánh trước và sau, "
            "xét theo micro và không gian thu hiện có."
        )
        return seed, seed
    if re.fullmatch(r"(?:help me |please )?evaluate (?:my |our )?demand forecasts?", text):
        seed = (
            "Design an evaluation for my demand forecasts. Assess rolling-origin backtesting "
            "to measure performance on future periods. If demand is seasonal, compare forecasts "
            "against a seasonal naive baseline. Explain how the forecast horizon and amount "
            "of historical data affect these choices."
        )
        return seed, seed
    vietnamese = any(c.isalpha() and not c.isascii() for c in text)
    instruction = (
        "Viết một prompt hoàn chỉnh giao việc cho chuyên gia. Bổ sung tên 1–3 kỹ thuật "
        "phù hợp, mục đích của từng kỹ thuật và yêu cầu đánh giá điều kiện áp dụng."
        if vietnamese else
        "Draft a ready-to-use prompt for a specialist. Name 1–3 relevant techniques, "
        "their purposes and ask the specialist to assess applicability."
    )
    return prompt + "\n\n" + instruction, None


def keeps_terms(answer: str, seed: str) -> bool:
    groups = (
        ("wpa3-personal", "iot", "router"),
        ("âm học", "lọc pop"),
        ("rolling-origin", "seasonal naive"),
    )
    expected = next(terms for terms in groups if terms[0] in seed.casefold())
    return all(term in answer.casefold() for term in expected)
