"""E03 validation only. Freeze tuning before scoring independent check topics."""

import argparse
import platform
import time
from collections import Counter
from pathlib import Path

import numpy as np

from domainprompt.retrieval.e03 import (
    AREA,
    ROOT,
    STORE,
    Encoder,
    accept,
    build,
    check,
    create,
    read,
    restore,
    search,
    sha,
)


def score(cases: list, rankings: dict, k: int, threshold: float) -> dict:
    check(bool(cases), "Empty split")
    positives = sum(bool(q["relevant"]) for q in cases)
    negatives = len(cases) - positives
    check(positives > 0 and negatives > 0, "Need positive and no-hit queries")
    n = good = right_reject = wrong_return = miss = 0
    for q in cases:
        got = [h["section"] for h in rankings[q["id"]][:k] if h["score"] >= threshold]
        relevant = set(q["relevant"])
        check(len(relevant) <= 1, "Pilot permits only one relevant section")
        n += len(got)
        good += len(set(got) & relevant)
        right_reject += not got and not relevant
        wrong_return += bool(got) and bool(relevant) and not relevant.intersection(got)
        miss += not got and bool(relevant)
    recall = good / positives
    reject = right_reject / negatives
    return dict(
        n=len(cases),
        positive=positives,
        negative=negatives,
        correct=good,
        returned=n,
        missed=miss,
        wrong_source=wrong_return,
        rejected_correctly=right_reject,
        precision=good / n if n else 0,
        recall=recall,
        specificity=reject,
        balanced=(recall + reject) / 2,
    )


def choose(cases: list, ranking: dict) -> dict:
    check(all(q["part"] == "tune" for q in cases), "Check set is not for tuning")
    grid = []
    for k in (1, 3, 5):
        for tick in range(120, 201):
            threshold = tick / 200
            item = score(cases, ranking, k, threshold)
            grid.append((item["balanced"], item["precision"], -k, threshold))
    _, _, neg_k, threshold = max(grid)
    return dict(k=-neg_k, threshold=threshold)


def summarize(split: list, ranks: dict, policy: dict) -> dict:
    return {
        lang: dict(
            raw={str(k): score(sub, ranks, k, -2) for k in (1, 3, 5)},
            selected=score(sub, ranks, **policy),
        )
        for lang, sub in [("all", split)]
        + [(a, [q for q in split if q["lang"] == a]) for a in ["vi", "en"]]
    }


def run(rebuild: bool) -> None:
    import faiss
    import torch
    from transformers import __version__

    faiss.omp_set_num_threads(1)
    torch.manual_seed(42)
    start = time.perf_counter()
    encoder = Encoder()
    if rebuild:
        meta = build(encoder)
        print("Built", meta["n"], meta["dimension"], flush=True)
    snapshot = sha(STORE / "manifest.json")
    index, pieces = restore(encoder, snapshot)
    docs = index.reconstruct_n(0, index.ntotal)
    check(np.allclose(np.linalg.norm(docs, axis=1), 1, atol=1e-5), "Index not normalized")
    check(
        np.allclose(docs, encoder.encode([p["text"] for p in pieces], passage=True), atol=1e-5),
        "Re-encoding drift",
    )
    cases = read(AREA / "cases.json")
    check(len(cases) == len({q["id"] for q in cases}) == 56, "Coverage")
    keys = {p["section"] for p in pieces}
    check(all(set(q["relevant"]) <= keys for q in cases), "Unknown relevance")
    check(
        not {q["prompt"].casefold() for q in cases} & {v["text"].casefold() for v in pieces},
        "Repeated",
    )
    check(Counter(q["part"] for q in cases) == {"tune": 32, "check": 24}, "Split")
    sets = [{i for q in cases if q["part"] == s for i in q["relevant"]} for s in ("tune", "check")]
    check(sets[0].isdisjoint(sets[1]), "Topic leakage")
    for _ in range(3):
        search(index, pieces, encoder.encode(["Đo thời gian truy xuất."]))
    selected = None
    for part in ("tune", "check"):
        subset = [q for q in cases if q["part"] == part]
        ranks = {}
        times = []
        faiss_times = []
        for q in subset:
            t0 = time.perf_counter()
            v = encoder.encode([q["prompt"]])
            t1 = time.perf_counter()
            hits = search(index, pieces, v)
            t2 = time.perf_counter()
            times.append((t2 - t0) * 1000)
            faiss_times.append((t2 - t1) * 1000)
            ref = docs @ v[0]
            check(pieces[int(ref.argmax())]["id"] == hits[0]["id"], "Top1 mismatch")
            lookup = {o["id"]: ref[i] for i, o in enumerate(pieces)}
            check(all(abs(lookup[h["id"]] - h["score"]) < 1e-5 for h in hits), "Wrong score")
            ranks[q["id"]] = hits[:5]
        if part == "tune":
            selected = choose(subset, ranks)
            lock = dict(
                selected,
                manifest=snapshot,
                cases=sha(AREA / "cases.json"),
                protocol=sha(AREA / "RUN.md"),
                runner=sha(Path(__file__)),
                env_lock=sha(ROOT / "requirements/phase05-win-py311.lock"),
            )
            if (AREA / "lock.json").exists():
                check(read(AREA / "lock.json") == lock, "Locked selection changed")
            else:
                create(AREA / "lock.json", lock)
            create(
                AREA / "tune.json", dict(scores=summarize(subset, ranks, selected), ranking=ranks)
            )
            print("Locked", selected, flush=True)
        else:
            check(selected is not None, "No selection")
            bycase = {q["id"]: accept(ranks[q["id"]], selected) for q in subset}
            result = dict(
                scores=summarize(subset, ranks, selected),
                retrieved=bycase,
                ranking=ranks,
                latency_ms=times,
                faiss_ms=faiss_times,
                mean_ms=np.mean(times),
                p95_ms=np.percentile(times, 95),
                platform=platform.platform(),
                torch=torch.__version__,
                transformers=__version__,
                elapsed=time.perf_counter() - start,
            )
            create(AREA / "check.json", result)
            print(result["scores"]["all"], result["mean_ms"], flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--build", action="store_true")
    run(parser.parse_args().build)
