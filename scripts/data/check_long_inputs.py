"""Cover Prompt Refinement beyond E5's first window without persisting prompt text."""

import json
from pathlib import Path

from transformers import AutoTokenizer

from domainprompt.data.leakage import (
    E5,
    check_encoder,
    compare,
    embed,
    inventory,
    reference_prompts,
)
from domainprompt.data.phase2 import ROOT, digest, prepare, read_config, require


def main() -> None:
    settings = read_config("datasets/phase02.yaml")
    base = ROOT / "data/metadata/p2-rc1"
    manifest = json.loads((base / "manifest.json").read_bytes())
    require(inventory() == manifest["sources"], "inventory")
    check_encoder(settings["encoder_revision"])
    texts = prepare(settings)[1]
    refs, _ = reference_prompts()
    tokenizer = AutoTokenizer.from_pretrained(E5, local_files_only=True, trust_remote_code=False)
    long_ids = set()
    chunks = []
    for code, source, text in refs:
        if source != "PR" or len(tokenizer.encode("query: " + text, verbose=False)) <= 512:
            continue
        long_ids.add(code)
        spans = tokenizer(
            text, return_offsets_mapping=True, add_special_tokens=False, verbose=False
        )["offset_mapping"]
        # 384 tokens, advancing by 320 tokens. Slice the original string using character offsets.
        for start in range(0, len(spans), 320):
            end = min(start + 384, len(spans))
            chunk = text[spans[start][0] : spans[end - 1][1]]
            require(bool(chunk), f"empty window {code}")
            chunks.append((code, source, chunk))
            if end == len(spans):
                break
    screen = json.loads((base / "leakage.json").read_bytes())
    require(len(long_ids) == screen["truncated"]["PR"], "coverage")
    params = settings["audit"]
    vectors, truncated = embed(texts + chunks, params)
    require(not truncated, "window still too long")
    result = compare(texts, chunks, vectors, params)
    summary = dict(
        manifest_sha256=digest(base / "manifest.json"),
        script_sha256=digest(Path(__file__)),
        long_inputs=len(long_ids),
        windows=len(chunks),
        truncated=truncated,
        comparisons=result["comparisons"]["PR"],
        maximum=result["maximum"]["PR"],
        review=[pair for pair in result["review"] if pair["bucket"] == "PR"],
        tokens_per_window=384,
        step=320,
        exact_matches=result["exact_matches"],
    )
    target = ROOT / "reports/tables/phase02_windows.json"
    output = json.dumps(summary, indent=2, sort_keys=True) + "\n"
    if target.exists():
        require(target.read_text() == output, "window audit differs")
    else:
        with target.open("x", encoding="utf-8", newline="\n") as f:
            f.write(output)
    print("Window audit OK", len(long_ids), len(chunks), len(summary["review"]))


if __name__ == "__main__":
    main()
