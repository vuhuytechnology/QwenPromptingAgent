"""Targeted QLoRA pilot continuing from E02-v1 checkpoint-01484 with stratified replay."""

import hashlib
import json
import platform
import subprocess
import time
from datetime import datetime
from importlib.metadata import version
from pathlib import Path

import torch
import yaml
from scripts.inference.e02_latency import verified_adapter
from scripts.training.e02 import CONFIG, atomic, now, rate, snapshot

from domainprompt.training.batched import batch_loss, groups
from domainprompt.training.inputs import BASE, REV, ROOT, SYSTEM, check, sha, suffix, verify_split
from domainprompt.training.qlora import Examples, completion_loss, prepare_model, verify

STUDY = ROOT / "experiments/E02_sft_qlora/implicit_sft_pilot_v1"
DATA_DIR = STUDY / "data"
DATA_MANIFEST = STUDY / "data_manifest.json"
TRAIN_ROOT = ROOT / "experiments/E02_sft_qlora/E02_fast_20261222T093756+0700"

HYPER = dict(
    seed=42,
    epochs=1,
    effective_batch=8,
    max_rows=4,
    max_padded_tokens=2560,
    head_chunk=256,
    learning_rate=5e-5,
    warmup_steps=8,
    weight_decay=0.0,
    max_grad_norm=1.0,
    validation_every=16,
    replay_guardrail_delta=0.03,
)


class PilotDataset(Examples):
    def __init__(self, jsonl_path: Path, expected_sha: str, tok: object, system: str) -> None:
        check(sha(jsonl_path) == expected_sha, f"Split drift: {jsonl_path.name}")
        ids: list[int] = []
        self.offset = [0]
        self.left: list[int] = []
        for line in jsonl_path.read_text("utf-8").splitlines():
            if not line.strip():
                continue
            row = json.loads(line)
            check("<|" not in row["prompt"] and "<|" not in row["target"], "Chat marker")
            chat = [dict(role="system", content=system), dict(role="user", content=row["prompt"])]
            x = tok.apply_chat_template(chat, tokenize=True, add_generation_prompt=True)
            y = tok.apply_chat_template(
                chat + [dict(role="assistant", content=row["target"])],
                tokenize=True,
                add_generation_prompt=False,
            )
            lbl = suffix(x, y, tok.eos_token_id)
            check(
                tok.decode(lbl[:-1], clean_up_tokenization_spaces=False) == row["target"],
                f"Label roundtrip failed: {row['id']}",
            )
            self.left.append(len(x))
            ids.extend(x + lbl)
            self.offset.append(len(ids))
        self.tokens = torch.tensor(ids, dtype=torch.long, device="cuda")


def eval_loss(model: object, data: PilotDataset, indices: list[int]) -> float:
    total = sum(data.target_size(i) for i in indices)
    acc = torch.zeros((), device="cuda")
    for subset in groups(data, indices, HYPER["max_rows"], HYPER["max_padded_tokens"]):
        acc += batch_loss(model, data, subset, total, HYPER["head_chunk"])
    check(bool(torch.isfinite(acc).item()), "Nonfinite loss")
    return float(acc.item())


