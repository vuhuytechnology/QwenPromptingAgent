"""Development-only DP-018. Common decoding, explicit adapter control, anonymous outputs."""

import hashlib
import json
import platform
import random
import secrets
import subprocess
from contextlib import nullcontext
from datetime import datetime
from importlib.metadata import version
from pathlib import Path

import yaml
from scripts.inference import e00, e01, e01_frame
from scripts.inference.e02_latency import epoch_ready, verified_adapter, write

from domainprompt.inference import e02_runtime
from domainprompt.prompting.e01 import preflight, validate_cases
from domainprompt.training.inputs import PIN, REV, ROOT, check, sha
from domainprompt.training.qlora import verify

OUT = ROOT / "experiments/E02_sft_qlora/DP018_pilot_v1"
DEV = OUT / "development.json"
LOCK = ROOT / "prompts/e01_pilot.lock.json"
TRAIN = ROOT / "experiments/E02_sft_qlora/E02_fast_20261222T093756+0700"
LABELS = ("E00", "E01", "E02")


def read(path: Path) -> dict:
    return json.loads(path.read_bytes())


def now() -> str:
    return datetime.now().astimezone().isoformat(timespec="seconds")


def prepare() -> tuple:
    lock = read(LOCK)
    check(
        lock["status"] == "pilot_only"
        and lock["use"] == "development"
        and lock["revision"] == lock["tokenizer_revision"] == REV
        and lock["id"] == "e01-frame-v2/framed_few",
        "Development lock",
    )
    for name, digest in {**lock["config_files"], **lock["code"]}.items():
        check(sha(ROOT / name) == digest, "Pilot drift " + name)
    config, decoding, pilot, short, bases, meta = e01.settings()
    check(
        meta["data_sha256"] == lock["pilot_sha256"] and meta["active"] and "few" in bases,
        "Pilot unavailable",
    )
    dev = read(DEV)
    main = short + dev["long"]
    validate_cases(main)
    check(len(main) == 32 and len(dev["controls"]) == 16, "Case count")
    frame = yaml.safe_load(e01_frame.FRAME.read_bytes())
    chat = {}
    for c in main:
        uid = c["id"]
        ref = "A-" + c["lang"]
        final = dict(role="user", content=c["prompt"])
        plain = bases["E00"][ref][:-1] + [final]
        few = e01_frame.wrap(bases["few"][ref][:-1] + [final], frame[c["lang"]])
        chat[uid] = {"E00": plain, "E01": few, "E02": plain}
    template = e00.fingerprint(
        dict(pattern=frame, vi=chat["A-vi"]["E01"][:-1], en=chat["A-en"]["E01"][:-1])
    )
    check(template == lock["template_sha256"], "E01 template mismatch")
    for c in dev["controls"]:
        neutral = [
            dict(role="system", content="You are a helpful assistant."),
            dict(role="user", content=c["prompt"]),
        ]
        chat[c["id"]] = {"E00": neutral, "E02": neutral}
    check(len(chat) == 48, "Duplicate case ID")
    return chat, config, decoding, pilot, lock


