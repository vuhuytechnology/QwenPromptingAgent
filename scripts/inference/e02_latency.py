"""Benchmark a complete epoch, or run the selected local inference engine on stdin."""

import argparse
import json
import os
import random
import sys
import time
from datetime import datetime
from pathlib import Path

import psutil
import yaml

from domainprompt.inference import e02_eval
from domainprompt.training.inputs import CACHE, PIN, REV, ROOT, SYSTEM, check, sha, verify_split

CONFIG = ROOT / "configs/inference/e02_latency.yaml"


def read(path: Path) -> dict:
    return json.loads(path.read_bytes())


def stamp() -> str:
    return datetime.now().astimezone().isoformat(timespec="seconds")


def write(path: Path, record: dict) -> None:
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps(record, indent=2, allow_nan=False) + "\n", encoding="utf8")
    tmp.replace(path)


def epoch_ready(folder: Path) -> bool:
    state = read(folder / "progress.json")
    try:
        active = abs(psutil.Process(state["pid"]).create_time() - state["created"]) < 1
    except psutil.NoSuchProcess:
        active = False
    if active:
        return False
    check(
        state["status"] == "paused"
        and state["step"] == state["last_checkpoint"] == 1484
        and state["seen"] == 23742
        and (folder / "epoch1.md").exists(),
        "Epoch 1 did not finish normally",
    )
    return True


def verified_adapter(folder: Path) -> Path:
    best = read(folder / "best.json")
    state = read(folder / "progress.json")
    step = best["step"]
    check(
        step in (371, 742, 1113, 1484)
        and step == state["best_step"]
        and state["best"] == best["validation_loss"],
        "Unexpected selection",
    )
    adapter = ROOT / "models/checkpoints" / folder.name / f"checkpoint-{step:05d}"
    info = read(adapter / "checkpoint.json")
    check(
        info["signature"]["split"] == PIN
        and info["signature"]["cache"] == sha(CACHE / "manifest.json")
        and info["state"]["step"] == step
        and info["state"]["validation_loss"] == state["best"],
        "Wrong checkpoint",
    )
    for name in ("adapter_config.json", "adapter_model.safetensors"):
        check(sha(adapter / name) == info["files"][name], "Adapter mismatch")
    return adapter


