"""Select review candidates under bilingual quotas. All vectors stay in memory."""

import json
import random
from collections import Counter, defaultdict
from pathlib import Path

from domainprompt.data.e5_review import NEAR, PILOT_LIMIT, encode
from domainprompt.data.expansion_audit import DEV, E5, PILOT
from domainprompt.data.long_cases import DOMAINS, LANGS, OLD, WORK, spec
from domainprompt.data.phase2 import digest, encoded, normalized, require

DEST = WORK / "codex"
STAGE = DEST / "drafts"
ORIGINAL = "150dc3dd0d61fb4112fda300dbf1d28cb8835790c991cbdb1d95dfad1a9e77e6"
REVIEW = "913e6523d1d1fa5737bfda9e182f421d06b5b79123b2f53c65bcf4345b420a07"


def lines(path: Path):
    with path.open(encoding="utf8") as stream:
        for line in stream:
            yield json.loads(line)


def save(path: Path, rows: list[dict]) -> None:
    require(not path.exists(), path.name + " already exists")
    temp = path.with_suffix(path.suffix + ".part")
    with temp.open("xb") as stream:
        for item in rows:
            stream.write(encoded(item))
    temp.rename(path)


def short_pool(config: dict) -> list:
    require(
        digest(OLD / "candidate.jsonl") == ORIGINAL
        and digest(OLD / "review.jsonl") == REVIEW
        and digest(OLD / "manifest.json") == config["original_manifest_sha256"],
        "parent hash",
    )
    labels = {r["id"]: r for r in lines(OLD / "candidate.jsonl")}
    pool = defaultdict(list)
    for r in lines(OLD / "review.jsonl"):
        if r["state"] != "representative" or r["qa"] != "clear":
            continue
        g = r["group_id"]
        item = dict(
            group_id=g,
            family_id=r["family_id"],
            pattern_id=r["pattern"],
            domain=r["domain"],
            action=r["action"],
            band="short",
            difficulty=r["difficulty"],
            source=OLD.name,
            human_verified=False,
        )
        for lang in LANGS:
            row = labels[g + "-" + lang]
            require(
                row["human_verified"] is False
                and row["domain"] == r["domain"]
                and row["clarification_required"] == (r["action"] == "clarify"),
                "parent label",
            )
            answer = row["optimized_prompt"] or row["clarification_questions"][0]
            item[lang] = dict(prompt=row["original_prompt"], target=answer)
        pool[r["domain"], r["action"]].append(item)
    require(sum(map(len, pool.values())) == 5828, "old count")
    out = []
    rng = random.Random(config["seed"])
    for domain, q in config["quotas"].items():
        qty = q["reuse"]
        rw = min(round(qty * 0.70), len(pool[domain, "rewrite"]))
        rw = max(qty - len(pool[domain, "clarify"]), rw)
        for act, k in (("rewrite", rw), ("clarify", qty - rw)):
            rows = pool[domain, act]
            rng.shuffle(rows)
            counts = Counter()
            # Interleave occurrences of each pattern after a seeded shuffle.
            priority = []
            for i, row in enumerate(rows):
                p = row["pattern_id"]
                priority.append((counts[p], i, row))
                counts[p] += 1
            out.extend(row for _, _, row in sorted(priority)[:k])
    require(len(out) == 4429, "short count")
    return out


def texts(rows: list) -> list[str]:
    return [r[lang]["prompt"] for r in rows for lang in LANGS]


def prepare(config: dict, old: list) -> tuple:
    from transformers import AutoTokenizer

    tok = AutoTokenizer.from_pretrained(E5, local_files_only=True, trust_remote_code=False)
    seen = {normalized(x) for x in texts(old)}
    pool = old.copy()
    bins = defaultdict(list)
    skipped = Counter()
    hashes = {}
    for code in "GS":
        for style in ["table", "text"]:
            path = STAGE / f"{code}-{style}-v2.jsonl"
            hashes[path.name] = digest(path)
            data = list(lines(path))
            for offset in range(0, len(data), 128):
                batch = data[offset : offset + 128]
                ids = tok(["query: " + x for x in texts(batch)], truncation=False, verbose=False)[
                    "input_ids"
                ]
                for j, r in enumerate(batch):
                    if max(map(len, ids[j * 2 : j * 2 + 2])) > 512:
                        skipped["e5_limit"] += 1
                        continue
                    raw = set(map(normalized, texts([r])))
                    if len(raw) != 2 or raw & seen:
                        skipped["duplicate"] += 1
                        continue
                    seen.update(raw)
                    bins[code, r["band"], r["action"], style].append(len(pool))
                    pool.append(r)
    return pool, bins, dict(skipped), hashes


