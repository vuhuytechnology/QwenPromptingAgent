"""E02. Internal Windows QLoRA, one example per microstep, no held-out evaluation."""

import argparse
import json
import math
import os
import platform
import shutil
import subprocess
import time
from datetime import datetime
from pathlib import Path
from tempfile import TemporaryDirectory

import psutil
import torch
import yaml

from domainprompt.training.inputs import CACHE, REV, ROOT, SPLIT, check, sha, verify_split
from domainprompt.training.qlora import Examples, loss, prepare_model, verify

CONFIG = ROOT / "configs/training/e02_long_v1.yaml"


def now() -> str:
    return datetime.now().astimezone().isoformat(timespec="seconds")


def atomic(path: Path, record: dict) -> None:
    tmp = path.with_suffix(".tmp")
    tmp.write_text(
        json.dumps(record, indent=2, sort_keys=True, allow_nan=False) + "\n", encoding="utf8"
    )
    for i in range(10):
        try:
            tmp.replace(path)
            return
        except PermissionError:
            if i == 9:
                raise
            time.sleep(0.1)


def rate(step: int, total: int, warm: int, peak: float) -> float:
    if step <= warm:
        return peak * step / warm
    return peak * (1 + math.cos(math.pi * (step - warm) / (total - warm))) / 2


def snapshot(folder: Path, model: object, opt: object, state: dict, signature: dict) -> None:
    with TemporaryDirectory(dir=folder) as tmp:
        path = Path(tmp) / f"checkpoint-{state['step']:05d}"
        model.save_pretrained(path, safe_serialization=True, save_embedding_layers=False)
        torch.save(
            dict(
                optimizer=opt.state_dict(),
                cpu=torch.get_rng_state(),
                gpu=torch.cuda.get_rng_state(),
            ),
            path / "state.pt",
        )
        this = dict(
            state=state,
            signature=signature,
            files={p.name: sha(p) for p in path.iterdir() if p.is_file()},
        )
        atomic(path / "checkpoint.json", this)
        path.rename(folder / path.name)


def restore(path: Path, model: object, opt: object, signature: dict) -> dict:
    from peft import set_peft_model_state_dict
    from safetensors.torch import load_file

    info = json.loads((path / "checkpoint.json").read_bytes())
    check(
        info["signature"] == signature
        and all(sha(path / k) == v for k, v in info["files"].items()),
        "Checkpoint drift",
    )
    result = set_peft_model_state_dict(model, load_file(path / "adapter_model.safetensors"))
    check(
        not result.unexpected_keys and not any("lora_" in k for k in result.missing_keys),
        "Adapter mismatch",
    )
    data = torch.load(path / "state.pt", map_location="cpu", weights_only=True)
    opt.load_state_dict(data["optimizer"])
    torch.set_rng_state(data["cpu"])
    torch.cuda.set_rng_state(data["gpu"])
    return info["state"]


