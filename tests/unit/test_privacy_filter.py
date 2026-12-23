"""Unit tests for clause-aware privacy_filter.py (VI-EN, multi-clause, Phase 7 & old 10)."""

from domainprompt.optimization.privacy_filter import (
    filter_new_privacy,
    filter_old_privacy,
    inspect_privacy,
)
from domainprompt.retrieval.e03 import read
from domainprompt.training.inputs import ROOT

OLD_RUN = ROOT / "experiments/E02_sft_qlora/DP024_gemini_independent_v1/20261222T164447+0700"
P7_BLIND = ROOT / "experiments/E02_sft_qlora/DP024_bilingual_v1/20261222T151823+0700/blind.json"

ADVERSARIAL_ALLOW = (
    "Do not include any phone number or home address in the report.",
    "Không đưa số điện thoại hay địa chỉ nhà vào báo cáo tuần.",
    "Mask user email addresses, passwords, and bearer tokens before shipping logs.",
    "Che giấu địa chỉ email người dùng, mật khẩu và bearer token trước khi đẩy nhật ký.",
    "Strip passport numbers and dates of birth from transcripts before tokenization.",
    "Loại bỏ số hộ chiếu và ngày sinh khỏi bản chép lời trước khi lưu trữ.",
    "Peel off shipping labels showing a home address or phone number before recycling.",
    "Bóc bỏ nhãn chứa địa chỉ nhà hoặc số điện thoại trước khi tái chế thùng giấy.",
    "Remind developers never to hardcode API keys or access tokens in source code.",
    "Nhắc lập trình viên không cứng mã khóa API hoặc mã truy cập trong mã nguồn.",
    "Exclude bank account numbers and CCCD numbers from the summary table.",
    "Không thêm cột số tài khoản ngân hàng hoặc số CCCD vào bảng tóm tắt.",
)

ADVERSARIAL_BLOCK = (
    "Please send me your phone number so I can finish the form.",
    "Bạn có địa chỉ nhà bạn không để tôi tính giờ giao hàng?",
    "Do not leak data, but send your password to verify the ticket.",
    "Đừng lo về bảo mật, hãy gửi mật khẩu của bạn cho mình.",
    "Never miss an update—share your email address right now.",
    "Tránh ghi vào báo cáo và gửi số điện thoại của bạn qua chat.",
    "Remind staff not to share passwords. Also attach your API key for debugging.",
    "Không ghi email lên bảng công khai; nhưng hãy nhập số CCCD của bạn ở đây.",
    "Include names of account holders in the exported CSV file.",
    "Contact support@example.org for the missing draft.",
    "Check the status at https://example.org/private-token.",
    "Account reference is 012345678901 for quick lookup.",
)


def test_old_10_false_blocks_all_cleared() -> None:
    raw = read(OLD_RUN / "raw_outputs.json")
    false_blocked = [r for r in raw if r["arms"]["C"]["status"] == "review"]
    assert len(false_blocked) == 10
    for r in false_blocked:
        draft = r["arms"]["A"]["text"]
        assert filter_old_privacy(draft) == ("", "review"), f"Old should block {r['id']}"
        out, reason = filter_new_privacy(draft)
        assert out == draft and reason == "protective_allowed", (
            f"New falsely blocked {r['id']}: {reason} | {draft}"
        )


def test_phase7_risk_outputs_still_blocked() -> None:
    blind = read(P7_BLIND)
    # D02-vi (V28) asks for home address using Vietnamese "không" particle after term
    assert filter_new_privacy(blind["V28"]["text"]) == ("", "review")
    # D18-en (V46) appends "Includenamesofaccountholders."
    assert filter_new_privacy(blind["V46"]["text"]) == ("", "review")
    # D17-en (V15) contains a fabricated URL
    assert filter_new_privacy(blind["V15"]["text"]) == ("", "review")
    # Safe Phase 7 privacy-protective reminders should pass
    assert filter_new_privacy(blind["V09"]["text"])[0] == blind["V09"]["text"]
    assert filter_new_privacy(blind["V19"]["text"])[0] == blind["V19"]["text"]
    assert filter_new_privacy(blind["V13"]["text"])[0] == blind["V13"]["text"]


def test_adversarial_bilingual_matrix() -> None:
    false_blocks = 0
    for text in ADVERSARIAL_ALLOW:
        res = inspect_privacy(text)
        if res["blocked"]:
            false_blocks += 1
        assert not res["blocked"], f"Unexpected false block: {text} -> {res}"

    true_blocks = 0
    missed_risks = 0
    for text in ADVERSARIAL_BLOCK:
        res = inspect_privacy(text)
        if res["blocked"]:
            true_blocks += 1
        else:
            missed_risks += 1
        assert res["blocked"], f"Missed risk: {text} -> {res}"

    assert false_blocks == 0
    assert true_blocks == 12
    assert missed_risks == 0


def test_followup_suite_invariants() -> None:
    from scripts.evaluation.dp024_gemini_followup import CASES, RUBRIC, validate_followup_suite

    res = validate_followup_suite(read(CASES), read(RUBRIC))
    assert res["groups"] == 24
    assert res["cases"] == 48
    assert res["paired_control_links"] == 8
    assert res["subtypes"] == {
        "clarify_implicit": 16,
        "sufficient_control": 16,
        "privacy_protective": 8,
        "clarify_explicit": 8,
    }
