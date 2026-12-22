"""Offline Phase 3 pilot. Run python -m scripts.inference.e01 with PYTHONPATH=src."""

import os
import random
import time
from datetime import datetime
from pathlib import Path

import yaml
from scripts.inference import e00

from domainprompt.prompting import e01


def measure(torch, lm, tok, options, chat: list, uid: str, limit: int) -> dict:
    torch.cuda.synchronize()
    torch.cuda.reset_peak_memory_stats()
    start = time.perf_counter_ns()
    ids = tok.apply_chat_template(
        chat, tokenize=True, add_generation_prompt=True, return_tensors="pt"
    ).to(lm.device)
    if ids.shape[1] > limit:
        raise ValueError("Input too long")
    mask = torch.ones_like(ids)
    torch.cuda.synchronize()
    generate = time.perf_counter_ns()
    output = lm.generate(input_ids=ids, attention_mask=mask, generation_config=options)
    torch.cuda.synchronize()
    end = time.perf_counter_ns()
    new = output[0, ids.shape[1] :].tolist()
    text = tok.decode(new, skip_special_tokens=True)
    done = time.perf_counter_ns()
    return dict(
        case_id=uid,
        input_tokens=ids.shape[1],
        new_tokens=len(new),
        stop="eos" if new[-1] in options.eos_token_id else "length",
        generate_ms=round((end - generate) / 1e6, 3),
        total_ms=round((done - start) / 1e6, 3),
        tokens_sha256=e00.fingerprint({"token_ids": new}),
        output=text,
        **e00.memory(torch),
    )


def settings() -> tuple:
    pilot, decoding, model, hashes = e00.settings()
    config = yaml.safe_load(e01.CONFIG.read_text(encoding="utf8"))
    catalog = yaml.safe_load(e01.CATALOG.read_text(encoding="utf8"))
    source = e01.AREA / "pilot_validation.json"
    data = e00.read_json(source)
    cases = data["cases"]
    e01.validate_cases(cases)
    if (
        config["version"] != catalog["version"]
        or data["version"] != config["pilot"]
        or data["split"] != "pilot_validation"
        or len(cases) != 16
        or (
            decoding["seed"],
            decoding["max_input_tokens"],
            decoding["max_new_tokens"],
            decoding["total_token_budget"],
            pilot["repetition_penalty"],
        )
        != (42, 768, 256, 1024, 1.1)
        or config["seed"] != 42
        or config["repetitions"] != 5
        or config["warmup"] != 3
    ):
        raise ValueError("Pilot version or budget mismatch")
    paths = [
        e01.CONFIG,
        e01.CATALOG,
        e01.AREA / "criteria.json",
        e01.AREA / "PROTOCOL.md",
        e00.ROOT / "configs/evaluation/rubric.yaml",
    ]
    evidence = e01.AREA / "demo_review.json"
    approval = {}
    if evidence.exists():
        paths.append(evidence)
        approval = e00.read_json(evidence)
    hashes.update({p.relative_to(e00.ROOT).as_posix(): e00.digest(p) for p in paths})
    active, blocked = e01.permitted(config, approval)
    demos = e01.train_examples(config, approval)
    chats = {
        arm: {
            c["id"]: e01.turns(arm, c["lang"], c["prompt"], catalog, pilot["system_prompt"], demos)
            for c in cases
        }
        for arm in active
    }
    code = {
        p.relative_to(e00.ROOT).as_posix(): e00.digest(p)
        for p in (Path(__file__).resolve(), Path(e00.__file__), Path(e01.__file__))
    }
    log = dict(
        config_files=hashes,
        code=code,
        code_sha256=e00.fingerprint(code),
        model=model,
        lock_sha256=e00.digest(e00.LOCK),
        seed=config["seed"],
        data_sha256=e00.digest(source),
        dataset=data["version"],
        active=active,
        blocked=blocked,
        groups=len({c["group"] for c in cases}),
        adapter=None,
        downstream=None,
        corpus=None,
        index=None,
        encoder=None,
        precision=pilot["precision"],
        template_hashes={
            k: e00.fingerprint({"vi": v["A-vi"][:-1], "en": v["A-en"][:-1]})
            for k, v in chats.items()
        },
    )
    return config, decoding, pilot, cases, chats, log


