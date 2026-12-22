"""Offline E04 integration and four-arm internal pilot."""

import argparse
import gc
import hashlib
import platform
import random
import subprocess
import sys
from contextlib import nullcontext
from datetime import datetime
from importlib.metadata import version
from pathlib import Path

import yaml
from scripts.inference.e02_latency import CONFIG, verified_adapter

from domainprompt.inference import e04
from domainprompt.retrieval.e03 import AREA, Encoder, create, read, restore
from domainprompt.training.inputs import REV, ROOT, SYSTEM, check, sha

HERE = ROOT / "experiments/E04_qlora_rag/validation_v1"
TRAIN = ROOT / "experiments/E02_sft_qlora/E02_fast_20261222T093756+0700"
PREV = AREA / "20261222T145522+0700"
ARMS = ("e00", "e03", "e02", "e04")


def pins() -> dict:
    selected = TRAIN / "latency_epoch1/selected.json"
    plan = PREV / "plan.json"
    mapping = PREV / "mapping.json"
    files = {
        selected: "f683d8a1e961813b3bf554a3eb28b9ee224935f17d536903b34268a9e1ac263b",
        plan: "f3321f2c6b953705799b67eee22f69c3492731ccbe9875378bb53ab4db966c9e",
        mapping: "a33a30da37059b19694f96b8fa3eea998b1bc3523cd90adcab3051642b02bac6",
    }
    for p, d in files.items():
        check(sha(p) == d, "Pilot revision " + p.name)
    for source in (selected, plan):
        for name, d in read(source)["hashes"].items():
            check(sha(ROOT / name) == d, "Revision drift " + name)
            files[ROOT / name] = d
    lock = read(AREA / "lock.json")
    env = ROOT / "requirements/phase05-win-py311.lock"
    check(sha(env) == lock["env_lock"], "FAISS lock")
    for p in (env, Path(__file__), Path(e04.__file__), HERE / "RUN.md"):
        files[p] = sha(p)
    return {p.resolve().relative_to(ROOT).as_posix(): d for p, d in files.items()}


def init(rag: bool) -> tuple:
    import torch

    from domainprompt.inference import e02_runtime
    from domainprompt.training.qlora import verify

    hashes = pins()
    cfg = yaml.safe_load(CONFIG.read_bytes())
    pilot = yaml.safe_load(SYSTEM.read_bytes())
    dec = yaml.safe_load((ROOT / cfg["decoding"]).read_bytes())
    meta = verify(yaml.safe_load((ROOT / "configs/training/e02_long_v1.yaml").read_bytes()))
    adapter = verified_adapter(TRAIN)
    check(adapter.name == "checkpoint-01484" and torch.cuda.is_bf16_supported(), "Adapter or GPU")
    torch.manual_seed(42)
    bundle = None
    if rag:
        import faiss

        faiss.omp_set_num_threads(1)
        policy = read(AREA / "lock.json")
        enc = Encoder()
        index, parts = restore(enc, policy["manifest"])
        bundle = (enc, index, parts, policy, {p["id"]: p for p in parts})
    tok, lm = e02_runtime.load(adapter)
    check(hashlib.sha256(tok.chat_template.encode()).hexdigest() == meta["template_sha256"], "Chat")
    args = (tok, lm, pilot["system_prompt"], dec, pilot["repetition_penalty"], cfg["buckets"])
    return args, bundle, hashes


def interactive(engine: object, bundle: tuple | None, arm: str) -> None:
    print(arm.upper() + " · Ctrl+Z, Enter để thoát", file=sys.stderr)
    for line in sys.stdin:
        if not line.strip():
            continue
        try:
            text, m = e04.request(engine, line.strip(), bundle, strict=False)
        except ValueError:
            print("Kiểm tra đầu vào, ký hiệu chat và giới hạn 768 token.", file=sys.stderr)
            continue
        print(text, flush=True)
        print(
            m["status"],
            [bundle[-1][k]["locator"] for k in m["used"]],
            {k: m[k] for k in ("ttft_ms", "tpot_ms", "tps", "e2e_ms", "stop")},
            file=sys.stderr,
        )


