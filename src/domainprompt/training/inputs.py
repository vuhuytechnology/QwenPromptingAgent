"""Locked bilingual E02 training inputs, without reading held-out content."""

import hashlib
import json
from collections import Counter
from pathlib import Path
from tempfile import TemporaryDirectory

import numpy as np
import yaml

ROOT = Path(__file__).resolve().parents[3]
BASE = ROOT / "models/base/Qwen2.5-1.5B-Instruct"
BASE_LOG = ROOT / "experiments/E00_original_model/E00_verify_20261220T102619757732+0700/log.json"
SPLIT = ROOT / "data/splits/e02-long-v1"
PIN = "d6fbebd36a19fc8d23e063bdaba6ca17ab8eb97a0f0537a70adb470d906ec9d8"
SYSTEM = ROOT / "configs/experiments/e00_pilot.yaml"
CACHE = ROOT / "data/interim/e02-long-v1"
REV = "989aa7980e4cf806f80c7fef2b1adb7bc71aa306"


def sha(path: Path) -> str:
    with path.open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def check(ok: bool, label: str) -> None:
    if not ok:
        raise ValueError(label)


def verify_split() -> dict:
    path = SPLIT / "manifest.json"
    check(sha(path) == PIN, "Unexpected split")
    m = json.loads(path.read_bytes())
    check(
        m["permission"]["scope"] == "E02_internal_only" and m["permission"]["test"] == "sealed",
        "Scope",
    )
    for filename in ("assignment.jsonl", "train.jsonl", "validation.jsonl"):
        check(sha(SPLIT / filename) == m["files"][filename], filename)
    index = {}
    owners = {}
    with (SPLIT / "assignment.jsonl").open(encoding="utf8") as f:
        for line in f:
            r = json.loads(line)
            g = r["group_id"]
            check(g not in index, "Repeated group")
            index[g] = r
            for k in ("block", "family_id"):
                check(owners.setdefault((k, r[k]), r["split"]) == r["split"], "Group leakage")
    check(len(index) == 14839, "Assignment coverage")
    return index


def suffix(prefix: list, full: list, eos: int) -> list:
    check(full[: len(prefix)] == prefix, "Chat prefix drift")
    rest = full[len(prefix) :]
    check(rest.count(eos) == 1, "Expected one EOS")
    result = rest[: rest.index(eos) + 1]
    check(0 < len(prefix) <= 768 and 1 < len(result) <= 256 and len(full) <= 1024, "Token budget")
    return result


def prepare(part: str, index: dict, tok: object, system: str, folder: Path) -> dict:
    check(part in {"train", "validation"}, "Sealed split")
    with (SPLIT / (part + ".jsonl")).open(encoding="utf8") as f:
        rows = [json.loads(s) for s in f]
    ids = []
    starts = [0]
    prefix = []
    seen = set()
    probes = {}
    actions = Counter()
    for start in range(0, len(rows), 128):
        batch = rows[start : start + 128]
        chats = []
        for r in batch:
            g = r["group_id"]
            lang = r["lang"]
            check(r["split"] == part and (g, lang) not in seen and lang in {"vi", "en"}, g)
            check(all(r[k] == v for k, v in index[g].items() if k != "block"), g)
            seen.add((g, lang))
            check(all(r[k].strip() and "<|" not in r[k] for k in ("prompt", "target")), g)
            chats.append(
                [{"role": "system", "content": system}, {"role": "user", "content": r["prompt"]}]
            )
        left = tok.apply_chat_template(
            chats, tokenize=True, add_generation_prompt=True, truncation=False
        )
        full = tok.apply_chat_template(
            [
                chat + [{"role": "assistant", "content": r["target"]}]
                for chat, r in zip(chats, batch, strict=True)
            ],
            tokenize=True,
            add_generation_prompt=False,
            truncation=False,
        )
        for x, y, r in zip(left, full, batch, strict=True):
            label = suffix(x, y, tok.eos_token_id)
            check(
                tok.decode(label[:-1], clean_up_tokenization_spaces=False) == r["target"],
                r["group_id"],
            )
            check(not tok.decode(y[len(x) + len(label) :]).strip(), "Unexpected EOS tail")
            ids.extend(x)
            ids.extend(label)
            starts.append(len(ids))
            prefix.append(len(x))
            key = r["lang"] + "_" + r["action"]
            actions[key] += 1
            for tag, size in ((key, len(x) + len(label)), ("longest_target", len(label))):
                if tag not in probes or size > probes[tag][0]:
                    probes[tag] = (size, len(prefix) - 1)
    check(len(seen) == 2 * sum(r["split"] == part for r in index.values()), "Missing translations")
    path = folder / (part + ".npz")
    np.savez(
        path,
        tokens=np.asarray(ids, dtype=np.int32),
        starts=np.asarray(starts, dtype=np.int64),
        prefix=np.asarray(prefix, dtype=np.int32),
    )
    return dict(
        rows=len(prefix),
        max_total=int(max(np.diff(starts))),
        max_input=max(prefix),
        max_target=int(max(np.diff(starts) - prefix)),
        target_tokens=len(ids) - sum(prefix),
        counts=actions,
        probes={k: v[1] for k, v in probes.items()},
        sha256=sha(path),
    )


def main() -> None:
    from transformers import AutoTokenizer

    check(not CACHE.exists(), "Keep existing cache")
    index = verify_split()
    system = yaml.safe_load(SYSTEM.read_bytes())["system_prompt"]
    log = json.loads(BASE_LOG.read_bytes())
    check(log["model"]["revision"] == REV, "Model revision")
    for filename, info in log["files"].items():
        check(sha(BASE / filename) == info["sha256"], filename)
    tok = AutoTokenizer.from_pretrained(BASE, trust_remote_code=False, local_files_only=True)
    template = hashlib.sha256(tok.chat_template.encode()).hexdigest()
    check(
        template == log["chat"]["template_sha256"] and tok.eos_token_id == 151645, "Qwen template"
    )
    meta = dict(
        split_sha256=PIN,
        system_sha256=sha(SYSTEM),
        template_sha256=template,
        revision=REV,
        model_sha256=sha(BASE_LOG),
        script_sha256=sha(Path(__file__)),
        eos=tok.eos_token_id,
    )
    CACHE.parent.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(dir=CACHE.parent) as temp:
        folder = Path(temp) / CACHE.name
        folder.mkdir()
        for part in ("train", "validation"):
            meta[part] = prepare(part, index, tok, system, folder)
            print(part, meta[part], flush=True)
        (folder / "manifest.json").write_text(
            json.dumps(meta, sort_keys=True, indent=2), encoding="utf8"
        )
        folder.rename(CACHE)
    print("ready", sha(CACHE / "manifest.json"))


if __name__ == "__main__":
    main()
