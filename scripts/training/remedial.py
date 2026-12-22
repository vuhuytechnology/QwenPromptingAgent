"""One isolated corrective QLoRA pass from E02's chosen adapter, new optimizer."""

import hashlib
import json
import platform
import subprocess
import time
from importlib.metadata import version
from pathlib import Path

import torch
import yaml
from scripts.evaluation.dp018 import TRAIN
from scripts.inference.e02_latency import epoch_ready, verified_adapter
from scripts.training.e02 import CONFIG, atomic, now, rate, snapshot

from domainprompt.training.batched import batch_loss, groups
from domainprompt.training.inputs import BASE, REV, ROOT, SYSTEM, check, sha, suffix, verify_split
from domainprompt.training.qlora import Examples, prepare_model, verify

PLAN = ROOT / "configs/training/e02_remedial.yaml"
DATA = ROOT / "data/interim/e02-remedial-v2"
OUT = ROOT / "experiments/E02_sft_qlora/E02_v2_20261222T113845+0700"


class Corrective(Examples):
    def __init__(self, part: str, manifest: dict, tok: object, system: str) -> None:
        check(part in ("train", "validation"), "Unapproved split")
        path = DATA / (part + ".jsonl")
        check(sha(path) == manifest["files"][path.name], "Split changed")
        ids = []
        self.offset = [0]
        self.left = []
        for line in path.read_bytes().splitlines():
            row = json.loads(line)
            check(
                row["split"] == part
                and row["domain"]
                in {"general", "cybersecurity", "software_engineering", "machine_learning"}
                and "<|" not in row["prompt"] + row["target"],
                "Bad row",
            )
            chat = [dict(role="system", content=system), dict(role="user", content=row["prompt"])]
            x = tok.apply_chat_template(chat, tokenize=True, add_generation_prompt=True)
            y = tok.apply_chat_template(
                chat + [dict(role="assistant", content=row["target"])],
                tokenize=True,
                add_generation_prompt=False,
            )
            target = suffix(x, y, tok.eos_token_id)
            check(
                tok.decode(target[:-1], clean_up_tokenization_spaces=False) == row["target"],
                "Label roundtrip",
            )
            self.left.append(len(x))
            ids.extend(x + target)
            self.offset.append(len(ids))
        self.tokens = torch.tensor(ids, dtype=torch.long, device="cuda")
        check(len(self) == manifest[part], "Row count")


def read(path: Path) -> dict:
    return json.loads(path.read_bytes())


def compute(model: object, data: Corrective, ids: list[int], cfg: dict) -> float:
    total = sum(data.target_size(i) for i in ids)
    loss = torch.zeros((), device="cuda")
    for subset in groups(data, ids, cfg["max_rows"], cfg["max_padded_tokens"]):
        loss += batch_loss(model, data, subset, total, cfg["head_chunk"])
    check(torch.isfinite(loss).item(), "Nonfinite loss")
    return loss.item()


