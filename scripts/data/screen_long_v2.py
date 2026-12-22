"""Recompute all cross-language edges on the v2 A selection pool, with no persisted embeddings."""

import argparse
from collections import defaultdict

from scripts.data.make_long import eligible
from scripts.data.reconcile_long import A, digits
from scripts.data.scan_long_both import exact_edges, references
from scripts.data.select_long import lines, save, texts

from domainprompt.data.e5_review import LEXICAL, NEAR, PILOT_LEXICAL, encode, grams, jaccard
from domainprompt.data.long_cases import CONFIG
from domainprompt.data.phase2 import require


def short_cases() -> list:
    out = []
    file = CONFIG / "long_v2_short.txt"
    for i, line in enumerate(file.read_text(encoding="utf8").splitlines(), 1):
        vi, v, en, e = line.split("|")
        out.append(
            dict(
                group_id=f"LP2-S-{9000 + i:05}",
                domain="software_engineering",
                family_id=f"S2-manual-{i:02}",
                pattern_id="S2-open-request",
                band="short",
                subdomain="developer_requests",
                action="rewrite",
                difficulty="easy",
                intent=vi,
                rule="Giữ ý định và ràng buộc trong yêu cầu.",
                missing=None,
                vi=dict(prompt=vi, target=v),
                en=dict(prompt=en, target=e),
                source="original_synthetic",
                author="OpenAI Codex",
                human_verified=False,
                approved_for_training=False,
                approved_for_evaluation=False,
                state="pending_review",
            )
        )
    return out


def candidates() -> list:
    rows = list(lines(A / "baseline.jsonl"))
    fresh = [r for r in lines(A / "additions.jsonl") if r["band"] != "short"] + short_cases()
    require(len({(r["family_id"], r["pattern_id"]) for r in fresh}) == len(fresh), "repeated task")
    for r in fresh:
        require(
            eligible(r)
            and all(digits(r["vi"][k]) == digits(r["en"][k]) for k in ("prompt", "target")),
            r["group_id"],
        )
    rows.extend(fresh)
    require(len({r["group_id"] for r in rows}) == len(rows), "duplicate id")
    return rows


def semantic(rows: list) -> None:
    import torch

    refs = references()
    v, meta = encode(texts(rows) + [p for _, p in refs], batch_size=24)
    n = len(rows)
    ids = [r["group_id"] for r in rows]
    scores = []
    edges = []
    for start in range(0, n, 128):
        end = min(n, start + 128)
        sim = v[2 * start : 2 * end] @ v.T
        pilot, key = sim[:, 2 * n :].reshape(end - start, -1).max(1)
        grid = sim[:, : 2 * n].reshape(end - start, 2, n, 2).amax((1, 3))
        ix = torch.arange(end - start, device=v.device)
        grid[ix, ix + start] = -2
        top, peer = grid.max(1)
        for j, (x, k, y, t) in enumerate(
            zip(top.tolist(), peer.tolist(), pilot.tolist(), key.tolist(), strict=True)
        ):
            scores.append(
                dict(
                    group_id=ids[start + j],
                    nearest=ids[k],
                    cosine=x,
                    pilot=y,
                    pilot_id=refs[t % len(refs)][0],
                )
            )
        a, b = (grid >= NEAR).nonzero(as_tuple=True)
        ok = (a + start) < b
        a, b = a[ok], b[ok]
        for i, k, x in zip(a.tolist(), b.tolist(), grid[a, b].tolist(), strict=True):
            edges.append(dict(a=ids[start + i], b=ids[k], cosine=x))
    meta["peak_allocated_bytes"] = torch.cuda.max_memory_allocated() if v.is_cuda else None
    save(A / "v2_scores.jsonl", scores)
    save(A / "v2_edges.jsonl", edges)
    save(A / "encoder.json", [meta])
    print("E5", len(scores), len(edges))


def lexical(rows: list) -> None:
    vocab = {}

    def terms(s: str) -> set:
        return {vocab.setdefault(t, len(vocab)) for t in grams(s)}

    groups = [terms(s) for s in texts(rows)]
    refs = [(k, terms(s)) for k, s in references()]
    pairs = defaultdict(float)
    for i, j, x in exact_edges(groups, LEXICAL):
        pairs[i, j] = max(pairs[i, j], x)
    edges = [
        dict(a=rows[i]["group_id"], b=rows[j]["group_id"], jaccard=x, kind="pairs")
        for (i, j), x in sorted(pairs.items())
    ]
    for i, r in enumerate(rows):
        for k, ref in refs:
            x = max(jaccard(s, ref) for s in groups[i * 2 : i * 2 + 2])
            if x >= PILOT_LEXICAL:
                edges.append(dict(a=r["group_id"], b=k, jaccard=x, kind="pilot"))
    save(A / "v2_lexical.jsonl", edges)
    print("lexical", len(groups), len(edges))


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("mode", choices=["e5", "lexical", "qwen"])
    parser.add_argument("--repaired", action="store_true")
    args = parser.parse_args()
    if args.repaired:
        A = A / "merge1"
        rows = list(lines(A / "pool.jsonl"))
    else:
        rows = candidates()
    print("candidates", len(rows), flush=True)
    if args.mode == "e5":
        semantic(rows)
    elif args.mode == "lexical":
        lexical(rows)
    else:
        from scripts.data.check_long import tokenizer_check

        sizes, info = tokenizer_check(rows)
        save(
            A / "v2_lengths.jsonl",
            [dict(group_id=r["group_id"], **v) for r, v in zip(rows, sizes, strict=True)],
        )
        save(A / "qwen.json", [info])
        print(info)
