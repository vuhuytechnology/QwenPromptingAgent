"""Measure E02-v1 and an optional bilingual post-edit on development prompts only."""

import argparse
import platform
import random
import subprocess
import sys
import time
from datetime import datetime
from importlib.metadata import version
from pathlib import Path

from scripts.inference.e04 import init

from domainprompt.inference.e04 import request
from domainprompt.optimization import bilingual
from domainprompt.retrieval.e03 import create, read
from domainprompt.training.inputs import REV, ROOT, check, sha

STUDY = ROOT / "experiments/E02_sft_qlora/DP024_bilingual_v1"
CASES = STUDY / "cases.json"
DIGEST = "a8c6fe26b858a31245e2269b7afdb3466f571b0391da88e7e2fe8964e152c11f"


def run(folder: Path | None) -> None:
    import torch

    from domainprompt.inference.e02_runtime import Engine

    args, _, hashes = init(False)
    engine = Engine(*args)
    if folder:
        check(sha(CASES) == DIGEST, "Not the registered development set")
        for p in (
            Path(__file__),
            Path(bilingual.__file__),
            CASES,
            STUDY / "RUN.md",
            ROOT / "scripts/inference/e04.py",
            ROOT / "src/domainprompt/inference/e04.py",
        ):
            hashes[p.resolve().relative_to(ROOT).as_posix()] = sha(p)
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
                precision=str(engine.model.dtype),
                mode="graph",
                driver=subprocess.check_output(
                    ["nvidia-smi", "--query-gpu=driver_version", "--format=csv,noheader"], text=True
                ).strip(),
                python=platform.python_version(),
                versions={k: version(k) for k in ["torch", "transformers", "peft", "numpy"]},
                batch=1,
                decoding=args[3],
                penalty=args[4],
                buckets=args[5],
            ),
        )
    engine.setup("graph")
    if not folder:
        for line in sys.stdin:
            if not line.strip():
                continue
            try:
                draft, stats = request(engine, line.strip(), None)
                text, status = bilingual.protect(
                    line.strip(), draft, engine.tok, stats["stop"] == "eos"
                )
                print(text, flush=True)
                print(status, file=sys.stderr)
            except ValueError:
                print("Kiểm tra giới hạn 768 token và ký hiệu chat.", file=sys.stderr)
        return
    for t in [
        "Rewrite a note for a teacher.",
        "Viết lời chào trong một câu.",
        "Suggest a heading.",
    ]:
        request(engine, t, None)
    torch.cuda.reset_peak_memory_stats()
    cases = read(CASES)
    rng = random.Random(42)
    rng.shuffle(cases)
    items = []
    measures = {}
    for i, q in enumerate(cases):
        prompt = q["prompt"]
        draft, m = request(engine, prompt, None)
        start = time.perf_counter_ns()
        edited, status = bilingual.protect(prompt, draft, engine.tok, m["stop"] == "eos")
        extra = (time.perf_counter_ns() - start) / 1e6
        count = len(engine.tok.encode(edited, add_special_tokens=False))
        check(count <= 256 or draft == edited, "Output over budget")
        measures[q["id"]] = dict(
            **m, order=i + 1, protection=status, extra_ms=extra, edited_tokens=count
        )
        items.extend([(q["id"], "base", draft), (q["id"], "guard", edited)])
        if (i + 1) % 8 == 0:
            print(i + 1, "/48", flush=True)
    rng.shuffle(items)
    blind = {}
    mapping = {}
    for k, a, t in items:
        mapping.setdefault(k, {})[a] = blind.setdefault((k, t), f"V{len(blind) + 1:02d}")
    create(folder / "blind.json", {v: dict(case=k, text=t) for (k, t), v in blind.items()})
    create(folder / "mapping.json", mapping)
    create(folder / "metrics.json", measures)
    create(
        folder / "complete.json",
        dict(
            ended=datetime.now().astimezone().isoformat(),
            peak_mib=torch.cuda.max_memory_allocated() / 2**20,
            reserved_mib=torch.cuda.max_memory_reserved() / 2**20,
            hashes={
                f: sha(folder / f)
                for f in ("plan.json", "mapping.json", "blind.json", "metrics.json")
            },
        ),
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--evaluate", action="store_true")
    dest = None
    if parser.parse_args().evaluate:
        dest = STUDY / datetime.now().astimezone().strftime("%Y%m%dT%H%M%S%z")
        dest.mkdir(exist_ok=False)
        print(dest.name, flush=True)
    try:
        run(dest)
    except Exception as exc:
        if dest:
            create(dest / "error.json", dict(error=type(exc).__name__))
        raise
