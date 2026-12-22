"""DP-018 development overlap, no persistent embeddings, no held-out inputs."""

import json
from pathlib import Path

import yaml

from domainprompt.data.e5_review import PILOT_LIMIT, encode
from domainprompt.data.phase2 import normalized
from domainprompt.prompting.e01 import AREA, CONFIG, train_examples
from domainprompt.training.inputs import ROOT, SPLIT, sha, verify_split

OUT = ROOT / "experiments/E02_sft_qlora/DP018_pilot_v1"


def main() -> None:
    verify_split()
    data = json.loads((OUT / "development.json").read_bytes())
    old = json.loads((AREA / "pilot_validation.json").read_bytes())["cases"]
    demos = train_examples(
        yaml.safe_load(CONFIG.read_bytes()), json.loads((AREA / "demo_review.json").read_bytes())
    )
    cases = old + data["long"] + data["controls"]
    train = [json.loads(row)["prompt"] for row in (SPLIT / "train.jsonl").read_bytes().splitlines()]
    ref = train + [d[0] for d in demos.values()]
    new = [c["prompt"] for c in cases]
    vectors, meta = encode(new + ref, batch_size=24)
    n = len(new)
    scores = vectors[:n] @ vectors.T
    for i, item in enumerate(cases):
        for j, other in enumerate(cases):
            if item["group"] == other["group"]:
                scores[i, j] = -2
    matches = {}
    exact = {normalized(t) for t in ref}
    for i, c in enumerate(cases):
        matches[c["id"]] = dict(
            exact_reference=normalized(c["prompt"]) in exact,
            train=float(scores[i, n : n + len(train)].max()),
            demo=float(scores[i, n + len(train) :].max()),
            other_group=float(scores[i, :n].max()),
        )
    audit = dict(
        encoder=meta,
        train=len(train),
        demos=len(demos),
        threshold=PILOT_LIMIT,
        train_sha256=sha(SPLIT / "train.jsonl"),
        dev_sha256=sha(OUT / "development.json"),
        pilot_sha256=sha(AREA / "pilot_validation.json"),
        script=sha(Path(__file__)),
        matches=matches,
    )
    with (OUT / "overlap.json").open("x", encoding="utf8") as f:
        json.dump(audit, f, indent=2)
    print(max(r["train"] for r in matches.values()))
    print(
        {k: v for k, v in matches.items() if v["exact_reference"] or max(v.values()) >= PILOT_LIMIT}
    )


if __name__ == "__main__":
    main()
