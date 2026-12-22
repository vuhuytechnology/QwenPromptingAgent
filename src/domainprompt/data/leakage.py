"""Read only prompts for duplicate detection. Never persist vectors or references."""

import csv
import hashlib
import json
from collections import Counter
from pathlib import Path

import numpy as np

from .phase2 import MARKETING, PII, ROOT, digest, normalized, read_config, require

E5 = ROOT / "models/embeddings/multilingual-e5-small"
DEV = ROOT / "experiments/E00_original_model/development.json"
SUMS = ROOT / "data/metadata/SHA256SUMS"


def inventory() -> list[dict]:
    sums = {line.split("  ", 1)[1]: line[:64] for line in SUMS.read_text().splitlines()}
    require(len(sums) == 17, "raw inventory")
    decisions = {
        "prompt_refinement": "unresolved_input_provenance",
        "openorca_vi": "pending_upstream_and_teacher_review",
        "vietnamese_alpaca": "license_review_required",
        "python_instructions": "license_review_required",
        "mbpp": "evaluation_reserve_only",
    }
    sources = read_config("datasets/sources.yaml")["sources"]
    checked = set()
    reports = []
    for source in sources:
        name = Path(source["path"]).name
        meta = json.loads((ROOT / f"data/metadata/{name}.json").read_bytes())
        require(
            meta["revision"] == source["revision"]
            and meta["repository_id"] == source["id"]
            and source["approved_for_training"] is False,
            "inventory policy",
        )
        for info in meta["files"]:
            path = source["path"] + "/" + info["file"]
            require(digest(ROOT / path) == info["sha256"] == sums[path], f"integrity {path}")
            checked.add(path)
        reports.append(
            dict(
                id=source["id"],
                revision=source["revision"],
                license=meta["license"],
                upstream={k: v["splits"] for k, v in meta["configs"].items()},
                reason=decisions[name],
                selected=0,
                reviewer=None,
            )
        )
    require(checked == sums.keys() and len(reports) == 5, "incomplete verification")
    return reports


def reference_prompts() -> tuple[list, dict]:
    import pyarrow.parquet as pq

    refs = [("E00-" + c["id"], "E00", c["prompt"]) for c in json.loads(DEV.read_bytes())["cases"]]
    ids = set()
    counts = Counter()
    for config, col in (("full", "text"), ("sanitized", "prompt")):
        for path in sorted((ROOT / "data/raw/mbpp" / config).glob("*.parquet")):
            table = pq.read_table(path, columns=["task_id", col])
            for task, prompt in zip(
                table["task_id"].to_pylist(), table[col].to_pylist(), strict=True
            ):
                ids.add(task)
                refs.append((f"MBPP-{task}", "MBPP", prompt))
                counts[config] += 1
    require(counts == {"full": 974, "sanitized": 427} and len(refs) == 1409, "reference counts")
    # Disposition of every logical input. No output fields enter the candidate or encoder.
    counters = Counter()
    seen = set()
    path = ROOT / "data/raw/prompt_refinement/prompt-refinement-dataset.csv"
    with path.open(encoding="utf-8-sig", newline="") as stream:
        reader = csv.DictReader(stream, strict=True)
        require(reader.fieldnames == ["input", "output"], "CSV columns")
        for i, row in enumerate(reader, 1):
            prompt = row["input"].strip()
            key = normalized(prompt)
            if not key:
                counters["empty_or_symbols"] += 1
            elif PII.search(prompt):
                counters["potential_pii_or_url"] += 1
            elif MARKETING.search(prompt):
                counters["potential_marketing"] += 1
            elif key in seen:
                counters["exact_repeat"] += 1
            else:
                seen.add(key)
                counters["audit_only"] += 1
                refs.append((f"PR-{i}", "PR", prompt))
    require(sum(counters.values()) == 1561, "CSV logical input count")
    return refs, dict(
        prompt_refinement=dict(counters), mbpp=dict(counts), mbpp_task_ids=len(ids), E00=8
    )


def check_encoder(revision: str) -> dict:
    meta = json.loads((ROOT / "models/metadata/e5.json").read_bytes())
    require(meta["sha"] == revision, "E5 revision")
    blobs = {b["rfilename"]: b for b in meta["siblings"]}
    checksums = {}
    for name in (
        "model.safetensors",
        "config.json",
        "tokenizer.json",
        "tokenizer_config.json",
        "special_tokens_map.json",
    ):
        path = E5 / name
        checksums[name] = digest(path)
        b = blobs[name]
        if "lfs" in b:
            require(checksums[name] == b["lfs"]["sha256"], f"E5 {name}")
        else:
            data = path.read_bytes()
            blob = hashlib.sha1(f"blob {len(data)}\0".encode() + data, usedforsecurity=False)
            require(blob.hexdigest() == b["blobId"], f"E5 {name}")
    return checksums


