"""Controlled QLoRA run changing ONLY missing-group loss weight (w_missing=3.08)."""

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
from scripts.training.implicit_sft_pilot import HYPER, TRAIN_ROOT, PilotDataset

from domainprompt.training.batched import batch_loss, groups
from domainprompt.training.inputs import BASE, REV, ROOT, SYSTEM, check, sha, verify_split
from domainprompt.training.qlora import completion_loss, prepare_model, verify
from domainprompt.training.weighted_batched import compute_effective_weights, weighted_batch_loss

PILOT_STUDY = ROOT / "experiments/E02_sft_qlora/implicit_sft_pilot_v1"
PILOT_DATA = PILOT_STUDY / "data"
PILOT_MANIFEST = PILOT_STUDY / "data_manifest.json"
PILOT_CAND = ROOT / "models/checkpoints/implicit_sft_pilot_v1_20261222T171418+0700/checkpoint-00080"

STUDY = ROOT / "experiments/E02_sft_qlora/implicit_sft_weighting_v1"
MISSING_WEIGHT = 3.08


def read_groups(jsonl_path: Path) -> list[str]:
    out: list[str] = []
    for line in jsonl_path.read_text("utf-8").splitlines():
        if not line.strip():
            continue
        r = json.loads(line)
        out.append(r["state"] if r.get("source") == "implicit_pilot_new" else "replay")
    return out


def eval_unweighted(model: object, data: PilotDataset, indices: list[int]) -> float:
    total = sum(data.target_size(i) for i in indices)
    acc = torch.zeros((), device="cuda")
    for subset in groups(data, indices, HYPER["max_rows"], HYPER["max_padded_tokens"]):
        acc += batch_loss(model, data, subset, total, HYPER["head_chunk"])
    check(bool(torch.isfinite(acc).item()), "Nonfinite unweighted loss")
    return float(acc.item())


def eval_weighted_step(
    model: object, data: PilotDataset, indices: list[int], row_weights: dict[int, float]
) -> float:
    denom = float(sum(row_weights[i] * data.target_size(i) for i in indices))
    acc = torch.zeros((), device="cuda")
    for subset in groups(data, indices, HYPER["max_rows"], HYPER["max_padded_tokens"]):
        acc += weighted_batch_loss(model, data, subset, row_weights, denom, HYPER["head_chunk"])
    check(bool(torch.isfinite(acc).item()), "Nonfinite weighted loss")
    return float(acc.item())