class Run:
    def __init__(self, cfg: dict, resume: bool) -> None:
        self.cfg = cfg
        self.base = yaml.safe_load((ROOT / cfg["base_plan"]).read_bytes())
        self.out = ROOT / "experiments/E02_sft_qlora" / cfg["run_id"]
        self.folder = ROOT / "models/checkpoints" / cfg["run_id"]
        self.folder.mkdir(parents=True, exist_ok=True)
        self.progress = self.out / "progress.json"
        self.started = time.monotonic()
        self.resume = resume
        self.stamp = now()
        self.pid = os.getpid()
        if self.progress.exists():
            prev = json.loads(self.progress.read_bytes())
            check(resume and prev["status"] != "completed", "Run exists or completed")
            check(
                not (
                    psutil.pid_exists(prev["pid"])
                    and psutil.Process(prev["pid"]).create_time() == prev["created"]
                ),
                "Still running",
            )
        self.created = psutil.Process().create_time()
        self.state = dict(
            step=0,
            seen=0,
            best=None,
            best_step=None,
            stale=0,
            validation_loss=None,
            train_seconds=0.0,
            last_checkpoint=None,
            target_tokens=0,
        )
        self.total = 0

    def event(self, status: str, **extra: object) -> None:
        record = dict(
            run_id=self.cfg["run_id"],
            at=now(),
            status=status,
            attempt=self.stamp,
            pid=self.pid,
            created=self.created,
            planned_steps=self.total,
            elapsed_seconds=round(time.monotonic() - self.started, 2),
            **self.state,
            **extra,
        )
        with (self.out / "metrics.jsonl").open("a", encoding="utf8") as f:
            f.write(json.dumps(record, allow_nan=False) + "\n")
        atomic(self.progress, record)
        print(record["at"], status, self.state["step"], extra.get("loss", ""), flush=True)

    def run(self) -> None:
        self.event("preparing")
        verify_split()
        cfg = self.cfg
        base = self.base
        probe_path = self.out / "probe_1.json"
        probe = json.loads(probe_path.read_bytes())
        check(
            probe["status"] == "passed"
            and all(sha(ROOT / k) == v for k, v in probe["sha256"].items()),
            "Invalid NF4 probe",
        )
        meta = verify(cfg)
        train = Examples("train", meta)
        val = Examples("validation", meta)
        batch = base["gradient_accumulation_steps"]
        epoch_steps = math.ceil(len(train) / batch)
        self.total = epoch_steps * base["epochs"]
        warm = math.ceil(self.total * base["warmup_ratio"])
        every = epoch_steps // cfg["validation_per_epoch"]
        check(
            epoch_steps % every == 0
            and base["per_device_train_batch_size"] == 1
            and not base["packing"],
            "Schedule mismatch",
        )
        sig = {
            **probe["sha256"],
            "runner": sha(Path(__file__)),
            "probe": sha(probe_path),
            "split": sha(SPLIT / "manifest.json"),
            "cache": sha(CACHE / "manifest.json"),
        }
        hardware = dict(
            python=platform.python_version(),
            os=platform.platform(),
            cuda=torch.version.cuda,
            device=torch.cuda.get_device_name(0),
            torch=torch.__version__,
            driver=subprocess.check_output(
                ["nvidia-smi", "--query-gpu=driver_version", "--format=csv,noheader"], text=True
            ).strip(),
            power=subprocess.check_output(
                ["powercfg", "/GetActiveScheme"], text=True, errors="replace"
            ).strip(),
        )
        model, params = prepare_model(base)
        opt = torch.optim.AdamW(params, lr=base["learning_rate"], weight_decay=cfg["weight_decay"])
        check(sum(p.numel() for p in params) == probe["trainable_parameters"], "LoRA count changed")
        files = sorted(self.folder.glob("checkpoint-*/checkpoint.json"))
        if files:
            check(self.resume, "Checkpoints already exist")
            self.state = restore(files[-1].parent, model, opt, sig)
        elif self.resume:
            check(not (self.out / "best.json").exists(), "Missing checkpoint")
        info = dict(
            hardware=hardware,
            signature=sig,
            template=meta["template_sha256"],
            run_id=cfg["run_id"],
            base=REV,
            tokenizer=REV,
            quantization=base["quantization"],
            adapter=base["lora"],
            started=self.stamp,
            epochs=base["epochs"],
            seed=base["seed"],
            steps_per_epoch=epoch_steps,
            validation_every=every,
            total_steps=self.total,
            warmup=warm,
            train=len(train),
            validation=len(val),
            parameters=probe["trainable_parameters"],
            version=probe["version"],
        )
        atomic(self.out / f"attempt-{self.pid}.json", info)
        self.event("loaded")
        order = None
        for step in range(self.state["step"] + 1, self.total + 1):
            if self.state["stale"] >= cfg["early_stopping_patience"]:
                break
            t0 = time.monotonic()
            epoch, position = divmod(step - 1, epoch_steps)
            if order is None or not position:
                generator = torch.Generator().manual_seed(base["seed"] + epoch)
                order = torch.randperm(len(train), generator=generator).tolist()
            ids = order[position * batch : (position + 1) * batch]
            tokens = sum(train.target_size(i) for i in ids)
            lr = rate(step, self.total, warm, base["learning_rate"])
            opt.param_groups[0]["lr"] = lr
            opt.zero_grad(set_to_none=True)
            value = torch.zeros((), device="cuda")
            for i in ids:
                sample_loss = loss(model, train, i) / tokens
                sample_loss.backward()
                value += sample_loss.detach()
            norm = torch.nn.utils.clip_grad_norm_(
                params, cfg["max_grad_norm"], error_if_nonfinite=True
            )
            check(bool(torch.isfinite(value)) and norm.item() > 0, "Invalid update")
            opt.step()
            opt.zero_grad(set_to_none=True)
            torch.cuda.synchronize()
            dt = time.monotonic() - t0
            s = self.state
            s.update(
                step=step,
                epoch=epoch + 1,
                seen=s["seen"] + len(ids),
                train_seconds=s["train_seconds"] + dt,
                target_tokens=s["target_tokens"] + tokens,
                peak_mib=torch.cuda.max_memory_allocated() / 2**20,
                peak_reserved_mib=torch.cuda.max_memory_reserved() / 2**20,
            )
            self.event(
                "training",
                loss=value.item(),
                lr=lr,
                grad_norm=norm.item(),
                samples=len(ids),
                tokens=tokens,
                tokens_per_second=tokens / dt,
                seconds=dt,
            )
            evaluate = step % every == 0
            better = False
            if evaluate:
                v = self.validate(model, val)
                better = s["best"] is None or v < s["best"]
                s.update(validation_loss=v, stale=0 if better else s["stale"] + 1)
                if better:
                    s.update(best=v, best_step=step)
                self.event("validated")
            pause = (self.out / "pause.flag").is_file()
            if (
                step == cfg["first_checkpoint"]
                or step % cfg["checkpoint_steps"] == 0
                or evaluate
                or pause
            ):
                previous = s["last_checkpoint"]
                s["last_checkpoint"] = step
                try:
                    snapshot(self.folder, model, opt, s, sig)
                except Exception:
                    s["last_checkpoint"] = previous
                    raise
                self.event("saved")
            if better:
                atomic(self.out / "best.json", dict(step=step, validation_loss=s["best"]))
            if pause:
                self.event("paused")
                return
        step = self.state["best_step"]
        check(step is not None, "Missing validation")
        selected = self.folder / f"checkpoint-{step:05d}"
        final = ROOT / "models/adapters" / cfg["run_id"]
        final.mkdir(parents=True, exist_ok=True)
        manifest = json.loads((selected / "checkpoint.json").read_bytes())
        for name in ("adapter_config.json", "adapter_model.safetensors"):
            check(sha(selected / name) == manifest["files"][name], "Selected adapter drift")
            shutil.copyfile(selected / name, final / name)
            check(sha(final / name) == manifest["files"][name], "Export failed")
        self.event(
            "completed",
            reason="epochs" if self.state["step"] == self.total else "early_stop",
            adapter=final.relative_to(ROOT).as_posix(),
        )

    @torch.no_grad()
    def validate(self, model: object, val: Examples) -> float:
        model.eval()
        value = torch.zeros((), device="cuda", dtype=torch.float64)
        n = 0
        self.event("validating", validation_seen=0)
        for i in range(len(val)):
            value += loss(model, val, i)
            n += val.target_size(i)
            if (i + 1) % 256 == 0:
                self.event("validating", validation_seen=i + 1)
        model.train()
        score = value.item() / n
        check(math.isfinite(score), "Validation loss")
        return score


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--resume", action="store_true")
    args = parser.parse_args()
    run = Run(yaml.safe_load(CONFIG.read_bytes()), args.resume)
    try:
        run.run()
    except BaseException as exc:
        run.event("failed", error=type(exc).__name__)
        raise


if __name__ == "__main__":
    main()
