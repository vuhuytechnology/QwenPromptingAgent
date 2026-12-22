"""Make a read-only task list for Gemini, without copying held or pilot examples."""

import hashlib
import json
from collections import Counter

from scripts.data.review_long_both import OBSERVED, OUT, batch
from scripts.data.select_long import lines, save

from domainprompt.data.long_cases import WORK
from domainprompt.data.phase2 import digest, encoded, require

ROOT2 = WORK.parent / "v2"
HAND = ROOT2 / "handoff"
PARENT = "f0fa245ae7862b7047ce3081579db60fc30249b3e4336a8dcd2bab2d4cb333b2"


def inputs() -> list:
    require(digest(OUT / "manifest.json") == PARENT, "unexpected review")
    meta = json.loads((OUT / "manifest.json").read_bytes())
    for name, sha in meta["sha256"].items():
        require(digest(OUT / name) == sha, name)
    return list(lines(OUT / "pending_review.jsonl"))


def assigned(row: dict) -> bool:
    gid = row["group_id"]
    return (
        batch(gid) == "gemini_neon"
        and row["state"] == "numbers"
        and "pilot" not in row["flags"]
        and gid not in OBSERVED
    )


def main() -> None:
    (ROOT2 / "gemini_neon").mkdir(parents=True, exist_ok=True)
    HAND.mkdir(parents=True, exist_ok=True)
    rows = [
        dict(**r, input_sha256=hashlib.sha256(encoded(r)).hexdigest())
        for r in inputs()
        if assigned(r)
    ]
    counts = Counter(r["domain"] for r in rows)
    require(counts == {"cybersecurity": 698, "machine_learning": 1326}, "assignment")
    f = HAND / "repair_queue.jsonl"
    save(f, rows)
    save(
        HAND / "manifest.json",
        [
            dict(
                parent=PARENT,
                revision="long-v2-B",
                pairs=len(rows),
                counts=dict(counts),
                files={f.name: dict(bytes=f.stat().st_size, sha256=digest(f))},
                approved_for_training=False,
                approved_for_evaluation=False,
            )
        ],
    )
    print(len(rows), digest(f))


if __name__ == "__main__":
    main()