def run(arm: str, folder: Path | None) -> None:
    import torch

    from domainprompt.inference.e02_runtime import Engine

    args, bundle, hashes = init(folder is not None or arm in ("e03", "e04"))
    model = args[1]
    if folder:
        cases = [q for q in read(AREA / "cases.json") if q["part"] == "check"]
        check(len(cases) == 24, "Study size")
        previous = {(r["case"], r["mode"]): r for r in read(PREV / "mapping.json")}
        create(
            folder / "plan.json",
            dict(
                started=datetime.now().astimezone().isoformat(),
                hashes=hashes,
                model=REV,
                tokenizer=REV,
                adapter="E02-v1/01484",
                seed=42,
                device=torch.cuda.get_device_name(),
                precision=str(model.dtype),
                mode="graph",
                driver=subprocess.check_output(
                    ["nvidia-smi", "--query-gpu=driver_version", "--format=csv,noheader"], text=True
                ).strip(),
                python=platform.python_version(),
                versions={
                    k: version(k) for k in ["torch", "transformers", "peft", "faiss-cpu", "numpy"]
                },
                batch=1,
                decoding=args[3],
                penalty=args[4],
                buckets=args[5],
            ),
        )
    peaks = {}
    rng = random.Random(42)
    outputs = []
    for enabled in [False, True] if folder else [arm in ("e02", "e04")]:
        with nullcontext() if enabled else model.disable_adapter():
            engine = Engine(*args)
            engine.setup("graph")
            if not folder:
                interactive(engine, bundle, arm)
                return
            modes = ARMS[2:] if enabled else ARMS[:2]
            for src in (None, bundle):
                e04.request(engine, "Write a title for a library reading group.", src)
            torch.cuda.reset_peak_memory_stats()
            tasks = [(q, a) for q in cases for a in modes]
            rng.shuffle(tasks)
            for q, a in tasks:
                rag = a in ("e03", "e04")
                text, m = e04.request(engine, q["prompt"], bundle if rag else None)
                ref = previous[q["id"], "e03" if rag else "base"]
                check(m["key"] == ref["key"] and m["used"] == ref["used"], "Input drift " + q["id"])
                outputs.append((text, dict(case=q["id"], arm=a, order=len(outputs) + 1, **m)))
                if len(outputs) % 8 == 0:
                    print(len(outputs), "/96", flush=True)
            peaks["adapter" if enabled else "base"] = torch.cuda.max_memory_allocated() / 2**20
            del engine
            gc.collect()
            torch.cuda.empty_cache()
    rng.shuffle(outputs)
    blind = {}
    mapping = []
    for text, row in outputs:
        key = (row["case"], text)
        row["blind"] = blind.setdefault(key, f"B{len(blind) + 1:03d}")
        mapping.append(row)
    create(folder / "blind.json", {uid: dict(case=c, text=t) for (c, t), uid in blind.items()})
    create(folder / "mapping.json", mapping)
    create(
        folder / "complete.json",
        dict(
            ended=datetime.now().astimezone().isoformat(),
            peak_mib=peaks,
            hashes={f: sha(folder / f) for f in ("plan.json", "mapping.json", "blind.json")},
        ),
    )


def main() -> None:
    import torch

    parser = argparse.ArgumentParser()
    group = parser.add_mutually_exclusive_group()
    group.add_argument("--arm", choices=ARMS, default="e04")
    group.add_argument("--evaluate", action="store_true")
    args = parser.parse_args()
    folder = None
    if args.evaluate:
        folder = HERE / datetime.now().astimezone().strftime("%Y%m%dT%H%M%S%z")
        folder.mkdir(exist_ok=False)
        print(folder.name, flush=True)
    try:
        run(args.arm, folder)
    except Exception as exc:
        if folder:
            create(folder / "error.json", dict(error=type(exc).__name__))
        if isinstance(exc, torch.OutOfMemoryError):
            raise SystemExit("CUDA OOM. Stopped without switching models.") from None
        raise


if __name__ == "__main__":
    main()
