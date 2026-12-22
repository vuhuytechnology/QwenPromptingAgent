"""Construct the two assigned, review-only bilingual batches locally."""

import argparse
import random
import re
from collections import Counter

from domainprompt.data.expansion_audit import BASE
from domainprompt.data.long_cases import DOMAINS, LANGS, WORK, catalog, spec
from domainprompt.data.phase2 import MARKETING, PII, digest, encoded, normalized, require

STAGE = WORK / "codex" / "drafts"


def values(text: str) -> Counter:
    return Counter(re.findall(r"\d+", text.replace("p95", "latency")))


def eligible(p: dict) -> bool:
    for lang in LANGS:
        x, y = p[lang]["prompt"], p[lang]["target"]
        if any(PII.search(s) or MARKETING.search(s) or "<|" in s for s in (x, y)):
            return False
        if p["action"] == "rewrite":
            if values(x) != values(y) or normalized(x) == normalized(y):
                return False
        elif not y.endswith("?") or y.count("?") != 1:
            return False
    return True


def generate(code: str, style: str, tokenizer: object, config: dict) -> list:
    rng = random.Random(f"long-v1-{code}-{style}")
    index = {k: v for k, v in catalog().items() if v["code"] == code}
    from domainprompt.data.long_cases import draft as produce

    if style == "text":
        from domainprompt.data.long_text import text_case as produce

    prompts = set()
    targets = set()
    out = []
    for band, (lo, hi) in config["bands"].items():
        qty = config["quotas"][DOMAINS[code]][band]
        if not qty or (style == "text" and band == "short"):
            continue
        for action in ("rewrite", "clarify"):
            total = round(qty * 0.7)
            if action == "clarify":
                total = qty - total
            if not total:
                continue
            want = round(total * (0.42 if style == "text" else 1.12))
            if band == "short":
                want = total * 2
            accepted = 0
            tries = 0
            while accepted < want and tries < total * 14:
                batch = []
                for _ in range(min(256, max(32, 2 * (want - accepted)))):
                    k = rng.choice(list(index))
                    p = produce(index[k], k, band, action, rng)
                    if eligible(p):
                        batch.append(p)
                tries += max(1, len(batch))
                if not batch:
                    break
                texts = [
                    p[lng][kind] for p in batch for lng in LANGS for kind in ("prompt", "target")
                ]
                lens = [
                    len(row)
                    for row in tokenizer(
                        texts, add_special_tokens=False, truncation=False, verbose=False
                    )["input_ids"]
                ]
                for j, p in enumerate(batch):
                    a, b, c, d = lens[j * 4 : j * 4 + 4]
                    if not (lo <= min(a, c) and max(a, c) <= hi and max(b, d) <= 253):
                        continue
                    x = {normalized(p[lang]["prompt"]) for lang in LANGS}
                    y = {normalized(p[lang]["target"]) for lang in LANGS}
                    if len(x) < 2 or len(y) < 2 or prompts & x or targets & y:
                        continue
                    prompts.update(x)
                    targets.update(y)
                    out.append(p)
                    accepted += 1
                    if accepted == want:
                        break
            print(code, style, band, action, accepted, want, tries, flush=True)
    return out


def main() -> None:
    from transformers import AutoTokenizer

    parser = argparse.ArgumentParser()
    parser.add_argument("style", choices=["table", "text"])
    parser.add_argument("--tag", default="v1")
    args = parser.parse_args()
    require(bool(re.fullmatch(r"v\d+", args.tag)), "bad revision")
    config = spec()
    require(digest(BASE / "tokenizer.json") == config["tokenizer_sha256"], "tokenizer")
    tok = AutoTokenizer.from_pretrained(BASE, local_files_only=True, trust_remote_code=False)
    STAGE.mkdir(parents=True, exist_ok=True)
    for code in "GS":
        path = STAGE / f"{code}-{args.style}-{args.tag}.jsonl"
        require(not path.exists(), "already generated " + path.name)
        data = generate(code, args.style, tok, config)
        with path.open("xb") as stream:
            for row in data:
                stream.write(encoded(row))


if __name__ == "__main__":
    main()
