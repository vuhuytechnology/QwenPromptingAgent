"""Optional local checks. Only counts or opaque ids may enter failure output."""

import json
from collections import Counter

import pytest
from openpyxl import load_workbook

from domainprompt.data.phase2 import ROOT, digest, require

CANDIDATE = ROOT / "data/metadata/p2-rc1/manifest.json"
BOOK = ROOT / "reports/Phase02_Review_p2-rc1.xlsx"
pytestmark = [
    pytest.mark.integration,
    pytest.mark.skipif(
        not BOOK.exists(), reason="requires the local review copy and local split files"
    ),
]


def test_review_excludes_sealed_content():
    book = load_workbook(BOOK)
    assert book.sheetnames == ["Bắt đầu", "So cặp", "Nhãn", "Nguồn", "Gần nhau", "Nghiệm thu"]
    assert digest(CANDIDATE) == book.worksheets[0]["B8"].value
    assert all(len(sheet.data_validations.dataValidation) == 1 for sheet in book.worksheets[1:])
    assert book["So cặp"].max_row == 13
    rows = list(book["Nhãn"].values)[1:]
    assert Counter(row[1] for row in rows) == {"train": 64, "validation": 8}
    assert len({row[0] for row in rows}) == 72
    cells = [cell for sheet in book for row in sheet for cell in row]
    require(not any(cell.data_type == "f" for cell in cells), "unexpected formula in review")
    values = " ".join(str(cell.value) for cell in cells)
    for split in ("test", "ood"):
        source = ROOT / f"data/interim/p2-rc1/{split}.jsonl"
        for line in source.read_bytes().splitlines():
            group = json.loads(line)
            for lang in ("vi", "en"):
                require(all(v not in values for v in group[lang].values()), "sealed content")


def test_files_and_group_ownership():
    manifest = json.loads(CANDIDATE.read_bytes())
    owners = {}
    total = 0
    for file, checksum in manifest["outputs"].items():
        path = ROOT / file
        require(digest(path) == checksum, "file mismatch")
        if path.name != "lineage.jsonl":
            continue
        entries = [json.loads(line) for line in path.read_bytes().splitlines()]
        total += len(entries)
        for entry in entries:
            gid = entry["group_id"]
            require(owners.setdefault(gid, entry["split"]) == entry["split"], "shared group")
            require(not entry["human_verified"] and not entry["approved_for_training"], "gate")
    assert total == manifest["n"] == 88
    assert dict(Counter(owners.values())) == manifest["groups"]