def select(config: dict, pool: list, bins: dict, n_old: int) -> tuple:
    import torch

    refs = [
        (key + "-" + c["id"], c["prompt"])
        for key, file in (("E00", DEV), ("E01", PILOT))
        for c in json.loads(file.read_bytes())["cases"]
    ]
    v, meta = encode(texts(pool) + [p for _, p in refs], batch_size=24)
    n = len(pool)
    print("encoded", n, meta["max_tokens"], flush=True)
    device = v.device
    scores = torch.empty((n, n), device=device)
    pilot = torch.empty(n, device=device)
    ids = []
    for start in range(0, n, 128):
        end = min(n, start + 128)
        sim = v[2 * start : 2 * end] @ v.T
        scores[start:end] = sim[:, : 2 * n].reshape(end - start, 2, n, 2).amax((1, 3))
        top, key = sim[:, 2 * n :].reshape(end - start, -1).max(1)
        pilot[start:end] = top
        ids.extend([refs[i % len(refs)][0] for i in key.tolist()])
    translation = (v[: 2 * n : 2] * v[1 : 2 * n : 2]).sum(1).tolist()
    scores.fill_diagonal_(-2)
    chosen = list(range(n_old))
    nearest = scores[:n_old].amax(0)
    nearest = torch.maximum(nearest, torch.where(pilot >= PILOT_LIMIT, 1 + pilot, 0))
    allocated = Counter()
    for code in "GS":
        domain = DOMAINS[code]
        for band in config["bands"]:
            qty = config["quotas"][domain][band]
            rw = round(qty * 0.7)
            for act, k in (("rewrite", rw), ("clarify", qty - rw)):
                tables = bins[code, band, act, "table"]
                prose = bins[code, band, act, "text"]
                nt = max(k - len(tables), min(round(k * 0.22), len(prose)))
                require(len(tables) + len(prose) >= k, f"quota {domain} {band} {act}")
                for style, src, target in (("text", prose, nt), ("table", tables, k - nt)):
                    if not target:
                        continue
                    subset = torch.tensor(src, device=device)
                    for _ in range(target):
                        j = src[nearest[subset].argmin().item()]
                        chosen.append(j)
                        torch.maximum(nearest, scores[j], out=nearest)
                        nearest[j] = 5
                        allocated[style] += 1
    require(len(set(chosen)) == len(chosen) == 9750, "selection counts")
    index = torch.tensor(chosen, device=device)
    result = []
    serial = Counter()
    for j in chosen:
        row = pool[j]
        if j >= n_old:
            code = "G" if row["domain"] == DOMAINS["G"] else "S"
            serial[code] += 1
            row["group_id"] = f"LP1-{code}-{serial[code]:05d}"
        result.append(row)
    audit = []
    pilot = pilot.tolist()
    for start in range(0, len(chosen), 128):
        sims = scores[index[start : start + 128]][:, index]
        vals, neighbors = sims.max(1)
        for i, (x, k) in enumerate(zip(vals.tolist(), neighbors.tolist(), strict=True), start):
            j = chosen[i]
            audit.append(
                dict(
                    group_id=result[i]["group_id"],
                    nearest=result[k]["group_id"],
                    cosine=x,
                    translation=translation[j],
                    pilot_id=ids[j],
                    pilot=pilot[j],
                    near=x >= NEAR,
                    pilot_flag=pilot[j] >= PILOT_LIMIT,
                )
            )
    meta.update(
        pilot_rows=len(refs),
        dev_sha256=digest(DEV),
        pilot_sha256=digest(PILOT),
        peak_allocated_bytes=torch.cuda.max_memory_allocated() if device.type == "cuda" else None,
    )
    return result, audit, dict(allocated), meta


def main() -> None:
    config = spec()
    old = short_pool(config)
    pool, bins, skipped, hashes = prepare(config, old)
    print("pool", len(pool), "skips", skipped, "old", len(old), flush=True)
    rows, audit, allocated, meta = select(config, pool, bins, len(old))
    save(
        DEST / "short_selection.jsonl",
        [{k: v for k, v in r.items() if k not in LANGS} for r in old],
    )
    for domain in config["owners"]["codex"]:
        save(DEST / (domain + ".jsonl"), [r for r in rows[len(old) :] if r["domain"] == domain])
    save(DEST / "e5.jsonl", audit)
    save(
        DEST / "selection.json",
        [
            dict(
                e5=meta,
                allocated=allocated,
                pool=len(pool),
                skipped=skipped,
                inputs=hashes,
                parent_candidate=ORIGINAL,
                parent_review=REVIEW,
            )
        ],
    )
    print(len(rows), allocated, sum(x["near"] for x in audit), sum(x["pilot_flag"] for x in audit))


if __name__ == "__main__":
    main()
