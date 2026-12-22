"""Verify pilot measurements and optionally rebuild a missing E03 snapshot."""

import argparse
import json

import numpy as np
from scripts.evaluation.e03_retrieve import choose, score
from scripts.evaluation.score_e03 import RUN, analyze

from domainprompt.retrieval.e03 import (
    AREA,
    STORE,
    Encoder,
    accept,
    build,
    check,
    chunks,
    load_sections,
    read,
    restore,
    search,
    sha,
)


def verify(rebuild: bool = False) -> dict:
    import faiss
    import torch

    torch.manual_seed(42)
    faiss.omp_set_num_threads(1)
    encoder = Encoder()
    lock = read(AREA / "lock.json")
    check(
        sha(AREA / "cases.json") == lock["cases"] and sha(AREA / "RUN.md") == lock["protocol"],
        "Protocol",
    )
    if rebuild:
        build(encoder)
    index, stored = restore(encoder, lock["manifest"])
    docs, sections, audit = load_sections()
    check(
        docs == read(STORE / "documents.json") and audit == read(STORE / "manifest.json")["audit"],
        "Documents",
    )
    cases = read(AREA / "cases.json")
    tune = [q for q in cases if q["part"] == "tune"]
    vecs = {q["id"]: encoder.encode([q["prompt"]]) for q in cases}
    stats = {}
    for limit in (128, 192, 256):
        pieces = chunks(sections, encoder.tok, limit)
        x = encoder.encode([p["text"] for p in pieces], passage=True)
        if limit == 192:
            check(
                stored == pieces
                and np.allclose(x, index.reconstruct_n(0, index.ntotal), atol=1e-5),
                "Rebuild",
            )
            lookup = index
        else:
            lookup = faiss.IndexFlatIP(x.shape[1])
            lookup.add(x)
        ranks = {q["id"]: search(lookup, pieces, vecs[q["id"]])[:5] for q in tune}
        policy = {k: lock[k] for k in ("threshold", "k")}
        stats[limit] = dict(pieces=len(pieces), tune=score(tune, ranks, **policy))
        if limit == 192:
            check(choose(tune, ranks) == policy, "Tuning drift")
            for part in ("tune", "check"):
                saved = read(AREA / (part + ".json"))
                for uid, expected in saved["ranking"].items():
                    hits = search(index, stored, vecs[uid])[:5]
                    check([h["id"] for h in hits] == [h["id"] for h in expected], "Top 5 order")
                    check(
                        np.allclose(
                            [h["score"] for h in hits], [h["score"] for h in expected], atol=1e-5
                        ),
                        "Score",
                    )
                    if part == "check":
                        check(accept(hits, policy) == saved["retrieved"][uid], "Selection")
    check(analyze() == read(RUN / "summary.json"), "Evaluation mismatch")
    return stats


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--restore", action="store_true", help="Recreate a missing snapshot")
    print(json.dumps(verify(parser.parse_args().restore), indent=2))
