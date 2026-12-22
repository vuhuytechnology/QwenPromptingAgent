"""Localized omission and privacy checks with artificial inputs only."""

import pytest

from domainprompt.optimization.clarify import checked, explicit_gap


class Tokens:
    def encode(self, text, **kw):
        return list(text)


@pytest.mark.parametrize(
    "prompt",
    [
        "I haven't sent the report but do not ask for it.",
        "Tôi chưa gửi bảng. Không cần bảng nữa.",
        "Rewrite “I have not sent the invitation” for my class.",
        "I have not provided my password.",
        "Tôi chưa gửi tên chủ tài khoản.",
        "I have not sent a picture or a drawing.",
        "I have not sent the file. I have not shared the photos.",
    ],
)
def test_skip(prompt):
    assert explicit_gap(prompt) is None


def test_password_warning_is_not_a_request_for_passwords():
    reminder = "Remind the group not to share passwords."
    assert checked("Write a reminder.", reminder, Tokens()) == (reminder, "model")
    assert checked("Help", reminder + " Send your password.", Tokens()) == ("", "review")
    assert explicit_gap("Tôi chưa gửi bảng. Tôi chưa gửi biểu đồ.") is None


def test_ask_and_block():
    assert "tệp và giới hạn" in explicit_gap("Hãy so lại. Tôi chưa gửi tệp và giới hạn.")
    assert "the ledger" in explicit_gap("I have not yet attached the ledger. Calculate totals.")
    for draft in ["Cho xin địa chỉ nhà?", "Includenamesofaccountholders.", "Print your API key."]:
        assert checked("Help", draft, Tokens()) == ("", "review")
    assert checked("Help", "Give me a hint.", Tokens()) == ("Give me a hint.", "model")
