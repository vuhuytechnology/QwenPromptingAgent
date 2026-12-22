"""Measure unpadded prefill and graph-only decode against pinned v2 generation records."""

import json
import random
import time
from datetime import datetime
from pathlib import Path

import torch
import yaml
from scripts.inference.remedial_latency import CONFIG, OUT, read, stamp, write

from domainprompt.inference import e02_eval
from domainprompt.inference.e02_runtime import Engine, StaticGreedy, TokenClock, load
from domainprompt.training.inputs import ROOT, SYSTEM, check, sha, verify_split
from domainprompt.training.qlora import verify

PREVIOUS = OUT / "latency/20261222T115120+0700"


class Unpadded(StaticGreedy):
    """Use a single captured decode step and pass all real prompt tokens to prefill."""

    def run(self, ids: torch.Tensor, limit: int, clock: TokenClock, graph: bool) -> None:
        n = ids.shape[1]
        check(1 < n and n + limit <= self.history.shape[1] and limit > 0, "Token budget")
        self.history.copy_(ids[:, :1].expand_as(self.history))
        self.history[:, :n].copy_(ids)
        self.pos.fill_(n - 1)
        if not clock.accept(self.forward(n).item()):
            return
        for _ in range(1, limit):
            if graph:
                replay, result = self.graphs[1]
                replay.replay()
            else:
                result = self.forward(1)
            if not clock.accept(result.item()):
                return


@torch.inference_mode()
def run(folder: Path) -> None:
    verify_split()
    previous = read(PREVIOUS / "results.json")
    for source in [previous, read(OUT / "v2/plan.json")]:
        for file, digest in source.get("hashes", source.get("hash")).items():
            check(sha(ROOT / file) == digest, f"Changed: {file}")
    meta = verify(yaml.safe_load((ROOT / "configs/training/e02_long_v1.yaml").read_bytes()))
    all_rows = [json.loads(s) for s in (PREVIOUS / "requests.jsonl").read_bytes().splitlines()]
    cfg = previous["config"]
    check(
        e02_eval.compare(all_rows, cfg["modes"])["metrics"] == previous["metrics"],
        "Prior run changed",
    )
    base = [r for r in all_rows if r["mode"] == "generate"]
    check(len(base) == 16, "Baseline")
    pilot = yaml.safe_load(SYSTEM.read_bytes())
    decoding = yaml.safe_load((ROOT / cfg["decoding"]).read_bytes())
    best = read(OUT / "training.json")
    torch.manual_seed(cfg["seed"])
    paths = [
        Path(__file__).resolve(),
        PREVIOUS / "results.json",
        PREVIOUS / "requests.jsonl",
        folder.parent / "RUN.md",
        CONFIG,
    ]
    info = dict(
        started=stamp(),
        hashes={p.relative_to(ROOT).as_posix(): sha(p) for p in paths},
        device=torch.cuda.get_device_name(0),
        seed=cfg["seed"],
        checkpoint=best["best_step"],
    )
    start = time.perf_counter()
    tok, lm = load(ROOT / best["adapter"])
    engine = Engine(
        tok, lm, pilot["system_prompt"], decoding, pilot["repetition_penalty"], cfg["buckets"]
    )
    engine.static = Unpadded(
        lm.get_base_model(), [], decoding["total_token_budget"], pilot["repetition_penalty"]
    )
    torch.cuda.synchronize()
    info["load_seconds"] = time.perf_counter() - start
    start = time.perf_counter()
    engine.setup("graph")
    torch.cuda.synchronize()
    info["setup_seconds"] = {"decode_graph": time.perf_counter() - start}
    write(folder / "environment.json", info)
    cases = e02_eval.cases(meta, cfg["input_quantiles"])
    random.Random(cfg["seed"]).shuffle(cases)
    for c in cases[: cfg["warmup_per_mode"]]:
        engine.request(c["text"], "graph")
    trial = []
    with (folder / "requests.jsonl").open("x", encoding="utf8") as f:
        for repeat in range(cfg["repetitions"]):
            for c in cases:
                torch.cuda.synchronize()
                torch.cuda.reset_peak_memory_stats()
                _, m = engine.request(c["text"], "graph")
                m["mode"] = "decode_graph"
                check(m["input_tokens"] == c["length"], "Length drift")
                row = dict(
                    case=c["case"],
                    repeat=repeat,
                    at=stamp(),
                    peak_mib=torch.cuda.max_memory_allocated() / 2**20,
                    **m,
                )
                f.write(json.dumps(row, allow_nan=False) + "\n")
                f.flush()
                trial.append(row)
                print(
                    len(trial), c["case"], base[len(trial) - 1]["digest"] == m["digest"], flush=True
                )
    result = dict(
        info, finished=stamp(), **e02_eval.compare(base + trial, ["generate", "decode_graph"])
    )
    write(folder / "results.json", result)
    e02_eval.write_report(folder, result)


if __name__ == "__main__":
    target = PREVIOUS.parent / "prefill" / datetime.now().astimezone().strftime("%Y%m%dT%H%M%S%z")
    target.mkdir(exist_ok=False)
    try:
        run(target)
    except Exception as exc:
        write(target / "error.json", dict(at=stamp(), error=type(exc).__name__))
        raise
