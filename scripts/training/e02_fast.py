"""E02 continuation with CUDA batch tuning and verified parent checkpoint."""

import argparse
import gc
import json
import math
import platform
import shutil
import subprocess
import time
from pathlib import Path

import torch
import yaml
from scripts.training.e02 import CONFIG, Run, atomic, rate, restore, snapshot

from domainprompt.training import batched
from domainprompt.training.batched import batch_loss, groups
from domainprompt.training.inputs import CACHE, REV, ROOT, SPLIT, check, sha, verify_split
from domainprompt.training.qlora import Examples, loss, prepare_model, verify

FAST = ROOT / "configs/training/e02_fast.yaml"


def set_checkpointing(model: object, enabled: bool) -> None:
    if enabled != model.is_gradient_checkpointing:
        if enabled:
            model.gradient_checkpointing_enable(
                gradient_checkpointing_kwargs={"use_reentrant": False}
            )
        else:
            model.gradient_checkpointing_disable()
    check(enabled == model.is_gradient_checkpointing, "Checkpointing switch")


class FastRun(Run):
    def backward(
        self, model: object, train: Examples, ids: list[int], tokens: int, setting: list
    ) -> torch.Tensor:
        rows, budget, gc_enabled = setting
        set_checkpointing(model, gc_enabled)
        value = torch.zeros((), device="cuda")
        for batch_ids in groups(train, ids, rows, budget):
            value += batch_loss(model, train, batch_ids, tokens, self.chunk)
        return value

    def tune(self, model: object, train: Examples, ids: list[int], params: list) -> list:
        cpu, gpu = torch.get_rng_state(), torch.cuda.get_rng_state()
        model.eval()
        with torch.no_grad():
            pair = [min(ids, key=train.target_size), max(ids, key=train.target_size)]
            n = sum(train.target_size(i) for i in pair)
            ref = sum(loss(model, train, i) for i in pair).item() / n
            actual = batch_loss(model, train, pair, n, self.chunk).item()
            check(abs(ref - actual) < 0.01, "Completion loss drift")
        model.train()
        report = dict(reference=ref, batched=actual, step=self.state["step"] + 1, trials=[])
        tokens = sum(train.target_size(i) for i in ids)
        self.event("benchmarking", reference=ref, batched=actual)
        for setting in self.fast["candidates"]:
            trial = dict(setting=setting, sizes=[len(b) for b in groups(train, ids, *setting[:2])])
            torch.cuda.empty_cache()
            torch.cuda.reset_peak_memory_stats()
            try:
                times = []
                for _ in range(2):
                    torch.cuda.set_rng_state(gpu)
                    torch.cuda.synchronize()
                    start = time.monotonic()
                    value = self.backward(model, train, ids, tokens, setting)
                    check(all(p.grad is not None for p in params), "Missing gradient")
                    norm = torch.nn.utils.clip_grad_norm_(params, 1.0, error_if_nonfinite=True)
                    check(bool(torch.isfinite(value)) and norm.item() > 0, "Invalid benchmark")
                    model.zero_grad(set_to_none=True)
                    torch.cuda.synchronize()
                    times.append(time.monotonic() - start)
                peak = torch.cuda.max_memory_allocated() / 2**20
                trial.update(
                    seconds=times[-1],
                    warmup=times[0],
                    peak_mib=peak,
                    accepted=peak <= self.fast["max_peak_mib"],
                )
            except torch.cuda.OutOfMemoryError:
                trial.update(accepted=False, oom=True)
            model.zero_grad(set_to_none=True)
            gc.collect()
            report["trials"].append(trial)
            self.event("benchmarking", trial=trial)
            atomic(self.out / "benchmark.json", report)
        valid = [t for t in report["trials"] if t["accepted"]]
        check(bool(valid), "No viable microbatch")
        chosen = min(valid, key=lambda t: t["seconds"])["setting"]
        report["chosen"] = chosen
        atomic(self.out / "benchmark.json", report)
        torch.cuda.empty_cache()
        torch.cuda.reset_peak_memory_stats()
        torch.set_rng_state(cpu)
        torch.cuda.set_rng_state(gpu)
        return chosen

    def run(self) -> None:
        self.event("preparing")
        verify_split()
        cfg = self.cfg
        base = self.base
        self.fast = yaml.safe_load(FAST.read_bytes())
        self.chunk = self.fast["head_chunk"]
        parent = self.out.parent / self.fast["parent"]
        probe_path = parent / "probe_1.json"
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
            "runner": sha(Path(__file__).with_name("e02.py")),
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
        prior = json.loads((parent / "progress.json").read_bytes())
        check(
            prior["status"] == "paused"
            and prior["step"] == prior["last_checkpoint"]
            and prior["best"] is None,
            "Parent must be paused before first validation",
        )
        source = self.folder.parent / parent.name / f"checkpoint-{prior['step']:05d}"
        parent_sig = sig
        sig = dict(
            sig,
            fast_runner=sha(Path(__file__)),
            fast_config=sha(FAST),
            batched=sha(Path(batched.__file__)),
            source=sha(source / "checkpoint.json"),
        )
        train.tokens = train.tokens.to("cuda")
        val.tokens = val.tokens.to("cuda")
        files = sorted(self.folder.glob("checkpoint-*/checkpoint.json"))
        if files:
            check(self.resume, "Checkpoints already exist")
            self.state = restore(files[-1].parent, model, opt, sig)
        else:
            check(not (self.out / "best.json").exists(), "Missing checkpoint")
            self.state = restore(source, model, opt, parent_sig)
            check(self.state["step"] == prior["step"], "Parent step mismatch")
        check(not model.get_output_embeddings().weight.requires_grad, "Frozen projection required")
        first_update = self.state["step"] + 1
        info = dict(
            hardware=hardware,
            parent_checkpoint=source.relative_to(ROOT).as_posix(),
            settings=self.fast,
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
            epoch, position = divmod(step - 1, epoch_steps)
            if order is None or not position:
                generator = torch.Generator().manual_seed(base["seed"] + epoch)
                order = torch.randperm(len(train), generator=generator).tolist()
            ids = order[position * batch : (position + 1) * batch]
            tokens = sum(train.target_size(i) for i in ids)
            lr = rate(step, self.total, warm, base["learning_rate"])
            opt.param_groups[0]["lr"] = lr
            opt.zero_grad(set_to_none=True)
            if "microbatch" not in self.state:
                self.state["microbatch"] = self.tune(model, train, ids, params)
            t0 = time.monotonic()
            try:
                value = self.backward(model, train, ids, tokens, self.state["microbatch"])
            except torch.cuda.OutOfMemoryError:
                if self.state["microbatch"] == [1, 1024, True]:
                    raise
                self.state["microbatch"] = [1, 1024, True]
                self.event("memory_fallback", retry_step=step)
                value = None
            if value is None:
                opt.zero_grad(set_to_none=True)
                gc.collect()
                torch.cuda.empty_cache()
                value = self.backward(model, train, ids, tokens, self.state["microbatch"])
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
            if step == first_update or step % cfg["checkpoint_steps"] == 0 or evaluate or pause:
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
        seen = 0
        for ids in groups(val, range(len(val)), *self.fast["validation_batch"][:2]):
            value += batch_loss(model, val, ids, 1, self.chunk)
            n += sum(val.target_size(i) for i in ids)
            seen += len(ids)
            if seen % 256 < len(ids):
                torch.cuda.synchronize()
                self.event("validating", validation_seen=seen)
        model.train()
        score = value.item() / n
        check(math.isfinite(score), "Validation loss")
        return score


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--resume", action="store_true")
    args = parser.parse_args()
    cfg = yaml.safe_load(CONFIG.read_bytes())
    fast = yaml.safe_load(FAST.read_bytes())
    check(cfg["run_id"] == fast["parent"], "Wrong parent")
    cfg["run_id"] = fast["run_id"]
    run = FastRun(cfg, args.resume)
    try:
        run.run()
    except BaseException as exc:
        run.event("failed", error=type(exc).__name__)
        raise


if __name__ == "__main__":
    main()