def run(dest: Path) -> None:
    import torch
    from transformers import GenerationConfig

    chats, config, decoding, pilot, lock = prepare()
    check(epoch_ready(TRAIN), "Training incomplete")
    adapter = verified_adapter(TRAIN)
    verify(yaml.safe_load((ROOT / "configs/training/e02_long_v1.yaml").read_bytes()))
    audit = read(OUT / "overlap.json")
    check(
        audit["dev_sha256"] == sha(DEV)
        and audit["pilot_sha256"] == lock["pilot_sha256"]
        and audit["train_sha256"] == sha(ROOT / "data/splits/e02-long-v1/train.jsonl")
        and set(audit["matches"]) == set(chats)
        and not any(v["exact_reference"] for v in audit["matches"].values()),
        "Overlap inputs",
    )
    seed = config["seed"]
    torch.manual_seed(seed)
    tok, model = e02_runtime.load(adapter)
    check(
        hashlib.sha256(tok.chat_template.encode()).hexdigest() == lock["chat_template_sha256"],
        "Tokenizer mismatch",
    )
    opts = GenerationConfig(
        do_sample=False,
        num_beams=1,
        use_cache=True,
        eos_token_id=model.generation_config.eos_token_id,
        pad_token_id=tok.pad_token_id,
        max_new_tokens=decoding["max_new_tokens"],
        repetition_penalty=pilot["repetition_penalty"],
    )
    lengths = {
        uid: {k: preflight(tok, v, decoding["max_input_tokens"]) for k, v in arms.items()}
        for uid, arms in chats.items()
    }
    paths = [
        Path(__file__).resolve(),
        Path(e02_runtime.__file__),
        DEV,
        LOCK,
        OUT / "overlap.json",
        OUT / "RUN.md",
        adapter / "adapter_model.safetensors",
        adapter / "adapter_config.json",
        ROOT / "requirements/phase04-win-py311.lock",
        ROOT / "scripts/inference/e02_latency.py",
    ]
    write(
        dest / "plan.json",
        dict(
            started=now(),
            seed=seed,
            model=REV,
            tokenizer=REV,
            split=PIN,
            template=lock["template_sha256"],
            adapter=adapter.name,
            hashes={p.relative_to(ROOT).as_posix(): sha(p) for p in paths},
            device=torch.cuda.get_device_name(0),
            cuda=torch.version.cuda,
            os=platform.platform(),
            driver=subprocess.check_output(
                ["nvidia-smi", "--query-gpu=driver_version", "--format=csv,noheader"], text=True
            ).strip(),
            packages={k: version(k) for k in ["torch", "peft", "transformers", "accelerate"]},
            python=platform.python_version(),
            precision=str(model.dtype),
            options=opts.to_diff_dict(),
            lengths=lengths,
            rubric="E01 classify + additions",
            downstream=None,
        ),
    )
    # Save the random arm key separately. Never expose branch or timing to the reviewer.
    key = {}
    order = list(chats)
    random.Random(seed).shuffle(order)
    deck = secrets.SystemRandom()
    with torch.inference_mode(), (dest / "blind.jsonl").open("x", encoding="utf8") as blind:
        for i, uid in enumerate(order):
            arms = list(chats[uid])
            deck.shuffle(arms)
            for arm in arms:
                ctx = model.disable_adapter() if arm != "E02" else nullcontext()
                with ctx:
                    layers = [m for m in model.modules() if hasattr(m, "lora_A")]
                    check(
                        len(layers) == 112
                        and all(m.disable_adapters == (arm != "E02") for m in layers),
                        "Adapter state",
                    )
                    row = e01.measure(torch, model, tok, opts, chats[uid][arm], uid, 768)
                check(row["input_tokens"] == lengths[uid][arm], "Changed input")
                code = f"R{len(key) + 1:03}"
                answer = row.pop("output")
                key[code] = dict(
                    branch=arm, **row, sha256=hashlib.sha256(answer.encode()).hexdigest()
                )
                blind.write(
                    json.dumps(dict(id=code, case=uid, text=answer), ensure_ascii=False) + "\n"
                )
                blind.flush()
            write(dest / "key.json", key)
            write(
                dest / "progress.json",
                dict(at=now(), completed=i + 1, requests=len(key), total=128, status="running"),
            )
            print(now(), i + 1, len(key), flush=True)
    check(len(key) == 128, "Missing outputs")
    write(
        dest / "progress.json",
        dict(
            at=now(),
            completed=48,
            requests=len(key),
            status="completed",
            hashes={n: sha(dest / n) for n in ["key.json", "blind.jsonl", "plan.json"]},
        ),
    )


def main() -> None:
    dest = OUT / datetime.now().astimezone().strftime("%Y%m%dT%H%M%S%z")
    dest.mkdir(exist_ok=False)
    print(dest.name, flush=True)
    try:
        run(dest)
    except Exception as exc:
        write(dest / "failure.json", dict(at=now(), error=type(exc).__name__))
        raise


if __name__ == "__main__":
    main()
