"""Chẩn đoán E00 cục bộ trên các ca development đã duyệt, không dùng benchmark test."""

from __future__ import annotations

import argparse
import hashlib
import json
import math
import os
import platform
import random
import statistics
import subprocess
import time
import traceback
from datetime import datetime
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[2]
AREA = ROOT / "experiments/E00_original_model"
PILOT = ROOT / "configs/experiments/e00_pilot.yaml"
MODEL = ROOT / "models/base/Qwen2.5-1.5B-Instruct"
META = ROOT / "models/metadata/qwen.json"
LOCK = ROOT / "requirements/phase01-win-py311.lock"
MIB = 1024**2


def now() -> str:
    return datetime.now().astimezone().isoformat(timespec="seconds")


def digest(path: Path) -> str:
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def read_json(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


def write_json(path: Path, payload: dict) -> None:
    with path.open("x", encoding="utf-8") as stream:
        json.dump(payload, stream, ensure_ascii=False, indent=2, allow_nan=False)
        stream.write("\n")


def percentile(values: list[float], fraction: float) -> float:
    if not values or not 0 <= fraction <= 1:
        raise ValueError("Phân vị hoặc danh sách phép đo không hợp lệ")
    data = sorted(values)
    idx = (len(data) - 1) * fraction
    left = math.floor(idx)
    return round(data[left] + (data[math.ceil(idx)] - data[left]) * (idx - left), 3)


def settings() -> tuple[dict, dict, dict, dict]:
    import yaml

    def load(path: Path) -> dict:
        return yaml.safe_load(path.read_text(encoding="utf-8"))

    pilot = load(PILOT)
    decoding_path = ROOT / pilot["inference_config"]
    decoding = load(decoding_path)
    model_path = ROOT / decoding["model_config"]
    model = load(model_path)
    if model["trust_remote_code"] is not False or model["weights_format"] != "safetensors":
        raise ValueError("Chỉ chấp nhận Safetensors và trust_remote_code=false")
    if decoding["do_sample"] or decoding["num_beams"] != 1 or decoding["batch_size"] != 1:
        raise ValueError("E00 yêu cầu greedy, batch 1")
    if pilot["device"] != "cuda:0" or pilot["precision"] != "bfloat16":
        raise ValueError("Pilot này yêu cầu BF16 trên GPU 0")
    if decoding["max_input_tokens"] + decoding["max_new_tokens"] > decoding["total_token_budget"]:
        raise ValueError("Vượt ngân sách token")
    if (ROOT / pilot["development_file"]).resolve() != AREA / "development.json":
        raise ValueError("E00 chỉ đọc ca development cố định")
    hashes = {
        str(p.relative_to(ROOT).as_posix()): digest(p) for p in (PILOT, decoding_path, model_path)
    }
    return pilot, decoding, model, hashes


def fingerprint(hashes: dict) -> str:
    return hashlib.sha256(json.dumps(hashes, sort_keys=True).encode()).hexdigest()


def gpu_state() -> dict:
    import psutil

    fields = [
        "name",
        "driver_version",
        "compute_cap",
        "memory.total",
        "memory.used",
        "temperature.gpu",
        "power.draw",
        "power.limit",
        "pstate",
    ]
    output = subprocess.check_output(
        ["nvidia-smi", "-i", "0", "--query-gpu=" + ",".join(fields), "--format=csv,noheader"],
        text=True,
        timeout=30,
    )
    battery = psutil.sensors_battery()
    return {
        "recorded": now(),
        "gpu": dict(zip(fields, output.strip().split(", "), strict=True)),
        "power_plugged": battery.power_plugged if battery else None,
        "available_ram_mib": round(psutil.virtual_memory().available / MIB),
    }


def hardware(torch: Any) -> dict:
    if not torch.cuda.is_available():
        raise RuntimeError("Không có thiết bị CUDA")
    device = torch.cuda.get_device_properties(0)
    arch = f"sm_{device.major}{device.minor}"
    report = {
        "python": platform.python_version(),
        "platform": platform.platform(),
        "torch": str(torch.__version__),
        "cuda_runtime": torch.version.cuda,
        "gpu_name": device.name,
        "total_mib": round(device.total_memory / MIB),
        "device_arch": arch,
        "compiled_arches": torch.cuda.get_arch_list(),
        "cudnn": torch.backends.cudnn.version(),
        "bf16_native": torch.cuda.is_bf16_supported(including_emulation=False),
    }
    if arch not in report["compiled_arches"] or not report["bf16_native"]:
        raise RuntimeError(f"Thiếu hỗ trợ GPU native: {report}")
    checks = {}
    for dtype in (torch.float32, torch.float16, torch.bfloat16):
        x = (torch.arange(256 * 256, device="cuda:0") % 13).reshape(256, 256).to(dtype)
        y = x @ torch.eye(256, device="cuda:0", dtype=dtype)
        diff = (y - x).abs().max()
        torch.cuda.synchronize()
        checks[str(dtype)] = diff.item()
        if checks[str(dtype)] != 0:
            raise RuntimeError(f"Sai phép nhân ma trận đơn vị {dtype}")
    report["identity_matmul_256_max_abs_error"] = checks
    return report


def verify_files(model: dict) -> dict:
    meta = read_json(META)
    if (model["model_id"], model["revision"], model["tokenizer_revision"]) != (
        meta["id"],
        meta["sha"],
        meta["sha"],
    ):
        raise ValueError("Sai ID hoặc revision")
    objects = {obj["rfilename"]: obj for obj in meta["siblings"]}
    files = {}
    for name in (
        "README.md",
        "LICENSE",
        "config.json",
        "generation_config.json",
        "tokenizer_config.json",
        "vocab.json",
        "merges.txt",
        "tokenizer.json",
        "model.safetensors",
    ):
        obj = objects[name]
        path = MODEL / name
        if path.stat().st_size != obj["size"]:
            raise ValueError(f"Sai kích thước {name}")
        sha = digest(path)
        if "lfs" in obj:
            matches = sha == obj["lfs"]["sha256"]
        else:
            header = f"blob {obj['size']}\0".encode()
            matches = hashlib.sha1(header + path.read_bytes()).hexdigest() == obj["blobId"]
        if not matches:
            raise ValueError(f"Lệch hash Hub {name}")
        files[name] = {"bytes": obj["size"], "sha256": sha}
    return files


def messages(system: str, prompt: str) -> list[dict[str, str]]:
    return [{"role": "system", "content": system}, {"role": "user", "content": prompt}]


def inspect_template(tokenizer: Any, pilot: dict, decoding: dict, cases: list[dict]) -> dict:
    config = read_json(MODEL / "config.json")
    generation = read_json(MODEL / "generation_config.json")
    if (
        tokenizer.eos_token_id != config["eos_token_id"]
        or tokenizer.pad_token_id != generation["pad_token_id"]
        or tokenizer.eos_token_id not in generation["eos_token_id"]
    ):
        raise ValueError("Special tokens không khớp config")
    lengths = {}
    for case in cases:
        turns = messages(pilot["system_prompt"], case["prompt"])
        rendered = tokenizer.apply_chat_template(turns, tokenize=False, add_generation_prompt=True)
        ids = tokenizer.apply_chat_template(turns, tokenize=True, add_generation_prompt=True)
        if not rendered.endswith("<|im_start|>assistant\n") or rendered.count("<|im_end|>") != 2:
            raise ValueError("Sai mốc chat template")
        if ids != tokenizer.encode(rendered, add_special_tokens=False):
            raise ValueError("Sai special tokens khi tokenize")
        if tokenizer.decode(ids, skip_special_tokens=False) != rendered:
            raise ValueError("Nội dung thay đổi sau tokenization")
        if len(ids) > decoding["max_input_tokens"]:
            raise ValueError(f"{case['id']} quá dài, dừng thay vì cắt prompt")
        lengths[case["id"]] = len(ids)
    return {
        "tokenizer": type(tokenizer).__name__,
        "pad_id": tokenizer.pad_token_id,
        "eos_id": tokenizer.eos_token_id,
        "generation_stop_ids": generation["eos_token_id"],
        "template_sha256": hashlib.sha256(tokenizer.chat_template.encode()).hexdigest(),
        "input_lengths": lengths,
        "roundtrip_ok": True,
        "role_boundaries_ok": True,
        "local_files_only": True,
        "trust_remote_code": False,
    }


def memory(torch: Any) -> dict:
    return {
        "allocated_mib": round(torch.cuda.max_memory_allocated() / MIB, 2),
        "reserved_mib": round(torch.cuda.max_memory_reserved() / MIB, 2),
    }


def measure(torch: Any, lm: Any, tokenizer: Any, options: Any, pilot: dict, case: dict) -> dict:
    torch.cuda.synchronize()
    torch.cuda.reset_peak_memory_stats()
    start = time.perf_counter_ns()
    ids = tokenizer.apply_chat_template(
        messages(pilot["system_prompt"], case["prompt"]),
        tokenize=True,
        add_generation_prompt=True,
        return_tensors="pt",
    ).to(pilot["device"])
    mask = torch.ones_like(ids)
    torch.cuda.synchronize()
    gen_start = time.perf_counter_ns()
    out = lm.generate(input_ids=ids, attention_mask=mask, generation_config=options)
    torch.cuda.synchronize()
    end = time.perf_counter_ns()
    new = out[0, ids.shape[-1] :].tolist()
    text = tokenizer.decode(new, skip_special_tokens=True)
    done = time.perf_counter_ns()
    return {
        "case_id": case["id"],
        "input_tokens": ids.shape[-1],
        "new_tokens": len(new),
        "stop": "eos" if new[-1] in options.eos_token_id else "length",
        "generate_ms": round((end - gen_start) / 1e6, 3),
        "total_ms": round((done - start) / 1e6, 3),
        "tokens_sha256": fingerprint({"token_ids": new}),
        "output": text,
        **memory(torch),
    }


def summaries(rows: list[dict]) -> dict:
    def latency(key: str) -> dict:
        values = [r[key] for r in rows]
        return {"p50": percentile(values, 0.5), "p95": percentile(values, 0.95)}

    generated = sum(r["new_tokens"] for r in rows)
    groups = {row["case_id"] for row in rows}
    return {
        "n_cases": len(groups),
        "n_requests": len(rows),
        "generate_ms": latency("generate_ms"),
        "total_ms": latency("total_ms"),
        "new_tokens": generated,
        "mean_new_tokens": round(statistics.mean(r["new_tokens"] for r in rows), 2),
        "tokens_per_second": round(1000 * generated / sum(r["generate_ms"] for r in rows), 3),
        "peak_allocated_mib": max(r["allocated_mib"] for r in rows),
        "peak_reserved_mib": max(r["reserved_mib"] for r in rows),
        "cases_with_stable_ids": sum(
            len({r["tokens_sha256"] for r in rows if r["case_id"] == key}) == 1 for key in groups
        ),
        "length_stops": sum(r["stop"] == "length" for r in rows),
    }


def run_pilot(
    torch: Any, tokenizer: Any, pilot: dict, decoding: dict, cases: list[dict], out: Path, log: dict
) -> None:
    from transformers import AutoModelForCausalLM, GenerationConfig

    rng = random.Random(decoding["seed"])
    torch.manual_seed(decoding["seed"])
    options = GenerationConfig(
        do_sample=decoding["do_sample"],
        num_beams=decoding["num_beams"],
        max_new_tokens=decoding["max_new_tokens"],
        pad_token_id=tokenizer.pad_token_id,
        eos_token_id=log["chat"]["generation_stop_ids"],
        use_cache=True,
        repetition_penalty=pilot["repetition_penalty"],
    )
    log["decoding"] = options.to_diff_dict()
    torch.cuda.reset_peak_memory_stats()
    start = time.perf_counter()
    lm = (
        AutoModelForCausalLM.from_pretrained(
            str(MODEL),
            dtype=torch.bfloat16,
            local_files_only=True,
            trust_remote_code=False,
            use_safetensors=True,
        )
        .eval()
        .to(pilot["device"])
    )
    torch.cuda.synchronize()
    log["load"] = {
        "seconds": round(time.perf_counter() - start, 4),
        **memory(torch),
        "parameters": lm.num_parameters(),
        "dtype": str(lm.dtype),
        "device": str(lm.device),
        "attention": lm.config._attn_implementation,
    }
    with torch.inference_mode():
        log["first_request"] = measure(torch, lm, tokenizer, options, pilot, cases[0])
        log["warmup_ms"] = [
            measure(torch, lm, tokenizer, options, pilot, cases[i % len(cases)])["generate_ms"]
            for i in range(pilot["warmup_requests"])
        ]
        rows = []
        log["rounds"] = []
        for i in range(pilot["repetitions"]):
            order = rng.sample(cases, k=len(cases))
            batch = []
            for case in order:
                row = measure(torch, lm, tokenizer, options, pilot, case)
                row["round"] = i + 1
                batch.append(row)
                rows.append(row)
            write_json(out / f"round_{i + 1:02}.json", {"requests": batch})
            log["rounds"].append({"round": i + 1, **gpu_state()})
            print(f"{i + 1}/{pilot['repetitions']} rounds", flush=True)
        log["summary"] = summaries(rows)
        log["by_case"] = {
            c["id"]: summaries([r for r in rows if r["case_id"] == c["id"]]) for c in cases
        }
        log["prefill_only"] = []
        for length in pilot["prefill_lengths"]:
            if not 1 <= length <= decoding["total_token_budget"]:
                raise ValueError("Độ dài prefill vượt phạm vi pilot")
            torch.cuda.empty_cache()
            torch.cuda.reset_peak_memory_stats()
            inputs = torch.full((1, length), 100, device=lm.device, dtype=torch.long)
            output = lm(input_ids=inputs, use_cache=True, logits_to_keep=1)
            torch.cuda.synchronize()
            log["prefill_only"].append({"input_tokens": length, **memory(torch)})
            del output, inputs


def result(log: dict) -> dict:
    sm = log["summary"]
    return {
        "run_id": log["run_id"],
        "experiment_id": "E00",
        "research_questions": ["RQ1", "RQ7", "RQ9"],
        "model_id": log["model"]["model_id"],
        "model_revision": log["model"]["revision"],
        "dataset_revision": log["data_sha256"],
        "corpus_revision": None,
        "config_sha256": fingerprint(log["config_files"]),
        "code_revision": log["code_sha256"],
        "environment_revision": log["lock_sha256"],
        "seed": log["seed"],
        "hardware": log["runtime"]["gpu_name"],
        "rubric_version": "pilot-action-v1",
        "downstream_revision": None,
        "n": sm["n_cases"],
        "train_seconds": None,
        "latency_ms": sm["generate_ms"],
        "peak_vram_mib": sm["peak_allocated_mib"],
        "metrics": {
            "throughput": {
                "estimate": sm["tokens_per_second"],
                "unit": "tokens/s",
                "lower": None,
                "upper": None,
                "confidence": 0.95,
            }
        },
        "created_at": now(),
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("step", choices=("hardware", "verify", "pilot"))
    args = parser.parse_args()
    os.environ.update(HF_HUB_OFFLINE="1", TRANSFORMERS_OFFLINE="1", HF_HUB_DISABLE_TELEMETRY="1")
    stamp = datetime.now().astimezone().strftime("%Y%m%dT%H%M%S%f%z")
    out = AREA / f"E00_{args.step}_{stamp}"
    out.mkdir(exist_ok=False)
    print(out.relative_to(ROOT), flush=True)
    log = {
        "run_id": out.name,
        "started_at": now(),
        "step": args.step,
        "code_sha256": digest(Path(__file__)),
        "status": "FAILED",
    }
    try:
        import torch

        log["lock_sha256"] = digest(LOCK)
        log["before"] = gpu_state()
        log["runtime"] = hardware(torch)
        if args.step != "hardware":
            from transformers import AutoTokenizer

            pilot, decoding, model, hashes = settings()
            path = ROOT / pilot["development_file"]
            cases = read_json(path)["cases"]
            if len({c["id"] for c in cases}) != len(cases) or not cases:
                raise ValueError("Mã ca bị trùng hoặc thiếu")
            log.update(
                model=model,
                config_files=hashes,
                seed=decoding["seed"],
                data_sha256=digest(path),
                files=verify_files(model),
            )
            tokenizer = AutoTokenizer.from_pretrained(
                str(MODEL),
                local_files_only=True,
                trust_remote_code=False,
                use_fast=True,
            )
            log["chat"] = inspect_template(tokenizer, pilot, decoding, cases)
            if args.step == "pilot":
                run_pilot(torch, tokenizer, pilot, decoding, cases, out, log)
                write_json(out / "result.json", result(log))
        log["after"] = gpu_state()
        log["status"] = "OK"
        print(json.dumps(log.get("summary", log.get("chat", log["runtime"])), indent=2))
    except Exception as exc:
        log["error"] = "".join(traceback.format_exception_only(type(exc), exc))[:1000]
        raise
    finally:
        log["ended_at"] = now()
        write_json(out / "log.json", log)


if __name__ == "__main__":
    main()