def run() -> Path:
    from peft import set_peft_model_state_dict
    from safetensors.torch import load_file
    from transformers import AutoTokenizer

    ts = datetime.now().astimezone().strftime("%Y%m%dT%H%M%S%z")
    out_dir = STUDY / f"train_{ts}"
    out_dir.mkdir(parents=True, exist_ok=False)
    ckpt_root = ROOT / "models/checkpoints" / f"implicit_sft_pilot_v1_{ts}"
    ckpt_root.mkdir(parents=True, exist_ok=False)
    print(f"Train run dir: {out_dir}", flush=True)
    print(f"Checkpoint root: {ckpt_root}", flush=True)

    try:
        parent_cfg = yaml.safe_load(CONFIG.read_bytes())
        base_cfg = yaml.safe_load((ROOT / parent_cfg["base_plan"]).read_bytes())
        verify_split()
        cache = verify(parent_cfg)
        adapter = verified_adapter(TRAIN_ROOT)
        check(adapter.name == "checkpoint-01484", f"Unexpected parent adapter: {adapter.name}")

        dm = json.loads(DATA_MANIFEST.read_text("utf-8"))
        for rel, expected in dm["files"].items():
            check(sha(ROOT / rel) == expected, f"Data hash mismatch: {rel}")

        tok = AutoTokenizer.from_pretrained(BASE, local_files_only=True, trust_remote_code=False)
        check(
            hashlib.sha256(tok.chat_template.encode()).hexdigest() == cache["template_sha256"],
            "Chat template drift",
        )
        system = yaml.safe_load(SYSTEM.read_bytes())["system_prompt"]

        train_ds = PilotDataset(
            DATA_DIR / "train_mixed.jsonl",
            dm["files"]["experiments/E02_sft_qlora/implicit_sft_pilot_v1/data/train_mixed.jsonl"],
            tok,
            system,
        )
        val_new_ds = PilotDataset(
            DATA_DIR / "new_val.jsonl",
            dm["files"]["experiments/E02_sft_qlora/implicit_sft_pilot_v1/data/new_val.jsonl"],
            tok,
            system,
        )
        val_rep_ds = PilotDataset(
            DATA_DIR / "replay_val.jsonl",
            dm["files"]["experiments/E02_sft_qlora/implicit_sft_pilot_v1/data/replay_val.jsonl"],
            tok,
            system,
        )
        check(len(train_ds) == 640 and len(val_new_ds) == 64 and len(val_rep_ds) == 64, "Sizes")

        model, params = prepare_model(base_cfg)
        state = load_file(adapter / "adapter_model.safetensors")
        loaded = set_peft_model_state_dict(model, state)
        check(
            not loaded.unexpected_keys
            and not any("lora_" in k for k in loaded.missing_keys)
            and sum(p.numel() for p in params) == 4358144,
            "Invalid LoRA transfer from E02-v1",
        )
        initial_params = [p.detach().float().clone() for p in params]

        # Pre-training completion-only mask verification on sample 0
        model.eval()
        with torch.no_grad(), torch.autocast("cuda", dtype=torch.bfloat16):
            s0 = train_ds.sample(0)
            c0 = train_ds.target_size(0)
            ref_l = float((completion_loss(model, s0, c0) / c0).item())
            bat_l = eval_loss(model, train_ds, [0])
        mask_diff = abs(ref_l - bat_l)
        check(mask_diff <= 5e-3, f"Mask loss mismatch: ref={ref_l} bat={bat_l}")
        print(
            f"Mask check OK: ref={ref_l:.6f} bat={bat_l:.6f} diff={mask_diff:.6f} eos_ok=True",
            flush=True,
        )

        opt = torch.optim.AdamW(
            params, lr=HYPER["learning_rate"], weight_decay=HYPER["weight_decay"]
        )
        b = HYPER["effective_batch"]
        steps = len(train_ds) // b
        check(steps == 80 and steps * b == len(train_ds), f"Expected 80 steps, got {steps}")
        order = torch.randperm(
            len(train_ds), generator=torch.Generator().manual_seed(HYPER["seed"])
        ).tolist()

        signature = {
            p.resolve().relative_to(ROOT).as_posix(): sha(p)
            for p in (
                DATA_MANIFEST,
                STUDY / "RUN.md",
                Path(__file__).resolve(),
                SYSTEM,
                adapter / "adapter_model.safetensors",
                ROOT / "src/domainprompt/training/qlora.py",
                ROOT / "src/domainprompt/training/batched.py",
            )
        }
        atomic(
            out_dir / "train-plan.json",
            dict(
                started=now(),
                run_id=out_dir.name,
                checkpoint_root=ckpt_root.relative_to(ROOT).as_posix(),
                parent_adapter=adapter.relative_to(ROOT).as_posix(),
                parent_adapter_sha256=sha(adapter / "adapter_model.safetensors"),
                model=REV,
                hyper=HYPER,
                counts=dm["counts"],
                target_tokens=dm["target_tokens"],
                mask_check=dict(ref_loss=ref_l, batch_loss=bat_l, abs_diff=mask_diff),
                device=torch.cuda.get_device_name(0),
                torch=torch.__version__,
                driver=subprocess.check_output(
                    ["nvidia-smi", "--query-gpu=driver_version", "--format=csv,noheader"],
                    text=True,
                ).strip(),
                python=platform.python_version(),
                versions={k: version(k) for k in ("peft", "transformers", "bitsandbytes")},
                signature=signature,
            ),
        )

        val_new_idx = list(range(len(val_new_ds)))
        val_rep_idx = list(range(len(val_rep_ds)))
        step0_rep = None
        candidates: list[dict] = []
        t_start = time.perf_counter()

        with (out_dir / "metrics.jsonl").open("x", encoding="utf-8") as fh:
            for step in range(steps + 1):
                rec: dict = dict(step=step, seen=step * b)
                if step:
                    model.train()
                    t_step = time.perf_counter()
                    lr = rate(step, steps + 1, HYPER["warmup_steps"], HYPER["learning_rate"])
                    opt.param_groups[0]["lr"] = lr
                    opt.zero_grad(set_to_none=True)
                    batch_ids = order[(step - 1) * b : step * b]
                    loss_val = eval_loss(model, train_ds, batch_ids)
                    check(all(p.grad is not None for p in params), "Missing LoRA grad")
                    check(
                        all(p.grad is None for p in model.parameters() if not p.requires_grad),
                        "Base param got grad",
                    )
                    gnorm = float(
                        torch.nn.utils.clip_grad_norm_(
                            params, HYPER["max_grad_norm"], error_if_nonfinite=True
                        ).item()
                    )
                    check(gnorm > 0, "Zero gradient norm")
                    opt.step()
                    torch.cuda.synchronize()
                    rec.update(
                        lr=lr,
                        loss=loss_val,
                        grad_norm=gnorm,
                        seconds=time.perf_counter() - t_step,
                    )

                if step % HYPER["validation_every"] == 0:
                    model.eval()
                    with torch.no_grad():
                        vn = eval_loss(model, val_new_ds, val_new_idx)
                        vr = eval_loss(model, val_rep_ds, val_rep_idx)
                    vc = 0.5 * vn + 0.5 * vr
                    if step == 0:
                        step0_rep = vr
                    rec.update(val_new_loss=vn, val_replay_loss=vr, val_combined_loss=vc)
                    if step > 0:
                        snapshot(ckpt_root, model, opt, rec, signature)
                        ckpt_dir = ckpt_root / f"checkpoint-{step:05d}"
                        within_guard = vr <= step0_rep + HYPER["replay_guardrail_delta"]
                        candidates.append(
                            dict(
                                step=step,
                                val_new_loss=vn,
                                val_replay_loss=vr,
                                val_combined_loss=vc,
                                within_guardrail=within_guard,
                                path=ckpt_dir.relative_to(ROOT).as_posix(),
                                sha256=sha(ckpt_dir / "adapter_model.safetensors"),
                            )
                        )
                    print(
                        f"[step {step:02d}/{steps}] val_new={vn:.5f} val_rep={vr:.5f} "
                        f"comb={vc:.5f}",
                        flush=True,
                    )
                elif step % 8 == 0:
                    elapsed = time.perf_counter() - t_start
                    eta = elapsed * (steps - step) / step
                    print(
                        f"[step {step:02d}/{steps}] loss={rec['loss']:.4f} "
                        f"gnorm={rec['grad_norm']:.3f} elapsed={elapsed:.1f}s ETA={eta:.1f}s",
                        flush=True,
                    )

                rec.update(at=now(), peak_mib=torch.cuda.max_memory_allocated() / 2**20)
                fh.write(json.dumps(rec, allow_nan=False) + "\n")
                fh.flush()
                atomic(out_dir / "progress.json", rec)

        # Verify weight change vs parent E02-v1
        deltas = [(p.detach().float() - p0) for p, p0 in zip(params, initial_params, strict=True)]
        max_abs = max(float(d.abs().max().item()) for d in deltas)
        l2_delta = float(torch.sqrt(sum((d * d).sum() for d in deltas)).item())
        check(max_abs > 0 and l2_delta > 0, "Adapter weights did not change!")

        valid_cands = [c for c in candidates if c["within_guardrail"]]
        guardrail_fallback = False
        if valid_cands:
            chosen = min(valid_cands, key=lambda c: c["val_combined_loss"])
        else:
            guardrail_fallback = True
            chosen = min(candidates, key=lambda c: c["val_combined_loss"])
        check(chosen["sha256"] != sha(adapter / "adapter_model.safetensors"), "Identical SHA")

        summary = dict(
            status="completed",
            finished=now(),
            duration_s=time.perf_counter() - t_start,
            peak_mib=torch.cuda.max_memory_allocated() / 2**20,
            step0_val_replay_loss=step0_rep,
            max_abs_weight_delta=max_abs,
            l2_weight_delta=l2_delta,
            mask_check_abs_diff=mask_diff,
            guardrail_fallback=guardrail_fallback,
            candidates=candidates,
            best_step=chosen["step"],
            adapter=chosen["path"],
            adapter_sha256=chosen["sha256"],
            parent_adapter_sha256=sha(adapter / "adapter_model.safetensors"),
        )
        atomic(out_dir / "training.json", summary)
        print("TRAINING COMPLETE:", json.dumps(summary, indent=2), flush=True)
        return out_dir
    except Exception as exc:
        atomic(out_dir / f"error-{time.time_ns()}.json", dict(at=now(), error=repr(exc)))
        raise


if __name__ == "__main__":
    run()
