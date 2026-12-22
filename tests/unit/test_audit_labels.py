"""Small synthetic tests for label review without access to candidate data."""

from scripts.data.audit_labels import checks, compare_numbers, patched, proposal


def pair(vi: tuple, en: tuple, action: str = "rewrite") -> dict:
    return dict(
        group_id="fixture",
        pattern_id="fixture",
        action=action,
        vi=dict(prompt=vi[0], target=vi[1]),
        en=dict(prompt=en[0], target=en[1]),
    )


def test_ticket_cue_cannot_hide_changed_value() -> None:
    source = "Model Audit Ticket #ML-318 cancelled API 1 2 2 3 4 67"
    r = pair((source, "Keep 67"), (source, "Keep 67"))
    assert not compare_numbers(r)[1]
    r["en"]["target"] = "Keep 68"
    assert "digits" in compare_numbers(r)[1]


def test_table_swapping_rows_is_visible_despite_matching_digit_bags() -> None:
    x = "A11 / 7 / 15 and A13 / 3 / 20"
    y = "A11,7,20\nA13,3,15"
    r = pair((x, y), (x, y))
    notes, issues, n = checks(r)
    assert n == 4 and not notes and "evidence" in issues


def test_clarify_not_required_to_repeat_table_but_cannot_invent_codes() -> None:
    r = pair(
        ("Lô 3 có 27 ca.", "Áp dụng quy tắc nào?"),
        ("Batch 3 has 27 cases.", "Which rule applies?"),
        "clarify",
    )
    assert not checks(r)[1]
    r["en"]["target"] = "How should case 52 be handled?"
    assert "ask_number" in checks(r)[1]
    r["en"]["target"] = "What is the limit for p95?"
    assert "p95" in checks(r)[1]


def test_source_fact_order_checked_again_after_proposal() -> None:
    r = pair(
        ("Bộ số (không thêm dữ liệu)", "So theo AUC, ECE, Brier."),
        ("Scores (AUC, ECE, Brier)", "Compare scores."),
    )
    issues = checks(r)[1]
    assert issues == ["order"]
    new = patched(r, proposal(r, issues))
    assert not checks(new)[1]
    assert "AUC" not in r["vi"]["prompt"]


def test_deadline_not_auto_cleared_as_clock_metadata() -> None:
    r = pair(("Chốt trước 16:00", "Chốt."), ("Must be wrapped up before 16:00", "Complete."))
    assert checks(r)[1] == ["deadline"]


def test_double_word_fix_does_not_edit_original_or_lose_other_issue() -> None:
    r = pair(("Lập bảng", "Soạn bảng."), ("List with `code`", "Make policy policy table."))
    issues = checks(r)[1]
    assert set(issues) == {"literal", "double"}
    revised = patched(r, proposal(r, issues))
    assert checks(revised)[1] == ["literal"]
    assert "policy policy" in r["en"]["target"]
