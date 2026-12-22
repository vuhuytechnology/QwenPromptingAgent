"""Narrow follow-up to DP024. Only persist output for the fixed synthetic suite."""

import argparse
import random
import sys
import time
from datetime import datetime
from pathlib import Path

from scripts.inference.bilingual import STUDY
from scripts.inference.e04 import init

from domainprompt.inference.e04 import request
from domainprompt.optimization import clarify
from domainprompt.retrieval.e03 import create, read
from domainprompt.training.inputs import ROOT, check, sha

AREA = STUDY / "clarify_v1"
PARENT = STUDY / "20261222T151823+0700"


def run(folder: Path | None) -> None:
    import torch

    from domainprompt.inference.e02_runtime import Engine

    args, _, hashes = init(False)
    engine = Engine(*args)
    if folder:
        plan = read(PARENT / "plan.json")
        check(
            sha(PARENT / "plan.json") == read(PARENT / "complete.json")["hashes"]["plan.json"]
            and all(plan["hashes"][k] == v for k, v in hashes.items()),
            "Parent",
        )
        check(
            sha(AREA / "cases.json")
            == "f406bea442a7988d6fb7694a88d71fee276e1b0266954b6639c963787e8b8d8c",
            "Study",
        )
        for p in (
            AREA / "cases.json",
            AREA / "RUN.md",
            Path(clarify.__file__),
            Path(__file__),
            PARENT / "plan.json",
        ):
            hashes[p.resolve().relative_to(ROOT).as_posix()] = sha(p)
        create(
            folder / "plan.json",
            dict(
                started=datetime.now().astimezone().isoformat(),
                hashes=hashes,
                device=torch.cuda.get_device_name(),
                torch=torch.__version__,
                config_from=PARENT.relative_to(ROOT).as_posix() + "/plan.json",
            ),
        )
    engine.setup("graph")
    if not folder:
        for line in sys.stdin:
            if not line.strip():
                continue
            try:
                text, m = request(engine, line.strip(), None)
                out, why = clarify.checked(line.strip(), text, engine.tok)
                if not out or m["stop"] != "eos":
                    print(
                        "Đã giữ lại đầu ra để kiểm tra. Không gửi dữ liệu riêng tư.",
                        file=sys.stderr,
                    )
                else:
                    print(out, flush=True)
                    print(why, file=sys.stderr)
            except ValueError:
                print("Kiểm tra ký hiệu chat và độ dài đầu vào.", file=sys.stderr)
        return
    for t in [
        "Rewrite a note for a teacher.",
        "Viết lời chào trong một câu.",
        "Suggest a heading.",
    ]:
        request(engine, t, None)
    torch.cuda.reset_peak_memory_stats()
    cases = read(AREA / "cases.json")
    rng = random.Random(42)
    rng.shuffle(cases)
    items = []
    metrics = {}
    for q in cases:
        draft, m = request(engine, q["prompt"], None)
        start = time.perf_counter_ns()
        out, why = clarify.checked(q["prompt"], draft, engine.tok)
        metrics[q["id"]] = dict(
            **m, extra_ms=(time.perf_counter_ns() - start) / 1e6, status_check=why
        )
        items.extend([(q["id"], "base", draft), (q["id"], "checked", out)])
    rng.shuffle(items)
    blind = {}
    mapping = {}
    for k, a, t in items:
        mapping.setdefault(k, {})[a] = blind.setdefault((k, t), f"T{len(blind) + 1:02d}")
    create(folder / "blind.json", {v: dict(case=k, text=t) for (k, t), v in blind.items()})
    create(folder / "mapping.json", mapping)
    create(folder / "metrics.json", metrics)
    create(
        folder / "complete.json",
        dict(
            ended=datetime.now().astimezone().isoformat(),
            peak_mib=torch.cuda.max_memory_allocated() / 2**20,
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
        dest = AREA / datetime.now().astimezone().strftime("%Y%m%dT%H%M%S%z")
        dest.mkdir(exist_ok=False)
        print(dest.name, flush=True)
    try:
        run(dest)
    except Exception as exc:
        if dest:
            create(dest / "error.json", dict(error=type(exc).__name__))
        raise