def run(cfg: dict, folder: Path, out: Path, interactive: bool) -> None:
    import hashlib
    import platform
    import subprocess
    from importlib.metadata import version

    import torch

    from domainprompt.inference import e02_runtime
    from domainprompt.training.qlora import verify

    verify_split()
    train_plan = ROOT / "configs/training/e02_long_v1.yaml"
    meta = verify(yaml.safe_load(train_plan.read_bytes()))
    adapter = verified_adapter(folder)
    pilot = yaml.safe_load(SYSTEM.read_bytes())
    decoding = yaml.safe_load((ROOT / cfg["decoding"]).read_bytes())
    check(
        ROOT / cfg["pilot"] == SYSTEM
        and cfg["precision"] == pilot["precision"] == "bfloat16"
        and decoding["max_input_tokens"] == cfg["buckets"][-1] == 768
        and decoding["max_new_tokens"] == 256
        and decoding["total_token_budget"] == 1024
        and decoding["batch_size"] == decoding["num_beams"] == 1
        and not decoding["do_sample"]
        and decoding["add_generation_prompt"],
        "Decoding mismatch",
    )
    check(torch.cuda.is_available() and torch.cuda.is_bf16_supported(), "CUDA BF16 required")
    torch.manual_seed(cfg["seed"])
    files = [
        CONFIG,
        ROOT / cfg["decoding"],
        SYSTEM,
        train_plan,
        adapter / "adapter_model.safetensors",
        adapter / "adapter_config.json",
        adapter / "checkpoint.json",
        ROOT / cfg["run"],
        Path(__file__),
        Path(e02_runtime.__file__),
        Path(e02_eval.__file__),
        ROOT / "requirements/phase04-win-py311.lock",
    ]
    hashes = {p.resolve().relative_to(ROOT).as_posix(): sha(p) for p in files}
    start = time.perf_counter()
    tok, lm = e02_runtime.load(adapter)
    check(
        hashlib.sha256(tok.chat_template.encode()).hexdigest() == meta["template_sha256"],
        "Chat drift",
    )
    engine = e02_runtime.Engine(
        tok, lm, pilot["system_prompt"], decoding, pilot["repetition_penalty"], cfg["buckets"]
    )
    torch.cuda.synchronize()
    load_seconds = time.perf_counter() - start
    if interactive:
        selection = read(out / "selected.json")
        check(selection["hashes"] == hashes, "Rebenchmark changed runtime")
        mode = selection["mode"]
        engine.setup(mode)
        print(f"E02 {adapter.name} / {mode} · Ctrl+Z, Enter để thoát", file=sys.stderr)
        for line in sys.stdin:
            if line.strip():
                check("<|" not in line, "Special token in prompt")
                answer, metrics = engine.request(line.strip(), mode)
                print(answer, flush=True)
                print(
                    {k: metrics[k] for k in ("ttft_ms", "tpot_ms", "tps", "e2e_ms")},
                    file=sys.stderr,
                )
        return

    def status(stage: str, **fields: object) -> None:
        record = dict(at=stamp(), pid=os.getpid(), stage=stage, **fields)
        write(out / "progress.json", record)
        print(record, flush=True)

    run_info = dict(
        started=stamp(),
        checkpoint=read(folder / "best.json")["step"],
        hardware=platform.platform(),
        device=torch.cuda.get_device_name(0),
        cuda=torch.version.cuda,
        python=platform.python_version(),
        packages={p: version(p) for p in ["torch", "transformers", "peft", "accelerate"]},
        gpu=subprocess.check_output(
            [
                "nvidia-smi",
                "--query-gpu=driver_version,memory.total,temperature.gpu,power.limit",
                "--format=csv",
            ],
            text=True,
        ).strip(),
        revision=REV,
        tokenizer=REV,
        split=PIN,
        hashes=hashes,
        config=cfg,
        eos=engine.options.eos_token_id,
        load_seconds=load_seconds,
        precision="BF16 base + FP32 LoRA",
        setup_seconds={},
    )
    write(out / "environment.json", run_info)
    prompts = e02_eval.cases(meta, cfg["input_quantiles"])
    random.Random(cfg["seed"]).shuffle(prompts)
    modes = cfg["modes"]
    for mode in modes:
        status("setup", mode=mode)
        start = time.perf_counter()
        engine.setup(mode, lambda size: status("captured", size=size))
        torch.cuda.synchronize()
        run_info["setup_seconds"][mode] = time.perf_counter() - start
        for i in range(cfg["warmup_per_mode"]):
            status("warmup", mode=mode, index=i + 1)
            engine.request(prompts[i % len(prompts)]["text"], mode)
        torch.cuda.synchronize()
    rows = []
    target = len(prompts) * cfg["repetitions"] * len(modes)
    for repeat in range(cfg["repetitions"]):
        for i, item in enumerate(prompts):
            order = modes[i % len(modes) :] + modes[: i % len(modes)]
            if repeat % 2:
                order = order[::-1]
            for mode in order:
                torch.cuda.synchronize()
                torch.cuda.reset_peak_memory_stats()
                _, metrics = engine.request(item["text"], mode)
                check(metrics["input_tokens"] == item["length"], "Prompt template mismatch")
                row = dict(
                    case=item["case"],
                    repeat=repeat,
                    at=stamp(),
                    peak_mib=torch.cuda.max_memory_allocated() / 2**20,
                    **metrics,
                )
                with (out / "requests.jsonl").open("a", encoding="utf8") as f:
                    f.write(json.dumps(row, allow_nan=False) + "\n")
                rows.append(row)
                status("benchmark", mode=mode, done=len(rows), total=target)
    results = dict(run_info, finished=stamp(), **e02_eval.compare(rows, modes))
    write(out / "results.json", results)
    e02_eval.write_report(out, results)
    write(
        out.parent / "selected.json",
        dict(
            mode=results["selected"],
            hashes=hashes,
            attempt=out.name,
            step=run_info["checkpoint"],
            revision=REV,
        ),
    )
    status("completed", selected=results["selected"])


def main() -> None:
    parser = argparse.ArgumentParser()
    options = parser.add_mutually_exclusive_group()
    options.add_argument("--wait", action="store_true")
    options.add_argument("--interactive", action="store_true")
    args = parser.parse_args()
    cfg = yaml.safe_load(CONFIG.read_bytes())
    fast = yaml.safe_load((ROOT / cfg["run"]).read_bytes())
    folder = ROOT / "experiments/E02_sft_qlora" / fast["run_id"]
    out = folder / "latency_epoch1"
    if not args.interactive:
        out = out / datetime.now().astimezone().strftime("%Y%m%dT%H%M%S%z")
        out.mkdir(parents=True, exist_ok=False)
    try:
        if args.wait:
            write(out / "progress.json", dict(pid=os.getpid(), at=stamp(), stage="waiting_epoch1"))
            while not epoch_ready(folder):
                time.sleep(5)
        check(epoch_ready(folder), "Wait for training to exit")
        if not args.interactive:
            write(out / "progress.json", dict(pid=os.getpid(), at=stamp(), stage="loading"))
        run(cfg, folder, out, args.interactive)
    except Exception as exc:
        if not args.interactive:
            write(
                out / "progress.json",
                dict(pid=os.getpid(), at=stamp(), stage="failed", error=type(exc).__name__),
            )
        raise


if __name__ == "__main__":
    main()
