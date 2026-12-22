"""Read only fixed A/B data files. Compare complete bilingual pairs without saving vectors."""

import argparse
import json
from collections import Counter, defaultdict
from math import ceil

from scripts.data.lexical_long import selected
from scripts.data.select_long import DEST, lines, save, texts

from domainprompt.data.e5_review import LEXICAL, NEAR, PILOT_LEXICAL, encode, grams, jaccard
from domainprompt.data.expansion_audit import DEV, PILOT
from domainprompt.data.long_cases import LANGS, WORK, spec
from domainprompt.data.phase2 import ROOT, digest, require

B = WORK / "gemini_neon"
OUT = ROOT / "data/processed/long-v1-review"
A_HASH = "db750dcb6093c1399937a50bc538eee009a4f9fdc341dbf8b5650a13b15b4ad2"
B_HASH = "2d4a4f52a08ddbe27a5ff89d756f5170333351e9bed417f3f3c92128b1d6551f"
B_FILES = {
    "cybersecurity.jsonl",
    "machine_learning.jsonl",
    "generate_long_v1.py",
    "cyber_scenarios.py",
    "ml_scenarios.py",
}


def load_all() -> list:
    cfg = spec()
    require(
        digest(DEST / "manifest.json") == A_HASH and digest(B / "manifest.json") == B_HASH,
        "unexpected manifest",
    )
    a = json.loads((DEST / "manifest.json").read_bytes())
    b = json.loads((B / "manifest.json").read_bytes())
    for name, sha in a["sha256"].items():
        require(digest(DEST / name) == sha, name)
    require(
        b["part"] == "B" and b["revision"] == cfg["revision"] and set(b["files"]) == B_FILES,
        "B delivery list",
    )
    require(
        b["config_sha256"] == digest(ROOT / "configs/datasets/long_v1.json")
        and b["pilot_yaml_sha256"] == digest(ROOT / "configs/experiments/e00_pilot.yaml")
        and b["tokenizer"]["tokenizer_json_sha256"] == cfg["tokenizer_sha256"],
        "B config",
    )
    for name in B_FILES:
        data = b["files"][name]
        require(
            digest(B / name) == data["sha256"] and (B / name).stat().st_size == data["bytes"], name
        )
    rows = selected()
    for code, domain in zip("CM", cfg["owners"]["gemini_neon"], strict=True):
        batch = list(lines(B / (domain + ".jsonl")))
        require(
            Counter((r["band"], r["action"]) for r in batch)
            == Counter(
                {(k, act): n for k, v in b["quotas"][domain].items() for act, n in v.items()}
            ),
            "action quotas",
        )
        require(
            Counter(r["band"] for r in batch)
            == Counter({k: cfg["quotas"][domain][k] for k in cfg["bands"]}),
            "band quotas",
        )
        for i, r in enumerate(batch, 1):
            g = r["group_id"]
            require(
                g == f"LP1-{code}-{i:05d}"
                and r["domain"] == domain
                and r["author"] == "Gemini Neon"
                and r["source"] == "original_synthetic",
                g,
            )
            require(
                r["difficulty"] in {"easy", "medium", "hard"}
                and all(
                    isinstance(r[k], str) and r[k].strip()
                    for k in ("family_id", "pattern_id", "intent", "rule", "subdomain")
                ),
                g,
            )
            require(
                (r["action"] == "rewrite" and r["missing"] is None)
                or (
                    r["action"] == "clarify"
                    and isinstance(r["missing"], str)
                    and r["missing"].strip()
                ),
                g,
            )
            for lang in LANGS:
                require(
                    set(r[lang]) == {"prompt", "target"}
                    and all(isinstance(s, str) and s.strip() for s in r[lang].values()),
                    g,
                )
                target = r[lang]["target"]
                if r["action"] == "clarify":
                    require(target.endswith("?") and target.count("?") == 1, g)
        rows.extend(batch)
    require(
        len(rows) == len({r["group_id"] for r in rows}) == 15000
        and all(r["human_verified"] is False for r in rows),
        "unique pending pairs",
    )
    return rows


def references() -> list:
    return [
        (key + "-" + c["id"], c["prompt"])
        for key, path in (("E00", DEV), ("E01", PILOT))
        for c in json.loads(path.read_bytes())["cases"]
    ]