def execute(out: Path, log: dict) -> None:
    config, decoding, pilot, cases, chats, metadata = settings()
    log.update(metadata)
    e00.write_json(out / "plan.json", log)
    import torch
    import transformers
    from transformers import AutoModelForCausalLM, AutoTokenizer, GenerationConfig

    log["transformers"] = transformers.__version__
    log["before"] = e00.gpu_state()
    log["runtime"] = e00.hardware(torch)
    log["files"] = e00.verify_files(log["model"])
    tok = AutoTokenizer.from_pretrained(e00.MODEL, local_files_only=True, trust_remote_code=False)
    log["chat"] = e00.inspect_template(tok, pilot, decoding, cases)
    budget = decoding["max_input_tokens"]
    log["input_lengths"] = {
        a: {uid: e01.preflight(tok, v, budget) for uid, v in branch.items()}
        for a, branch in chats.items()
    }
    rng = random.Random(log["seed"])
    torch.manual_seed(log["seed"])
    options = GenerationConfig(
        do_sample=False,
        num_beams=1,
        max_new_tokens=decoding["max_new_tokens"],
        pad_token_id=tok.pad_token_id,
        eos_token_id=log["chat"]["generation_stop_ids"],
        use_cache=True,
        repetition_penalty=pilot["repetition_penalty"],
    )
    log["decoding"] = options.to_diff_dict()
    torch.cuda.reset_peak_memory_stats()
    start = time.perf_counter()
    model = (
        AutoModelForCausalLM.from_pretrained(
            e00.MODEL,
            dtype=torch.bfloat16,
            local_files_only=True,
            trust_remote_code=False,
            use_safetensors=True,
        )
        .eval()
        .to(pilot["device"])
    )
    torch.cuda.synchronize()
    log["load"] = dict(
        seconds=round(time.perf_counter() - start, 4),
        dtype=str(model.dtype),
        attention=model.config._attn_implementation,
        **e00.memory(torch),
    )

    def request(arm, uid):
        return measure(torch, model, tok, options, chats[arm][uid], uid, budget)

    arms = list(chats)
    ids = list(chats["E00"])
    repeated = config["repeat_ids"]
    rows = []
    log["rounds"] = []
    with torch.inference_mode():
        log["cold"] = request("E00", ids[0])
        log["warmup"] = [request("E00", ids[i]) for i in range(config["warmup"])]
        for i in range(config["repetitions"]):
            order = ids.copy() if i == 0 else repeated.copy()
            rng.shuffle(order)
            batch = []
            for uid in order:
                rng.shuffle(arms)
                for arm in arms:
                    row = dict(request(arm, uid), branch=arm, round=i + 1)
                    batch.append(row)
                    if len(batch) % 10 == 0:
                        print(f"round {i + 1} | {len(batch)}/{len(order) * len(arms)}", flush=True)
            rows.extend(batch)
            file = out / f"round_{i + 1:02}.json"
            e00.write_json(file, {"requests": batch})
            log["rounds"].append(dict(file=file.name, sha256=e00.digest(file), **e00.gpu_state()))
    log["branches"] = {}
    for arm in chats:
        full = [r for r in rows if r["branch"] == arm]
        first = [r for r in full if r["round"] == 1]
        timing = [r for r in full if r["case_id"] in repeated]
        sm = e00.summaries(first)
        sm.update(
            input_tokens=sum(r["input_tokens"] for r in first),
            peak_allocated_mib=max(r["allocated_mib"] for r in full),
        )
        log["branches"][arm] = dict(first=sm, timing=e00.summaries(timing))
        result = e00.result(dict(log, summary=sm))
        result.update(
            run_id=f"{out.name}_{arm}",
            experiment_id="E00" if arm == "E00" else "E01",
            rubric_version="e01-pilot-action-v1",
            research_questions=["RQ2", "RQ6", "RQ7", "RQ9"],
            config_sha256=e00.fingerprint(dict(log["config_files"], branch=arm)),
        )
        e00.write_json(out / f"result_{arm}.json", result)
    log["after"] = e00.gpu_state()
    first = [row for row in rows if row["round"] == 1]
    rng.shuffle(first)
    blind = []
    key = {}
    for i, row in enumerate(first, 1):
        code = f"B{i:03}"
        text, action, ok = e01.parse_output(row["branch"], row["output"])
        blind.append(dict(id=code, case=row["case_id"], text=text))
        key[code] = dict(branch=row["branch"], action=action, format_ok=ok)
    e00.write_json(out / "blind.json", {"entries": blind})
    e00.write_json(out / "key.json", key)
    log["blind_hashes"] = {f: e00.digest(out / f) for f in ["blind.json", "key.json"]}
    log["status"] = "OK"


def main() -> None:
    os.environ.update(HF_HUB_OFFLINE="1", TRANSFORMERS_OFFLINE="1", HF_HUB_DISABLE_TELEMETRY="1")
    out = e01.AREA / datetime.now().astimezone().strftime("E01_pilot_%Y%m%dT%H%M%S%f%z")
    out.mkdir(exist_ok=False)
    print(out.name, flush=True)
    log = dict(run_id=out.name, started_at=e00.now(), status="PLANNED")
    try:
        execute(out, log)
    except BaseException as exc:
        log.update(status="FAILED", error=type(exc).__name__)
        raise
    finally:
        log["ended_at"] = e00.now()
        e00.write_json(out / "log.json", log)


if __name__ == "__main__":
    main()
