"""Screen bilingual groups for review. All tensors and lexical postings stay in memory."""

from collections import Counter, defaultdict
from collections.abc import Iterator
from itertools import product
from math import ceil
from typing import Any

from .expansion import SEED
from .expansion_audit import E5, ENCODER, check_encoder
from .phase2 import normalized, require

NEAR = 0.97
LEXICAL = 0.85
PILOT_LIMIT = 0.885
PILOT_LEXICAL = 0.40


def grams(s: str) -> set[str]:
    value = normalized(s)
    return {value[k : k + 3] for k in range(max(len(value) - 2, 1))}


def jaccard(a: set, b: set) -> float:
    common = len(a & b)
    return common / (len(a) + len(b) - common)


def lexical_edges(items: list[set], limit: float) -> Iterator[tuple[int, int, float]]:
    """Jaccard prefix filter. Any match must share a term in the two rarest prefixes."""
    frequency = Counter(t for row in items for t in row)
    order = {t: i for i, t in enumerate(sorted(frequency, key=lambda s: (frequency[s], s)))}
    posting = defaultdict(list)
    for i, row in enumerate(items):
        prefix_len = len(row) - ceil(len(row) * limit) + 1
        possible = set()
        for term in sorted(row, key=order.get)[:prefix_len]:
            possible.update(posting[term])
            posting[term].append(i)
        for j in sorted(possible):
            size = len(items[j])
            if j // 2 == i // 2 or min(size, len(row)) < limit * max(size, len(row)):
                continue
            score = jaccard(row, items[j])
            if score >= limit:
                yield j // 2, i // 2, score


def encode(prompts: list[str], *, batch_size: int = 128) -> tuple[Any, dict]:
    import torch
    from transformers import AutoModel, AutoTokenizer

    require(batch_size > 0, "positive E5 batch size")
    torch.manual_seed(SEED)
    checksums = check_encoder(ENCODER)
    device = "cuda" if torch.cuda.is_available() else "cpu"
    tok = AutoTokenizer.from_pretrained(E5, local_files_only=True, trust_remote_code=False)
    model = (
        AutoModel.from_pretrained(
            E5,
            local_files_only=True,
            use_safetensors=True,
            trust_remote_code=False,
            dtype=torch.float32,
        )
        .to(device)
        .eval()
    )
    order = sorted(range(len(prompts)), key=lambda i: len(prompts[i]))
    vectors = torch.empty(len(order), model.config.hidden_size, device=device)
    longest = 0
    with torch.inference_mode():
        for start in range(0, len(order), batch_size):
            idx = order[start : start + batch_size]
            batch = tok(
                ["query: " + prompts[i] for i in idx],
                padding=True,
                return_tensors="pt",
                truncation=False,
            ).to(device)
            longest = max(longest, batch.input_ids.size(1))
            require(longest <= 512, "E5 input exceeds 512")
            mask = batch.attention_mask.unsqueeze(-1)
            hidden = model(**batch).last_hidden_state
            vectors[idx] = torch.nn.functional.normalize(
                (hidden * mask).sum(1) / mask.sum(1), dim=1
            )
        require(bool(torch.isfinite(vectors).all()), "nonfinite vectors")
    return vectors, dict(
        id=E5.name,
        revision=ENCODER,
        sha256=checksums,
        seed=SEED,
        device=torch.cuda.get_device_name() if device == "cuda" else device,
        dtype="float32",
        max_tokens=longest,
        batch=batch_size,
    )