def run() -> None:
    from peft import set_peft_model_state_dict
    from safetensors.torch import load_file
    from transformers import AutoTokenizer

    cfg = yaml.safe_load(PLAN.read_bytes())
    parent = yaml.safe_load(CONFIG.read_bytes())
    base = yaml.safe_load((ROOT / parent["base_plan"]).read_bytes())
    manifest = read(OUT / "data.json")
    check(
        manifest["code"] == sha(ROOT / "scripts/data/remedial.py")
        and manifest["scenarios"] == sha(OUT / "scenarios.json")
        and cfg["run_id"] == OUT.name
        and cfg["epochs"] == 1
        and cfg["seed"] == base["seed"]
        and epoch_ready(TRAIN),
        "Lineage mismatch",
    )
    verify_split()
    cache = verify(parent)
    adapter = verified_adapter(TRAIN)
    check(adapter.name == f"checkpoint-{cfg['parent_step']:05d}", "Unexpected parent")
    source = read(adapter / "checkpoint.json")
    for name in (
        "src/domainprompt/training/qlora.py",
        parent["base_plan"],
        "requirements/phase04-win-py311.lock",
    ):
        check(sha(ROOT / name) == source["signature"][name], "Training inputs changed")
    check(
        sha(ROOT / "src/domainprompt/training/batched.py") == source["signature"]["batched"],
        "Batch kernel drift",
    )
    folder = ROOT / "models/checkpoints" / OUT.name
    folder.mkdir(exist_ok=False)
    signature = {
        p.relative_to(ROOT).as_posix(): sha(p)
        for p in [
            PLAN,
            CONFIG,
            Path(__file__).resolve(),
            ROOT / "scripts/training/e02.py",
            adapter / "checkpoint.json",
            adapter / "adapter_model.safetensors",
            OUT / "data.json",
            OUT / "e5.json",
            OUT / "RUN.md",
            SYSTEM,
            ROOT / "src/domainprompt/training/batched.py",
            ROOT / "src/domainprompt/training/qlora.py",
            ROOT / "requirements/phase04-win-py311.lock",
        ]
    }
    tok = AutoTokenizer.from_pretrained(BASE, local_files_only=True, trust_remote_code=False)
    check(
        hashlib.sha256(tok.chat_template.encode()).hexdigest() == cache["template_sha256"],
        "Wrong tokenizer",
    )
    system = yaml.safe_load(SYSTEM.read_bytes())["system_prompt"]
    train = Corrective("train", manifest, tok, system)
    val = Corrective("validation", manifest, tok, system)
    model, params = prepare_model(base)
    state = load_file(adapter / "adapter_model.safetensors")
    loaded = set_peft_model_state_dict(model, state)
    check(
        not loaded.unexpected_keys
        and not any("lora_" in k for k in loaded.missing_keys)
        and sum(p.numel() for p in params) == 4358144,
        "Invalid transfer",
    )
    opt = torch.optim.AdamW(params, lr=cfg["learning_rate"], weight_decay=cfg["weight_decay"])
    b = cfg["effective_batch"]
    steps = len(train) // b
    check(steps * b == len(train) and steps % cfg["validation_every"] == 0, "Schedule")
    ids = torch.randperm(len(train), generator=torch.Generator().manual_seed(cfg["seed"])).tolist()
    info = dict(
        started=now(),
        run_id=OUT.name,
        signature=signature,
        model=REV,
        tokenizer=REV,
        parameters=sum(p.numel() for p in params),
        settings=cfg,
        quantization=base["quantization"],
        lora=base["lora"],
        steps=steps,
        train=len(train),
        validation=len(val),
        max_input=max(train.left),
        max_target=max(train.target_size(i) for i in ids),
        device=torch.cuda.get_device_name(0),
        torch=torch.__version__,
        cuda=torch.version.cuda,
        driver=subprocess.check_output(
            ["nvidia-smi", "--query-gpu=driver_version", "--format=csv,noheader"], text=True
        ).strip(),
        python=platform.python_version(),
        versions={k: version(k) for k in ("peft", "transformers", "bitsandbytes", "accelerate")},
    )
    atomic(OUT / "train-plan.json", info)
    best = float("inf")
    best_step = 0
    chosen = adapter
    with (OUT / "metrics.jsonl").open("x", encoding="utf8") as f:
        for step in range(steps + 1):
            record = dict(step=step, seen=step * b)
            if step:
                model.train()
                t = time.perf_counter()
                lr = rate(step, steps + 1, cfg["warmup_steps"], cfg["learning_rate"])
                opt.param_groups[0]["lr"] = lr
                opt.zero_grad(set_to_none=True)
                loss = compute(model, train, ids[(step - 1) * b : step * b], cfg)
                check(all(p.grad is not None for p in params), "Missing LoRA gradient")
                norm = torch.nn.utils.clip_grad_norm_(
                    params, cfg["max_grad_norm"], error_if_nonfinite=True
                ).item()
                check(norm > 0, "Zero gradient")
                opt.step()
                torch.cuda.synchronize()
                record.update(lr=lr, loss=loss, grad_norm=norm, seconds=time.perf_counter() - t)
            if step % cfg["validation_every"] == 0:
                model.eval()
                with torch.no_grad():
                    score = compute(model, val, list(range(len(val))), cfg)
                record["validation_loss"] = score
                if step:
                    snapshot(folder, model, opt, record, signature)
                if score < best:
                    best, best_step = score, step
                    if step:
                        chosen = folder / f"checkpoint-{step:05d}"
            record.update(
                at=now(),
                peak_mib=torch.cuda.max_memory_allocated() / 2**20,
                best=best,
                best_step=best_step,
            )
            f.write(json.dumps(record, allow_nan=False) + "\n")
            f.flush()
            atomic(OUT / "progress.json", record)
            print(step, record.get("validation_loss", ""), record["at"], flush=True)
    for name in ("adapter_model.safetensors", "adapter_config.json"):
        check(sha(chosen / name) == read(chosen / "checkpoint.json")["files"][name], "Export drift")
    atomic(
        OUT / "training.json",
        dict(
            status="completed",
            finished=now(),
            best_step=best_step,
            adapter=chosen.relative_to(ROOT).as_posix(),
            best=best,
            sha256=sha(chosen / "adapter_model.safetensors"),
        ),
    )


if __name__ == "__main__":
    try:
        run()
    except Exception as err:
        atomic(OUT / f"error-{time.time_ns()}.json", dict(at=now(), error=type(err).__name__))
        raise
