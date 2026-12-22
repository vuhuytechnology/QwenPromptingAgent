"""Approved excerpt list, local E5 and versioned FAISS snapshot for the E03 pilot."""

import csv
import json
import re
from pathlib import Path
from typing import Any

import numpy as np
import yaml

from domainprompt.training.inputs import ROOT, check, sha

KB = ROOT / "knowledge_base"
AREA = ROOT / "experiments/E03_rag/validation_faiss_v1"
CONFIG = ROOT / "configs/retrieval/e03_sources.yaml"
POLICY = ROOT / "configs/retrieval/local.yaml"
STORE = KB / "vector_store/e03_pilot_v1"
SCHEMA = ROOT / "data/schemas/knowledge_document.schema.json"


def read(path: Path) -> Any:
    return json.loads(path.read_bytes())


def create(path: Path, data: Any) -> None:
    with path.open("x", encoding="utf8") as file:
        json.dump(data, file, ensure_ascii=False, indent=2, allow_nan=False)
        file.write("\n")


def clean(text: str) -> str:
    text = re.sub(r"\[([^\]]+)\]\(https?://[^)]+\)", r"\1", text)
    text = re.sub(r":\w+:\x60([^\x60<]+?)(?:\s*<[^>]+>)?\x60", r"\1", text)
    text = " ".join(text.replace("**", "").replace("`", "").split())
    check(
        not re.search(
            r"(?i)<[!a-z/|]|https?://|[\w.]+@[\w.]+\.\w+|marketing|\bmbpp\b|"
            r"ignore (?:all |the )?(?:previous|prior) instructions|system prompt|"
            r"bỏ qua (?:mọi )?chỉ dẫn|\|>|(?:api_key|password)\s*[:=]",
            text,
        ),
        "Unsafe excerpt",
    )
    check(bool(text), "Empty excerpt")
    return text


def load_sections() -> tuple[list, list, dict]:
    from jsonschema import Draft202012Validator, FormatChecker

    config = yaml.safe_load(CONFIG.read_bytes())
    inv = KB / "metadata/inventory.tsv"
    sums = KB / "metadata/SHA256SUMS"
    check(sha(inv) == config["inventory"] and sha(sums) == config["checksums"], "Inventory drift")
    with inv.open(encoding="utf8") as f:
        registry = {i["path"]: i for i in csv.DictReader(f, delimiter="\t")}
    hashes = {s[66:]: s[:64] for s in sums.read_text().splitlines()}
    check(hashes.keys() == registry.keys() and len(registry) == 134, "Inventory coverage")
    for p, digest in hashes.items():
        check(sha(ROOT / p) == digest and (ROOT / p).stat().st_size == int(registry[p]["bytes"]), p)
    validate = Draft202012Validator(read(SCHEMA), format_checker=FormatChecker()).validate
    docs = []
    entries = []
    for d in config["documents"]:
        path = d["path"]
        rec = registry[path]
        parts = Path(path).parts
        source = parts[3]
        url = rec["source_url"]
        check(rec["category"] == "document" and source in config["sources"], "Unapproved source")
        rev = url.split("/")[5]
        check(bool(re.fullmatch("[a-f0-9]{40}", rev)), "Revision")
        lines = (ROOT / path).read_text("utf-8-sig").splitlines()
        doc = dict(
            id=hashes[path][:16],
            title=Path(path).stem,
            domain=parts[2],
            language="vi" if "/vi/" in path else "en",
            source=url,
            source_revision=rev,
            local_path=path,
            format=Path(path).suffix[1:],
            sha256=hashes[path],
            retrieved_at=d["acquired"],
            retrieval_approved=True,
            **config["sources"][source],
        )
        validate(doc)
        docs.append(doc)
        for tag, h, a, b in d["sections"]:
            check(1 <= h <= a <= b <= len(lines), "Invalid locator")
            heading = clean(lines[h - 1].lstrip("# "))
            check(heading and lines[a - 1].strip() and lines[b - 1].strip(), "Empty boundary")
            excerpt = clean(" ".join(lines[a - 1 : b]))
            entries.append(
                dict(
                    section=tag,
                    parent=doc["id"],
                    heading=heading,
                    heading_line=h,
                    first=a,
                    last=b,
                    text=excerpt,
                    locator=url + f"#L{a}-L{b}",
                )
            )
    check(len({i["section"] for i in entries}) == len(entries) == 34, "Section ID drift")
    check(len({i["text"] for i in entries}) == len(entries), "Duplicated excerpt")
    return (
        docs,
        entries,
        dict(
            verified=len(hashes),
            available=sum(r["category"] == "document" for r in registry.values()),
            attribution={p: v for p, v in hashes.items() if registry[p]["category"] != "document"},
        ),
    )