def embed(items: list, params: dict) -> tuple[np.ndarray, dict]:
    import torch
    from transformers import AutoModel, AutoTokenizer

    torch.manual_seed(params["seed"])
    torch.set_num_threads(params["cpu_threads"])
    tok = AutoTokenizer.from_pretrained(E5, local_files_only=True, trust_remote_code=False)
    model = (
        AutoModel.from_pretrained(
            E5, local_files_only=True, trust_remote_code=False, use_safetensors=True
        )
        .eval()
        .cpu()
    )
    # Prefix both sides with query for symmetric similarity, pool unpadded tokens.
    texts = ["query: " + item[2] for item in items]
    order = sorted(range(len(items)), key=lambda i: len(texts[i]))
    vectors = np.empty((len(order), model.config.hidden_size), dtype="float32")
    truncated = Counter()
    with torch.inference_mode():
        for start in range(0, len(order), 24):
            batch = order[start : start + 24]
            inputs = tok(
                [texts[i] for i in batch],
                padding=True,
                return_tensors="pt",
                truncation=True,
                max_length=512,
            )
            for pos, n in zip(batch, inputs.attention_mask.sum(1).tolist(), strict=True):
                if n == 512 and len(tok.encode(texts[pos], verbose=False)) > 512:
                    truncated[items[pos][1]] += 1
            hidden = model(**inputs).last_hidden_state
            mask = inputs.attention_mask.unsqueeze(-1)
            pooled = (hidden * mask).sum(1) / mask.sum(1)
            vectors[batch] = torch.nn.functional.normalize(pooled, dim=1).numpy()
    require(np.isfinite(vectors).all(), "invalid E5 vector")
    return vectors, dict(truncated)


def compare(texts: list, refs: list, vectors: np.ndarray, params: dict) -> dict:
    items = texts + refs
    strings = [normalized(item[2]) for item in items]
    grams = [{s[i : i + 3] for i in range(max(1, len(s) - 2))} for s in strings]
    sim = vectors[: len(texts)] @ vectors.T
    cutoff = params["cosine"] - params["margin"]
    maxima, flags, controls = {}, {}, []
    negatives, nearest = {}, {}
    counts = Counter()
    for i, (left, split, _) in enumerate(texts):
        for j in range(i + 1, len(items)):
            right, other, _ = items[j]
            cosine = float(sim[i, j])
            if left == right:
                require(other == split, f"{left} group leakage")
                if split == "train":
                    controls.append((cosine, left))
                continue
            require(strings[i] != strings[j], f"exact overlap {left} {right}")
            shared = len(grams[i] & grams[j])
            lexical = shared / (len(grams[i]) + len(grams[j]) - shared)
            bucket = other if j >= len(texts) else ("within" if split == other else "across")
            counts[bucket] += 1
            if split == other == "train" and i % 2 == 0 and j % 2 == 1:
                negatives[left, right] = cosine
            best = maxima.setdefault(bucket, {"cosine": -1.0, "jaccard": 0.0})
            best["cosine"] = max(best["cosine"], round(cosine, 6))
            best["jaccard"] = max(best["jaccard"], round(lexical, 6))
            if bucket == "across":
                for a, b in ((left, right), (right, left)):
                    if a not in nearest or cosine > nearest[a][0]:
                        nearest[a] = (cosine, b)
            if cosine >= cutoff or lexical >= params["lexical_jaccard"]:
                key = (left, right)
                if key not in flags or cosine > flags[key]["cosine"]:
                    flags[key] = dict(
                        left=left,
                        right=right,
                        bucket=bucket,
                        cosine=round(cosine, 6),
                        jaccard=round(lexical, 6),
                        reviewer=None,
                    )
    return dict(
        nearest_across={key: dict(other=b, cosine=round(c, 6)) for key, (c, b) in nearest.items()},
        comparisons=dict(counts),
        maximum=maxima,
        exact_matches=0,
        cross_split_group_ids=0,
        training_pairs=len(controls),
        train_pairs_above_threshold=sum(1 for c, _ in controls if c >= params["cosine"]),
        controls=[
            dict(group_id=g, cosine=round(c, 6)) for c, g in sorted(controls)[: params["controls"]]
        ],
        other_controls=[
            dict(left=k[0], right=k[1], cosine=round(c, 6))
            for k, c in sorted(negatives.items(), key=lambda p: -p[1])[: params["controls"]]
        ],
        review=sorted(flags.values(), key=lambda item: -item["cosine"]),
    )


def audit(texts: list, settings: dict) -> dict:
    params = settings["audit"]
    checksums = check_encoder(settings["encoder_revision"])
    refs, counts = reference_prompts()
    vectors, truncated = embed(texts + refs, params)
    result = compare(texts, refs, vectors, params)
    return dict(
        result,
        reference_counts=counts,
        truncated=truncated,
        screen=params,
        encoder_files=checksums,
        encoder_revision=settings["encoder_revision"],
    )