def screen(
    vectors: Any, pairs: list[dict], refs: list[tuple], prompts: list[str]
) -> tuple[list, list]:
    """Compare all four language combinations. Suppress only translations in the same pair."""
    import torch

    n = len(pairs)
    require(len(vectors) == len(prompts) == 2 * n + len(refs), "shape")
    terms = [grams(s) for s in prompts]
    lexical = {}
    for a, b, score in lexical_edges(terms[: 2 * n], LEXICAL):
        lexical[a, b] = max(lexical.get((a, b), 0), score)
    results = []
    edges = []
    # Each unordered pair occurs exactly once, including pairs sharing a family.
    for start in range(0, n, 128):
        stop = min(n, start + 128)
        sim = vectors[2 * start : 2 * stop] @ vectors.T
        grid = sim[:, : 2 * n].reshape(stop - start, 2, n, 2)
        ids = torch.arange(stop - start, device=vectors.device)
        paired = grid[ids, 0, start + ids, 1].tolist()
        dev, dev_id = sim[:, 2 * n :].reshape(stop - start, -1).max(dim=1)
        dev, dev_id = dev.tolist(), dev_id.tolist()
        grid[ids, :, start + ids, :] = -2
        cross = torch.maximum(grid[:, 0, :, 1].amax(dim=1), grid[:, 1, :, 0].amax(dim=1)).tolist()
        scores = grid.amax(dim=(1, 3))
        top, nearest = scores.max(dim=1)
        top, nearest = top.tolist(), nearest.tolist()
        hot = (scores >= NEAR).triu(diagonal=start + 1).nonzero().tolist()
        conflicts = {(start + i, j) for i, j in hot}
        conflicts.update((a, b) for a, b in lexical if start <= a < stop)
        for i, p in enumerate(pairs[start:stop]):
            a = start + i
            lx, k = max(
                (jaccard(terms[2 * a + lang], terms[2 * n + k]), k)
                for lang, k in product(range(2), range(len(refs)))
            )
            results.append(
                dict(
                    group_id=p["group_id"],
                    peer=pairs[nearest[i]]["group_id"],
                    cosine=top[i],
                    translation=paired[i],
                    best_other_translation=cross[i],
                    pilot_cosine=dev[i],
                    pilot_id=refs[dev_id[i] % len(refs)][0],
                    pilot_jaccard=lx,
                    pilot_lex_id=refs[k][0],
                    pilot_flag=dev[i] >= PILOT_LIMIT or lx >= PILOT_LEXICAL,
                )
            )
        if conflicts:
            ab = sorted(conflicts)
            left = [a - start for a, b in ab]
            right = [b for a, b in ab]
            values = grid[left, :, right, :].reshape(-1, 4).tolist()
            for (a, b), four in zip(ab, values, strict=True):
                lx = max(
                    jaccard(terms[2 * a + i], terms[2 * b + j])
                    for i, j in product(range(2), repeat=2)
                )
                edges.append(
                    dict(
                        left=pairs[a]["group_id"],
                        right=pairs[b]["group_id"],
                        cosine=max(four),
                        jaccard=lx,
                        vi_vi=four[0],
                        vi_en=four[1],
                        en_vi=four[2],
                        en_en=four[3],
                    )
                )
    return results, edges


def components(ids: list[str], links: list[tuple[str, str]]) -> dict[str, str]:
    parents = {key: key for key in ids}

    def find(i: str) -> str:
        while parents[i] != i:
            parents[i] = parents[parents[i]]
            i = parents[i]
        return i

    for i, j in links:
        left, right = sorted([find(i), find(j)])
        parents[right] = left
    return {i: find(i) for i in ids}


def shortlist(pairs: dict, metrics: dict, edges: list[dict], blocked: set[str]) -> dict[str, str]:
    """Provisional representatives. Every deferred neighbor points directly to a retained ID."""
    graph = {g: {} for g in pairs if g not in blocked}
    for e in edges:
        a, b = e["left"], e["right"]
        if a in graph and b in graph:
            graph[a][b] = graph[b][a] = max(e["cosine"], e["jaccard"])
    deferred = {}
    for g in sorted(graph, key=lambda x: (len(graph[x]), -metrics[x]["translation"], x)):
        if g in deferred:
            continue
        for other, strength in graph[g].items():
            if other not in deferred or strength > graph[other][deferred[other]]:
                deferred[other] = g
    chosen = graph.keys() - deferred.keys()
    require(
        all(ref in chosen and ref in graph[g] for g, ref in deferred.items()),
        "missing representative",
    )
    require(all(not (graph[g].keys() & chosen) for g in chosen), "conflicting representatives")
    return deferred