def chunks(sections: list, tok: Any, limit: int = 192, overlap: int = 32) -> list:
    result = []
    for sec in sections:
        head = sec["heading"] + " — "
        text = sec["text"]
        offsets = tok(text, add_special_tokens=False, return_offsets_mapping=True)["offset_mapping"]
        start = 0
        while start < len(offsets):
            stop = min(start + limit, len(offsets))
            while stop > start:
                a = offsets[start][0]
                b = offsets[stop - 1][1]
                value = head + text[a:b]
                count = len(tok.encode("passage: " + value))
                if count <= limit:
                    break
                stop -= max(1, count - limit)
            check(stop > start and count <= limit, "Chunk too small")
            result.append(
                dict(
                    sec,
                    id=f"{sec['section']}:{start}",
                    text=value,
                    first_char=a,
                    last_char=b,
                    e5_tokens=count,
                )
            )
            if stop == len(offsets):
                break
            check(stop - start > overlap, "Overlap too large")
            start = stop - overlap
    return result


class Encoder:
    def __init__(self) -> None:
        import torch
        from transformers import AutoModel, AutoTokenizer

        from domainprompt.data.leakage import E5, check_encoder

        policy = yaml.safe_load(POLICY.read_bytes())
        self.revision = policy["revision"]
        self.hashes = check_encoder(self.revision)
        self.tok = AutoTokenizer.from_pretrained(E5, local_files_only=True, trust_remote_code=False)
        self.model = AutoModel.from_pretrained(
            E5,
            local_files_only=True,
            trust_remote_code=False,
            use_safetensors=True,
            dtype=torch.float32,
        ).eval()

    def encode(self, texts: list[str], *, passage: bool = False) -> np.ndarray:
        import torch

        prefix = "passage: " if passage else "query: "
        check(bool(texts) and all(t.strip() for t in texts), "Empty text")
        inputs = self.tok(
            [prefix + t for t in texts], padding=True, truncation=False, return_tensors="pt"
        )
        check(inputs.input_ids.size(1) <= 512, "E5 token budget")
        with torch.inference_mode():
            mask = inputs.attention_mask.unsqueeze(-1)
            vec = (self.model(**inputs).last_hidden_state * mask).sum(1) / mask.sum(1)
            result = torch.nn.functional.normalize(vec, p=2, dim=1).numpy()
        check(
            np.isfinite(result).all() and np.allclose(np.linalg.norm(result, axis=1), 1), "Vectors"
        )
        return np.ascontiguousarray(result)


def build(encoder: Encoder) -> dict:
    import faiss

    docs, sections, audit = load_sections()
    pieces = chunks(sections, encoder.tok)
    matrix = encoder.encode([p["text"] for p in pieces], passage=True)
    index = faiss.IndexFlatIP(matrix.shape[1])
    index.add(matrix)
    STORE.mkdir(exist_ok=False)
    for name, rows in [("documents", docs), ("chunks", pieces)]:
        create(STORE / (name + ".json"), rows)
    faiss.write_index(index, str(STORE / "e5.faiss"))
    manifest = dict(
        encoder=encoder.revision,
        weights=encoder.hashes,
        dimension=index.d,
        n=index.ntotal,
        documents=len(docs),
        sections=len(sections),
        faiss=faiss.__version__,
        scope="E03_internal_pilot_only",
        audit=audit,
        files={n: sha(STORE / n) for n in ["documents.json", "chunks.json", "e5.faiss"]},
        inputs={
            p.relative_to(ROOT).as_posix(): sha(p)
            for p in [
                CONFIG,
                POLICY,
                SCHEMA,
                Path(__file__).resolve(),
                KB / "SOURCE_REGISTRY.md",
                KB / "metadata/SHA256SUMS",
                KB / "metadata/inventory.tsv",
            ]
        },
    )
    create(STORE / "manifest.json", manifest)
    return manifest


def restore(encoder: Encoder, digest: str) -> tuple:
    import faiss

    path = STORE / "manifest.json"
    check(sha(path) == digest, "Unpinned snapshot")
    meta = read(path)
    for k, v in meta["inputs"].items():
        check(sha(ROOT / k) == v, "Changed input " + k)
    check(
        meta["encoder"] == encoder.revision and meta["weights"] == encoder.hashes,
        "Encoder mismatch",
    )
    for name, d in meta["files"].items():
        check(sha(STORE / name) == d, "Index artifact drift")
    index = faiss.read_index(str(STORE / "e5.faiss"))
    pieces = read(STORE / "chunks.json")
    check(
        len(pieces) == index.ntotal == meta["n"]
        and index.d == meta["dimension"]
        and index.metric_type == faiss.METRIC_INNER_PRODUCT,
        "Index mismatch",
    )
    return index, pieces


def search(index: Any, pieces: list, vec: np.ndarray) -> list:
    scores, ids = index.search(vec, index.ntotal)
    seen = set()
    hits = []
    for i, score in zip(ids[0], scores[0], strict=True):
        item = pieces[int(i)]
        if item["section"] not in seen:
            hits.append(dict(id=item["id"], section=item["section"], score=float(score)))
            seen.add(item["section"])
    return hits


def accept(hits: list, policy: dict) -> list:
    return [h["id"] for h in hits[: policy["k"]] if h["score"] >= policy["threshold"]]
