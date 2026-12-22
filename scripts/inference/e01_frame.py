"""One predeclared follow-up with quoted source text, keeping v1 replayable."""

import os
import random
import time
from datetime import datetime
from pathlib import Path

import yaml
from scripts.inference import e00, e01

from domainprompt.prompting.e01 import AREA, ROOT, preflight

FRAME = ROOT / "prompts/system/e01_frame_v2.yaml"


def wrap(chat: list, pattern: str) -> list:
    if pattern.count("{text}") != 1 or "<|" in pattern:
        raise ValueError("Invalid framing pattern")
    result = []
    for msg in chat:
        value = msg["content"]
        if msg["role"] == "user":
            if "«" in value or "»" in value:
                raise ValueError("Quote boundary in pilot input")
            value = pattern.format(text=value)
        result.append(dict(role=msg["role"], content=value))
    return result


def run(out: Path, log: dict) -> None:
    config, decoding, pilot, cases, bases, meta = e01.settings()
    frame = yaml.safe_load(FRAME.read_text(encoding="utf8"))
    chats = {"E00": bases["E00"]}
    for name, base in (("framed", "zero"), ("framed_few", "few")):
        chats[name] = {c["id"]: wrap(bases[base][c["id"]], frame[c["lang"]]) for c in cases}
    for path in (FRAME, AREA / "FRAME_PROTOCOL.md"):
        meta["config_files"][path.relative_to(ROOT).as_posix()] = e00.digest(path)
    code = Path(__file__).resolve()
    meta["code"][code.relative_to(ROOT).as_posix()] = e00.digest(code)
    meta["code_sha256"] = e00.fingerprint(meta["code"])
    meta["active"] = list(chats)
    meta["template_hashes"] = {"E00": meta["template_hashes"]["E00"]}
    for arm in ("framed", "framed_few"):
        meta["template_hashes"][arm] = e00.fingerprint(
            dict(pattern=frame, vi=chats[arm]["A-vi"][:-1], en=chats[arm]["A-en"][:-1])
        )
    log.update(meta)
    e00.write_json(out / "plan.json", log)
    import torch
    import transformers
    from transformers import AutoModelForCausalLM, AutoTokenizer, GenerationConfig

    log.update(
        transformers=transformers.__version__,
        before=e00.gpu_state(),
        runtime=e00.hardware(torch),
        files=e00.verify_files(log["model"]),
    )
    tok = AutoTokenizer.from_pretrained(e00.MODEL, local_files_only=True, trust_remote_code=False)
    log["chat"] = e00.inspect_template(tok, pilot, decoding, cases)
    limit = decoding["max_input_tokens"]
    log["input_lengths"] = {
        k: {uid: preflight(tok, v, limit) for uid, v in branch.items()}
        for k, branch in chats.items()
    }
    torch.manual_seed(log["seed"])
    rng = random.Random(log["seed"])
    opts = GenerationConfig(
        do_sample=False,
        num_beams=1,
        max_new_tokens=decoding["max_new_tokens"],
        pad_token_id=tok.pad_token_id,
        eos_token_id=log["chat"]["generation_stop_ids"],
        use_cache=True,
        repetition_penalty=pilot["repetition_penalty"],
    )
    log["decoding"] = opts.to_diff_dict()
    torch.cuda.reset_peak_memory_stats()
    start = time.perf_counter()
    lm = (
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
        dtype=str(lm.dtype),
        attention=lm.config._attn_implementation,
        **e00.memory(torch),
    )

    def request(arm, uid):
        return e01.measure(torch, lm, tok, opts, chats[arm][uid], uid, limit)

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
                    batch.append(dict(request(arm, uid), branch=arm, round=i + 1))
            rows.extend(batch)
            path = out / f"round_{i + 1:02}.json"
            e00.write_json(path, {"requests": batch})
            log["rounds"].append(dict(file=path.name, sha256=e00.digest(path), **e00.gpu_state()))
            print(f"round {i + 1} complete", flush=True)
    log["branches"] = {}
    first = [r for r in rows if r["round"] == 1]
    for arm in chats:
        arm_rows = [r for r in rows if r["branch"] == arm]
        quality = [r for r in first if r["branch"] == arm]
        sm = e00.summaries(quality)
        sm.update(
            input_tokens=sum(r["input_tokens"] for r in quality),
            peak_allocated_mib=max(r["allocated_mib"] for r in arm_rows),
        )
        timing = e00.summaries([r for r in arm_rows if r["case_id"] in repeated])
        log["branches"][arm] = dict(first=sm, timing=timing)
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
    rng.shuffle(first)
    blind = []
    key = {}
    for i, row in enumerate(first, 1):
        uid = f"Q{i:03}"
        blind.append(dict(id=uid, case=row["case_id"], text=row["output"]))
        key[uid] = dict(branch=row["branch"], action=None, format_ok=bool(row["output"].strip()))
    e00.write_json(out / "blind.json", {"entries": blind})
    e00.write_json(out / "key.json", key)
    log["blind_hashes"] = {f: e00.digest(out / f) for f in ["blind.json", "key.json"]}
    log["status"] = "OK"


def main() -> None:
    os.environ.update(HF_HUB_OFFLINE="1", TRANSFORMERS_OFFLINE="1", HF_HUB_DISABLE_TELEMETRY="1")
    path = AREA / datetime.now().astimezone().strftime("E01_pilot_frame_%Y%m%dT%H%M%S%f%z")
    path.mkdir(exist_ok=False)
    print(path.name, flush=True)
    log = dict(run_id=path.name, started_at=e00.now(), status="PLANNED")
    try:
        run(path, log)
    except BaseException as exc:
        log.update(status="FAILED", error=type(exc).__name__)
        raise
    finally:
        log["ended_at"] = e00.now()
        e00.write_json(path / "log.json", log)


if __name__ == "__main__":
    main()
