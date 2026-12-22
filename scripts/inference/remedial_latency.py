"""Replay the existing latency protocol in isolation on the correction adapter."""

import hashlib
import json
import random
import time
from datetime import datetime
from pathlib import Path

import yaml
from scripts.evaluation.remedial import OUT, TRAIN
from scripts.inference.e02_latency import CONFIG, read, stamp, write

from domainprompt.inference import e02_eval, e02_runtime
from domainprompt.training.inputs import PIN, REV, ROOT, SYSTEM, check, sha, verify_split
from domainprompt.training.qlora import verify


def measure(folder: Path) -> None:
    import torch

    verify_split()
    baseline = TRAIN / "latency_epoch1/selected.json"
    for name, digest in read(baseline)["hashes"].items():
        check(sha(ROOT / name) == digest, f"Baseline file changed: {name}")
    meta = verify(yaml.safe_load((ROOT / "configs/training/e02_long_v1.yaml").read_bytes()))
    cfg = yaml.safe_load(CONFIG.read_bytes())
    cfg["run"] = "configs/training/e02_remedial.yaml"
    pilot = yaml.safe_load(SYSTEM.read_bytes())
    decoding = yaml.safe_load((ROOT / cfg["decoding"]).read_bytes())
    best = read(OUT / "training.json")
    adapter = ROOT / best["adapter"]
    check(best["status"] == "completed" and best["best_step"] == 36, "Unexpected selection")
    history = read(OUT / "v2/plan.json")
    check(history["adapter"] == best["adapter"], "Adapter mismatch")
    check(sha(adapter / "adapter_model.safetensors") == best["sha256"], "Weights changed")
    for name in ["adapter_config.json", "adapter_model.safetensors"]:
        check(sha(adapter / name) == read(adapter / "checkpoint.json")["files"][name], "Hash")
    files = [
        Path(__file__).resolve(),
        baseline,
        CONFIG,
        ROOT / cfg["run"],
        OUT / "training.json",
        OUT / "train-plan.json",
        OUT / "v2/plan.json",
        folder.parent / "RUN.md",
        adapter / "adapter_model.safetensors",
        adapter / "adapter_config.json",
    ]
    signature = {p.relative_to(ROOT).as_posix(): sha(p) for p in files}
    torch.manual_seed(cfg["seed"])
    started = stamp()
    start = time.perf_counter()
    tok, model = e02_runtime.load(adapter)
    check(
        hashlib.sha256(tok.chat_template.encode()).hexdigest() == meta["template_sha256"],
        "Template",
    )
    engine = e02_runtime.Engine(
        tok, model, pilot["system_prompt"], decoding, pilot["repetition_penalty"], cfg["buckets"]
    )
    torch.cuda.synchronize()
    info = dict(
        started=started,
        checkpoint=best["best_step"],
        config=cfg,
        hashes=signature,
        load_seconds=time.perf_counter() - start,
        setup_seconds={},
        device=torch.cuda.get_device_name(0),
        cuda=torch.version.cuda,
        torch=torch.__version__,
        precision="BF16 base + FP32 LoRA",
        revision=REV,
        tokenizer=REV,
        split=PIN,
    )
    write(folder / "environment.json", info)
    prompts = e02_eval.cases(meta, cfg["input_quantiles"])
    random.Random(cfg["seed"]).shuffle(prompts)
    modes = cfg["modes"]
    for mode in modes:
        start = time.perf_counter()
        engine.setup(mode)
        torch.cuda.synchronize()
        info["setup_seconds"][mode] = time.perf_counter() - start
        for p in prompts[: cfg["warmup_per_mode"]]:
            engine.request(p["text"], mode)
        torch.cuda.synchronize()
        print("Ready", mode, flush=True)
    rows = []
    with (folder / "requests.jsonl").open("x", encoding="utf8") as f:
        for repeat in range(cfg["repetitions"]):
            for i, p in enumerate(prompts):
                offset = i % len(modes)
                order = modes[offset:] + modes[:offset]
                for mode in order[::-1] if repeat % 2 else order:
                    torch.cuda.synchronize()
                    torch.cuda.reset_peak_memory_stats()
                    _, metrics = engine.request(p["text"], mode)
                    check(metrics["input_tokens"] == p["length"], "Input mismatch")
                    row = dict(
                        case=p["case"],
                        repeat=repeat,
                        at=stamp(),
                        peak_mib=torch.cuda.max_memory_allocated() / 2**20,
                        **metrics,
                    )
                    f.write(json.dumps(row, allow_nan=False) + "\n")
                    f.flush()
                    rows.append(row)
                print(len(rows), stamp(), flush=True)
    check(len(rows) == 48, "Missing requests")
    results = dict(info, finished=stamp(), **e02_eval.compare(rows, modes))
    write(folder / "results.json", results)
    e02_eval.write_report(folder, results)


if __name__ == "__main__":
    target = OUT / "latency" / datetime.now().astimezone().strftime("%Y%m%dT%H%M%S%z")
    target.mkdir(exist_ok=False)
    try:
        measure(target)
    except Exception as exc:
        write(target / "error.json", dict(at=stamp(), error=type(exc).__name__))
        raise
