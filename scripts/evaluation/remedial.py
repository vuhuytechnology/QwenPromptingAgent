"""Generate development outputs for the internal E02 correction pilot."""

import argparse
import json
import random
from pathlib import Path

import yaml
from scripts.evaluation.dp018 import TRAIN, now, read
from scripts.inference import e01
from scripts.inference.e02_latency import verified_adapter, write

from domainprompt.inference.e02_runtime import load
from domainprompt.prompting.e01 import AREA, preflight
from domainprompt.training.inputs import REV, ROOT, SYSTEM, check, sha
from domainprompt.training.qlora import verify

OUT = ROOT / "experiments/E02_sft_qlora/E02_v2_20261222T113845+0700"
OLD = ROOT / "experiments/E02_sft_qlora/DP018_pilot_v1/20261222T113022+0700"


def suites() -> tuple:
    extra = read(OLD.parent / "development.json")
    original = read(AREA / "pilot_validation.json")["cases"] + extra["long"]
    fresh = read(OUT / "fresh.json")
    controls = extra["controls"]
    check(len(original) == 32 and len(fresh) == len(controls) == 16, "Unexpected cases")
    return original, fresh, controls


def run(mode: str, path: Path) -> None:
    import torch
    from transformers import GenerationConfig

    verify(yaml.safe_load((ROOT / "configs/training/e02_long_v1.yaml").read_bytes()))
    pilot = yaml.safe_load(SYSTEM.read_bytes())
    dev, fresh, controls = suites()
    adapter = verified_adapter(TRAIN)
    rows = fresh.copy()
    if mode == "v2":
        best = read(OUT / "training.json")
        check(best["status"] == "completed", "Incomplete SFT")
        adapter = ROOT / best["adapter"]
        check(sha(adapter / "adapter_model.safetensors") == best["sha256"], "Changed adapter")
        rows += dev + controls
    torch.manual_seed(42)
    tok, lm = load(adapter)
    opts = GenerationConfig(
        do_sample=False,
        num_beams=1,
        use_cache=True,
        pad_token_id=tok.pad_token_id,
        eos_token_id=lm.generation_config.eos_token_id,
        max_new_tokens=256,
        repetition_penalty=pilot["repetition_penalty"],
    )
    check(opts.repetition_penalty == 1.1, "Decoding changed")
    random.Random(42).shuffle(rows)
    chats = {}
    for item in rows:
        system = "You are a helpful assistant." if "answer" in item else pilot["system_prompt"]
        chat = [dict(role="system", content=system), dict(role="user", content=item["prompt"])]
        preflight(tok, chat, 768)
        chats[item["id"]] = chat
    check(len(chats) == len(rows), "Duplicate ID")
    write(
        path / "plan.json",
        dict(
            at=now(),
            model=REV,
            tokenizer=REV,
            precision=str(lm.dtype),
            adapter=adapter.relative_to(ROOT).as_posix(),
            seed=42,
            options=opts.to_diff_dict(),
            device=torch.cuda.get_device_name(0),
            torch=torch.__version__,
            cuda=torch.version.cuda,
            hash={
                p.relative_to(ROOT).as_posix(): sha(p)
                for p in [
                    Path(__file__).resolve(),
                    adapter / "adapter_model.safetensors",
                    OUT / "fresh.json",
                    SYSTEM,
                    AREA / "pilot_validation.json",
                    OLD.parent / "development.json",
                    OUT / "RUN.md",
                    ROOT / "scripts/inference/e01.py",
                    ROOT / "requirements/phase04-win-py311.lock",
                ]
            },
        ),
    )
    with (path / "outputs.jsonl").open("x", encoding="utf8") as f, torch.inference_mode():
        for i, (uid, chat) in enumerate(chats.items(), 1):
            response = e01.measure(torch, lm, tok, opts, chat, uid, 768)
            f.write(json.dumps(response, ensure_ascii=False) + "\n")
            f.flush()
            print(i, len(rows), now(), flush=True)
    write(
        path / "complete.json", dict(at=now(), count=len(rows), sha256=sha(path / "outputs.jsonl"))
    )


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("mode", choices=["v1", "v2"])
    mode = parser.parse_args().mode
    path = OUT / mode
    path.mkdir()
    try:
        run(mode, path)
    except Exception as exc:
        write(path / "failure.json", dict(at=now(), error=type(exc).__name__))
        raise


if __name__ == "__main__":
    main()
