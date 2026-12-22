"""DP-011. Freeze bilingual groups for an internal E02 run. Never consume an existing test split."""

import hashlib
import json
import re
from collections import Counter, defaultdict
from pathlib import Path
from tempfile import TemporaryDirectory

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
SRC = ROOT / "data/processed/long-v2-qa1-applied"
OUT = ROOT / "data/splits/e02-long-v1"
SHA = "647eb4bc18ce41a97fddaec7cf145de3e5c2a5c30c3fb4db9bd620bfb4cf3fe0"
DATA = "ae8f4d6dd1c97b16bcad12dcc695db6eabbc91ff86ba85cdb3fc01d9455d2fb1"
SEED = 42
PARTS = ("train", "validation", "test")


def sha(path: Path) -> str:
    with path.open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def block(family: str) -> str:
    # The C3/M3 decks reuse one numbered setting across different decision types.
    return re.sub(r"^([CM]3)-[a-z]+-(\d+)$", r"\1-setting-\2", family)


def assign(groups: dict, seed: int) -> dict:
    """Greedy largest block first, minimize squared deviation in each stratum."""
    keys = sorted(groups)
    sizes = np.array([len(groups[k]) for k in keys])
    total = int(sizes.sum())
    n = round(total / 10)
    capacity = np.array([total - 2 * n, n, n])
    bins = []
    for key in keys:
        features = Counter()
        for r in groups[key]:
            features["all"] += 1
            features[r["action"]] += 1
            features[r["band"]] += 1
            features[(r["band"], r["action"])] += 1
            features[r["group_id"].split("-")[0]] += 1
        bins.append(features)
    cols = list(dict.fromkeys(name for row in bins for name in row))
    values = np.array([[b[k] for k in cols] for b in bins])
    want = np.outer(capacity / total, values.sum(0))
    weights = 1 / (want + 1)
    rng = np.random.default_rng(seed)
    best = None
    score = float("inf")
    for _ in range(12):
        split = {}
        remain = capacity.copy()
        gap = -want
        for i in np.lexsort((rng.random(len(keys)), -sizes)):
            step = values[i]
            costs = ((2 * gap + step) * step * weights).sum(axis=1)
            costs[remain < sizes[i]] = np.inf
            if not np.isfinite(costs).any():
                break
            pos = int(np.argmin(costs + rng.random(3) * 1e-10))
            split[keys[i]] = PARTS[pos]
            gap[pos] += step
            remain[pos] -= sizes[i]
        loss = float((gap**2 * weights).sum())
        if not remain.any() and loss < score:
            best, score = split, loss
    if best is None:
        raise ValueError("Cannot meet domain quotas without breaking a block")
    return best


def write(f: object, row: dict) -> None:
    f.write(json.dumps(row, ensure_ascii=False, sort_keys=True) + "\n")


def main() -> None:
    source = SRC / "candidate_pairs.jsonl"
    if OUT.exists() or sha(SRC / "manifest.json") != SHA or sha(source) != DATA:
        raise ValueError("Check frozen inputs and choose a fresh revision")
    grouped = defaultdict(lambda: defaultdict(list))
    seen = set()
    with source.open(encoding="utf8") as f:
        for line in f:
            r = json.loads(line)
            gid = r["group_id"]
            if (
                gid in seen
                or r["source"] not in ("original_synthetic", "dp25-e5-both-v1")
                or r["domain"]
                not in ("general", "software_engineering", "machine_learning", "cybersecurity")
                or r["action"] not in ("rewrite", "clarify")
                or not r["family_id"]
            ):
                raise ValueError("Unexpected metadata for " + gid)
            seen.add(gid)
            grouped[r["domain"]][block(r["family_id"])].append(r)
    if len(seen) != 14839 or len(grouped) != 4:
        raise ValueError("Unexpected input count")
    by_part = defaultdict(list)
    assigned = {}
    for i, domain in enumerate(sorted(grouped)):
        groups = grouped[domain]
        for name, part in assign(groups, SEED + i).items():
            if name in assigned:
                raise ValueError("Cross-domain block")
            assigned[name] = part
            by_part[part].extend(groups[name])
    OUT.parent.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(dir=OUT.parent) as temp:
        folder = Path(temp) / OUT.name
        folder.mkdir()
        counts = {}
        with (folder / "assignment.jsonl").open("x", encoding="utf8", newline="\n") as af:
            for part in PARTS:
                records = sorted(by_part[part], key=lambda r: r["group_id"])
                counts[part] = dict(
                    pairs=len(records),
                    samples=2 * len(records),
                    families=len({r["family_id"] for r in records}),
                    blocks=len({block(r["family_id"]) for r in records}),
                    **{k: Counter(r[k] for r in records) for k in ("domain", "action", "band")},
                )
                with (folder / (part + ".jsonl")).open("x", encoding="utf8", newline="\n") as f:
                    for r in records:
                        keys = {
                            k: r[k]
                            for k in (
                                "group_id",
                                "family_id",
                                "pattern_id",
                                "domain",
                                "action",
                                "band",
                            )
                        }
                        write(af, dict(**keys, block=block(r["family_id"]), split=part))
                        for lang in ("vi", "en"):
                            write(f, dict(**keys, lang=lang, split=part, **r[lang]))
        if [counts[k]["pairs"] for k in PARTS] != [11871, 1484, 1484]:
            raise ValueError("Quota drift")
        meta = dict(
            revision=OUT.name,
            seed=SEED,
            created="2026-12-22",
            parent=SRC.name,
            parent_manifest=SHA,
            parent_sha256=DATA,
            code_sha256=sha(Path(__file__)),
            permission=dict(
                date="2026-12-22",
                basis="project_owner_explicit_split_and_train",
                scope="E02_internal_only",
                train="sft",
                validation="monitor_loss_only",
                test="sealed",
                human_verified=False,
                official_evaluation=False,
                publication=False,
            ),
            files={p.name: sha(p) for p in folder.iterdir()},
            counts=counts,
        )
        with (folder / "manifest.json").open("x", encoding="utf8", newline="\n") as mf:
            write(mf, meta)
        folder.rename(OUT)
    print(counts)
    print("split", sha(OUT / "manifest.json"))


if __name__ == "__main__":
    main()