def semantic(rows: list) -> None:
    import torch

    refs = references()
    v, meta = encode(texts(rows) + [p for _, p in refs], batch_size=24)
    n = len(rows)
    print("encoded", n, meta["max_tokens"], flush=True)
    ledger = []
    edges = []
    names = [r["group_id"] for r in rows]
    for start in range(0, n, 128):
        end = min(n, start + 128)
        sim = v[2 * start : 2 * end] @ v.T
        grid = sim[:, : 2 * n].reshape(end - start, 2, n, 2)
        idx = torch.arange(end - start, device=v.device)
        paired = grid[idx, 0, start + idx, 1].tolist()
        top, pilot = sim[:, 2 * n :].reshape(end - start, -1).max(1)
        scores = grid.amax((1, 3))
        scores[idx, idx + start] = -2
        best, peer = scores.max(1)
        side_a = scores[:, :9750].amax(1).tolist()
        side_b = scores[:, 9750:].amax(1).tolist()
        data = zip(best.tolist(), peer.tolist(), top.tolist(), pilot.tolist(), paired, strict=True)
        for j, (x, k, y, t, z) in enumerate(data):
            i = start + j
            ledger.append(
                dict(
                    group_id=names[i],
                    nearest=names[k],
                    cosine=x,
                    translation=z,
                    other_batch=side_b[j] if i < 9750 else side_a[j],
                    pilot_id=refs[t % len(refs)][0],
                    pilot=y,
                )
            )
        a, b = (scores >= NEAR).nonzero(as_tuple=True)
        keep = a + start < b
        a, b = a[keep], b[keep]
        for i, k, x in zip(a.tolist(), b.tolist(), scores[a, b].tolist(), strict=True):
            edges.append(dict(a=names[start + i], b=names[k], cosine=x))
    meta.update(
        peak_allocated_bytes=torch.cuda.max_memory_allocated() if v.is_cuda else None,
        pilots=len(refs),
        dev_sha256=digest(DEV),
        pilot_sha256=digest(PILOT),
    )
    save(OUT / "cosine.jsonl", ledger)
    save(OUT / "e5_edges.jsonl", edges)
    save(OUT / "encoder.json", [meta])
    print("E5", len(edges), "edges", sum(r["cosine"] >= NEAR for r in ledger), "flagged")


def exact_edges(items: list[set], limit: float):
    """Exact Jaccard join using rare prefixes, a length window and integer bit sets."""
    from bisect import bisect_left

    freq = Counter(t for s in items for t in s)
    order = {t: i for i, t in enumerate(sorted(freq, key=lambda k: (freq[k], k)))}
    postings = defaultdict(list)
    masks = {}
    for i in sorted(range(len(items)), key=lambda j: len(items[j])):
        row = items[i]
        size = len(row)
        lo = ceil(size * limit)
        terms = sorted(order[t] for t in row)
        mask = 0
        for t in terms:
            mask |= 1 << t
        masks[i] = mask
        candidates = set()
        for term in terms[: size - lo + 1]:
            posting = postings[term]
            at = bisect_left(posting, (lo, -1))
            candidates.update(j for _, j in posting[at:])
            posting.append((size, i))
        for j in candidates:
            if j // 2 == i // 2:
                continue
            common = (mask & masks[j]).bit_count()
            score = common / (size + len(items[j]) - common)
            if score >= limit:
                yield min(i, j) // 2, max(i, j) // 2, score


def lexical(rows: list) -> None:
    vocab = {}

    def termset(s: str) -> set:
        return {vocab.setdefault(t, len(vocab)) for t in grams(s)}

    terms = [termset(s) for s in texts(rows)]
    refs = [(k, termset(s)) for k, s in references()]
    print("lexical", len(terms), len(vocab), flush=True)
    pairs = {}
    for a, b, x in exact_edges(terms, LEXICAL):
        pairs[a, b] = max(pairs.get((a, b), 0), x)
    edges = [
        dict(a=rows[i]["group_id"], b=rows[j]["group_id"], jaccard=x, kind="pairs")
        for (i, j), x in sorted(pairs.items())
    ]
    for j, r in enumerate(rows):
        for name, ref in refs:
            x = max(jaccard(s, ref) for s in terms[2 * j : 2 * j + 2])
            if x >= PILOT_LEXICAL:
                edges.append(dict(a=r["group_id"], b=name, jaccard=x, kind="pilot"))
    original = {r["group_id"] for r in rows[:9750]}
    require(
        [e for e in edges if e["a"] in original and e["b"] in original]
        == list(lines(DEST / "lexical.jsonl")),
        "A lexical edge drift",
    )
    save(OUT / "lexical_edges.jsonl", edges)
    print("lexical", len(edges), "edges")


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("step", choices=["e5", "lexical", "qwen"])
    args = parser.parse_args()
    rows = load_all()
    OUT.mkdir(parents=True, exist_ok=True)
    print("verified inputs", len(rows), flush=True)
    if args.step == "e5":
        semantic(rows)
    elif args.step == "lexical":
        lexical(rows)
    else:
        from scripts.data.check_long import tokenizer_check

        lengths, summary = tokenizer_check(rows)
        save(
            OUT / "lengths.jsonl",
            [dict(group_id=r["group_id"], **v) for r, v in zip(rows, lengths, strict=True)],
        )
        save(OUT / "qwen.json", [summary])
        print(summary)


if __name__ == "__main__":
    main()