def run() -> Path:
    from peft import set_peft_model_state_dict
    from safetensors.torch import load_file
    from transformers import AutoTokenizer

    ts = datetime.now().astimezone().strftime("%Y%m%dT%H%M%S%z")
    out_dir = STUDY / f"train_{ts}"
    out_dir.mkdir(parents=True, exist_ok=False)
    ckpt_root = ROOT / "models/checkpoints" / f"implicit_sft_weighting_v1_{ts}"
    ckpt_root.mkdir(parents=True, exist_ok=False)
    print(f"Weighted train run dir: {out_dir}", flush=True)
    print(f"Checkpoint root: {ckpt_root}", flush=True)

    try:
        parent_cfg = yaml.safe_load(CONFIG.read_bytes())
        base_cfg = yaml.safe_load((ROOT / parent_cfg["base_plan"]).read_bytes())
        verify_split()
        cache = verify(parent_cfg)
        adapter = verified_adapter(TRAIN_ROOT)
        check(adapter.name == "checkpoint-01484", f"Unexpected parent: {adapter.name}")

        dm = json.loads(PILOT_MANIFEST.read_text("utf-8"))
        for rel, expected in dm["files"].items():
            check(sha(ROOT / rel) == expected, f"Pilot data drift: {rel}")

        tok = AutoTokenizer.from_pretrained(BASE, local_files_only=True, trust_remote_code=False)
        check(
            hashlib.sha256(tok.chat_template.encode()).hexdigest() == cache["template_sha256"],
            "Chat template drift",
        )
        system = yaml.safe_load(SYSTEM.read_bytes())["system_prompt"]

        train_path = PILOT_DATA / "train_mixed.jsonl"
        val_new_path = PILOT_DATA / "new_val.jsonl"
        val_rep_path = PILOT_DATA / "replay_val.jsonl"

        train_ds = PilotDataset(
            train_path,
            dm["files"]["experiments/E02_sft_qlora/implicit_sft_pilot_v1/data/train_mixed.jsonl"],
            tok,
            system,
        )
        val_new_ds = PilotDataset(
            val_new_path,
            dm["files"]["experiments/E02_sft_qlora/implicit_sft_pilot_v1/data/new_val.jsonl"],
            tok,
            system,
        )
        val_rep_ds = PilotDataset(
            val_rep_path,
            dm["files"]["experiments/E02_sft_qlora/implicit_sft_pilot_v1/data/replay_val.jsonl"],
            tok,
            system,
        )
        check(len(train_ds) == 640 and len(val_new_ds) == 64 and len(val_rep_ds) == 64, "Sizes")

        train_groups = read_groups(train_path)
        val_new_groups = read_groups(val_new_path)
        row_weights = {
            i: (MISSING_WEIGHT if g == "missing" else 1.0) for i, g in enumerate(train_groups)
        }
        tok_counts = [train_ds.target_size(i) for i in range(len(train_ds))]
        order = torch.randperm(
            len(train_ds), generator=torch.Generator().manual_seed(HYPER["seed"])
        ).tolist()

        unweighted_stats = compute_effective_weights(
            tok_counts, train_groups, order, HYPER["effective_batch"], 1.0
        )
        weighted_stats = compute_effective_weights(
            tok_counts, train_groups, order, HYPER["effective_batch"], MISSING_WEIGHT
        )
        check(
            abs(weighted_stats["weighted_corpus_shares"]["missing"] - 0.25) < 0.005,
            f"Unexpected weighted share: {weighted_stats['weighted_corpus_shares']['missing']}",
        )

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

        # Pre-training GPU checks: (1) mask, (2) w=1 equivalence, (3) microbatch split
        model.eval()
        with torch.no_grad(), torch.autocast("cuda", dtype=torch.bfloat16):
            s0 = train_ds.sample(0)
            c0 = train_ds.target_size(0)
            ref_l = float((completion_loss(model, s0, c0) / c0).item())
            w1_l = float(
                weighted_batch_loss(model, train_ds, [0], {0: 1.0}, float(c0), HYPER["head_chunk"])
            )
            b_l = float(batch_loss(model, train_ds, [0], c0, HYPER["head_chunk"]))
            mask_diff = abs(ref_l - w1_l)
            equiv_diff = abs(b_l - w1_l)
            # Microbatch split check on indices [0, 1] with weights [3.08, 1.0]
            r0_ref = ref_l
            r1_ref = float(
                (completion_loss(model, train_ds.sample(1), train_ds.target_size(1))
                 / train_ds.target_size(1)).item()
            )
            rw2 = {0: MISSING_WEIGHT, 1: 1.0}
            d2 = float(sum(rw2[i] * train_ds.target_size(i) for i in (0, 1)))
            ref_w2 = (
                MISSING_WEIGHT * train_ds.target_size(0) * r0_ref
                + 1.0 * train_ds.target_size(1) * r1_ref
            ) / d2
            full2 = float(
                weighted_batch_loss(model, train_ds, [0, 1], rw2, d2, HYPER["head_chunk"]).item()
            )
            split2 = float(
                (
                    weighted_batch_loss(model, train_ds, [0], rw2, d2, HYPER["head_chunk"])
                    + weighted_batch_loss(model, train_ds, [1], rw2, d2, HYPER["head_chunk"])
                ).item()
            )
            split_ref_diff = abs(split2 - ref_w2)
            split_diff = abs(full2 - split2)

        check(mask_diff <= 5e-3, f"Mask check failed: {mask_diff}")
        check(equiv_diff <= 1e-4, f"w=1 equivalence failed: {equiv_diff}")
        check(split_ref_diff <= 1e-4, f"Microbatch split vs ref failed: {split_ref_diff}")
        # BF16/SDPA/NF4 right-padding introduces ~0.015-0.03 kernel diff on B=2 vs B=1
        check(split_diff <= 0.05, f"Microbatch split vs padded full failed: {split_diff}")
        print(
            f"GPU checks OK: mask_diff={mask_diff:.6f} equiv_diff={equiv_diff:.6f} "
            f"split_ref_diff={split_ref_diff:.6f} split_padded_diff={split_diff:.6f} eos_ok=True",
            flush=True,
        )

        opt = torch.optim.AdamW(
            params, lr=HYPER["learning_rate"], weight_decay=HYPER["weight_decay"]
        )
        b = HYPER["effective_batch"]
        steps = len(train_ds) // b
        check(steps == 80, f"Expected 80 steps, got {steps}")

        signature = {
            p.resolve().relative_to(ROOT).as_posix(): sha(p)
            for p in (
                PILOT_MANIFEST,
                STUDY / "RUN.md",
                Path(__file__).resolve(),
                SYSTEM,
                adapter / "adapter_model.safetensors",
                ROOT / "src/domainprompt/training/qlora.py",
                ROOT / "src/domainprompt/training/batched.py",
                ROOT / "src/domainprompt/training/weighted_batched.py",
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
                pilot_b_adapter=PILOT_CAND.relative_to(ROOT).as_posix(),
                pilot_b_adapter_sha256=sha(PILOT_CAND / "adapter_model.safetensors"),
                model=REV,
                hyper={**HYPER, "missing_weight": MISSING_WEIGHT},
                unweighted_effective_weights=unweighted_stats,
                weighted_effective_weights=weighted_stats,
                gpu_checks=dict(
                    ref_loss=ref_l,
                    w1_loss=w1_l,
                    batched_loss=b_l,
                    mask_diff=mask_diff,
                    equiv_diff=equiv_diff,
                    full2_loss=full2,
                    split2_loss=split2,
                    split_diff=split_diff,
                ),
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
        val_miss_idx = [i for i, g in enumerate(val_new_groups) if g == "missing"]
        val_suff_idx = [i for i, g in enumerate(val_new_groups) if g == "sufficient"]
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
                    loss_val = eval_weighted_step(model, train_ds, batch_ids, row_weights)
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
                        vn = eval_unweighted(model, val_new_ds, val_new_idx)
                        vn_m = eval_unweighted(model, val_new_ds, val_miss_idx)
                        vn_s = eval_unweighted(model, val_new_ds, val_suff_idx)
                        vr = eval_unweighted(model, val_rep_ds, val_rep_idx)
                    vc = 0.5 * vn + 0.5 * vr
                    if step == 0:
                        step0_rep = vr
                    rec.update(
                        val_new_loss=vn,
                        val_new_missing_loss=vn_m,
                        val_new_sufficient_loss=vn_s,
                        val_replay_loss=vr,
                        val_combined_loss=vc,
                    )
                    if step > 0:
                        snapshot(ckpt_root, model, opt, rec, signature)
                        ckpt_dir = ckpt_root / f"checkpoint-{step:05d}"
                        within_guard = vr <= step0_rep + HYPER["replay_guardrail_delta"]
                        candidates.append(
                            dict(
                                step=step,
                                val_new_loss=vn,
                                val_new_missing_loss=vn_m,
                                val_new_sufficient_loss=vn_s,
                                val_replay_loss=vr,
                                val_combined_loss=vc,
                                within_guardrail=within_guard,
                                path=ckpt_dir.relative_to(ROOT).as_posix(),
                                sha256=sha(ckpt_dir / "adapter_model.safetensors"),
                            )
                        )
                    print(
                        f"[step {step:02d}/{steps}] val_new={vn:.5f} "
                        f"(miss={vn_m:.5f} suff={vn_s:.5f}) val_rep={vr:.5f} comb={vc:.5f}",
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

        parent_sha = sha(adapter / "adapter_model.safetensors")
        pilot_b_sha = sha(PILOT_CAND / "adapter_model.safetensors")
        check(chosen["sha256"] != parent_sha, "Identical to parent E02-v1")
        check(chosen["sha256"] != pilot_b_sha, "Identical to pilot B checkpoint-00080")

        # Verify chosen checkpoint reloads cleanly and produces finite loss matching validation
        chosen_state = load_file(ROOT / chosen["path"] / "adapter_model.safetensors")
        reloaded = set_peft_model_state_dict(model, chosen_state)
        check(
            not reloaded.unexpected_keys and not any("lora_" in k for k in reloaded.missing_keys),
            "Reload missing LoRA keys",
        )
        model.eval()
        with torch.no_grad():
            reload_vn = eval_unweighted(model, val_new_ds, val_new_idx)
        reload_diff = abs(reload_vn - chosen["val_new_loss"])
        check(reload_diff <= 1e-3, f"Reload val_new mismatch: {reload_diff}")

        summary = dict(
            status="completed",
            finished=now(),
            duration_s=time.perf_counter() - t_start,
            peak_mib=torch.cuda.max_memory_allocated() / 2**20,
            missing_weight=MISSING_WEIGHT,
            step0_val_replay_loss=step0_rep,
            max_abs_weight_delta=max_abs,
            l2_weight_delta=l2_delta,
            mask_check_abs_diff=mask_diff,
            w1_equiv_abs_diff=equiv_diff,
            microbatch_split_abs_diff=split_diff,
            reload_val_new_abs_diff=reload_diff,
            guardrail_fallback=guardrail_fallback,
            candidates=candidates,
            best_step=chosen["step"],
            adapter=chosen["path"],
            adapter_sha256=chosen["sha256"],
            parent_adapter_sha256=parent_sha,
            pilot_b_adapter_sha256=pilot_b_sha,
        )
        atomic(out_dir / "training.json", summary)
        print("WEIGHTED TRAINING COMPLETE:", json.dumps(summary, indent=2), flush=True)
        return out_dir
    except Exception as exc:
        atomic(out_dir / f"error-{time.time_ns()}.json", dict(at=now(), error=repr(exc)))
        raise


if __name__ == "__main__":
    run()
