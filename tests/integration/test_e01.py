"""Offline CPU replay of E01. No generation, raw sources or sealed splits."""

import json
from pathlib import Path

import pytest
from openpyxl import load_workbook
from scripts.inference.e00 import digest, read_json
from scripts.inference.score_e01 import analyze

from domainprompt.prompting.e01 import AREA, ROOT

pytestmark = pytest.mark.integration


def completed() -> list[Path]:
    return [
        f.parent
        for f in sorted(AREA.glob("E01_pilot_*/log.json"))
        if read_json(f)["status"] == "OK"
    ]


@pytest.mark.parametrize("run", completed(), ids=lambda p: p.name if isinstance(p, Path) else None)
def test_measured_budgets(run):
    log = read_json(run / "log.json")
    assert len(log["rounds"]) == 5
    ids = log["chat"]["input_lengths"]
    assert len(ids) == 16
    for i, info in enumerate(log["rounds"]):
        path = run / info["file"]
        assert digest(path) == info["sha256"]
        rows = read_json(path)["requests"]
        cases = set(ids) if not i else {"A-vi", "H-en"}
        assert len(rows) == len(cases) * len(log["active"])
        assert {(r["branch"], r["case_id"]) for r in rows} == {
            (arm, uid) for arm in log["active"] for uid in cases
        }
        for row in rows:
            assert row["input_tokens"] == log["input_lengths"][row["branch"]][row["case_id"]]
            assert 0 < row["input_tokens"] <= 768
            assert 0 < row["new_tokens"] <= 256
            assert row["total_ms"] >= row["generate_ms"] > 0


def test_permitted_examples_and_control():
    from scripts.inference.e01 import settings

    config, _, pilot, cases, chats, log = settings()
    assert not log["blocked"] and len(log["active"]) == 7
    assert set(config["branches"]["few"]) == {"P2G03", "P2S02"}
    for case in cases:
        uid = case["id"]
        assert chats["E00"][uid][0]["content"] == pilot["system_prompt"]
        assert chats["one"][uid][:-1] == chats["few"][uid][:3]
        for group in chats.values():
            assert group[uid][-1] == {"role": "user", "content": case["prompt"]}
            assert all(sorted(m) == ["content", "role"] for m in group[uid])


def test_review_and_selection():
    runs = [p for p in completed() if (p / "selection.json").exists()]
    if not runs:
        pytest.skip("No scored pilot yet")
    for run in runs:
        summary, rows = analyze(run)
        assert summary == read_json(run / "selection.json")
        assert summary["official_selection"] is None
        expected = 3 if run.name.startswith("E01_pilot_frame_") else 7
        assert len(rows) == 16 * expected and len(summary["branches"]) == expected
        assert rows == read_json(run / "scores.json")["rows"]
        assert summary["pilot_candidate"] in summary["branches"]
        assert json.loads((run / "review.json").read_bytes())["reviewer"] == "OpenAI Codex"


def test_anonymous_workbook():
    books = list((ROOT / "reports").glob("Phase03_Review_E01_pilot_*.xlsx"))
    if not books:
        pytest.skip("Local copies only")
    for path in books:
        book = load_workbook(path, read_only=True)
        run = AREA / book.worksheets[0]["B7"].value
        assert book.worksheets[0]["B8"].value == digest(run / "blind.json")
        rows = list(book.worksheets[1].values)
        blind = read_json(run / "blind.json")["entries"]
        assert len(rows) == len(blind) + 1 and len(rows[0]) == 12
        for row, entry in zip(rows[1:], blind, strict=True):
            assert row[0] == entry["id"] and row[1] == entry["case"]
            assert (row[3] or "") == entry["text"]
        book.close()


def test_pilot_lock_and_demo_sequence():
    import yaml
    from scripts.inference.e00 import fingerprint
    from scripts.inference.e01 import settings
    from scripts.inference.e01_frame import FRAME, wrap

    lock = read_json(ROOT / "prompts/e01_pilot.lock.json")
    assert lock["status"] == "pilot_only" and not lock["approved_for_training"]
    selection = ROOT / lock["source"]
    assert digest(selection) == lock["selection_sha256"]
    assert read_json(selection)["pilot_candidate"] == "framed_few"
    assert digest(AREA / "pilot_validation.json") == lock["pilot_sha256"]
    for name, sha in {**lock["code"], **lock["config_files"]}.items():
        assert digest(ROOT / name) == sha
    config, _, _, _, chats, meta = settings()
    assert config["branches"]["few"] == lock["demo_order"]
    assert config["train_manifest_sha256"] == lock["train_manifest_sha256"]
    assert meta["model"]["revision"] == lock["revision"] == lock["tokenizer_revision"]
    patterns = yaml.safe_load(FRAME.read_text(encoding="utf8"))
    prefixes = {lang: wrap(chats["few"][f"A-{lang}"], patterns[lang])[:-1] for lang in ("vi", "en")}
    assert fingerprint(dict(pattern=patterns, **prefixes)) == lock["template_sha256"]


def test_same_input_same_review():
    judgments = {}
    for run in completed():
        if not (run / "review.json").exists():
            continue
        labels = read_json(run / "review.json")["judgments"]
        for item in read_json(run / "blind.json")["entries"]:
            key = (item["case"], item["text"])
            review = labels[item["id"]]
            assert judgments.setdefault(key, review) == review
