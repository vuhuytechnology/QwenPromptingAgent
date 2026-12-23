"""Three-arm blind eval (A=E02-v1, B=pilot-00080, C=weighted) + 242-prompt regression w/ v2."""

import argparse
import gc
import json
import platform
import random
import subprocess
import time
from datetime import datetime
from importlib.metadata import version
from pathlib import Path

import yaml
from scripts.inference.e04 import init

from domainprompt.inference.e04 import request
from domainprompt.optimization import privacy_filter, privacy_filter_v2
from domainprompt.retrieval.e03 import create, read
from domainprompt.training.inputs import REV, ROOT, SYSTEM, check, sha

STUDY = ROOT / "experiments/E02_sft_qlora/implicit_sft_weighting_v1"
DATA_DIR = STUDY / "data"
EVAL_MANIFEST = STUDY / "eval_manifest.json"
EVAL_96 = DATA_DIR / "eval_24_families.jsonl"

PILOT_EVAL = (
    ROOT / "experiments/E02_sft_qlora/implicit_sft_pilot_v1/eval_20261222T171853+0700"
)
PILOT_DATA_96 = (
    ROOT / "experiments/E02_sft_qlora/implicit_sft_pilot_v1/data/eval_24_families.jsonl"
)
ADAPTER_A = ROOT / "models/checkpoints/E02_fast_20261222T093756+0700/checkpoint-01484"
ADAPTER_B = ROOT / "models/checkpoints/implicit_sft_pilot_v1_20261222T171418+0700/checkpoint-00080"


def generate_for_adapter(
    adapter_path: Path,
    label: str,
    eval_prompts: list[dict],
    reg_prompts: list[dict],
    e00_system: str,
    dec: dict,
    penalty: float,
    buckets: list[int],
) -> tuple[dict[str, dict], dict[str, dict], float]:
    import torch

    from domainprompt.inference import e02_runtime
    from domainprompt.inference.e02_runtime import Engine

    tok, lm = e02_runtime.load(adapter_path)
    engine = Engine(tok, lm, e00_system, dec, penalty, buckets)
    engine.setup("graph")
    for warm in ("Rewrite a note.", "Viết một câu chào.", "Suggest a title."):
        request(engine, warm, None)
    torch.cuda.reset_peak_memory_stats()

    eval_out: dict[str, dict] = {}
    t0 = time.perf_counter()
    for idx, q in enumerate(eval_prompts, start=1):
        txt, m = request(engine, q["prompt"], None)
        eval_out[q["id"]] = dict(
            text=txt,
            input_tokens=m["input_tokens"],
            output_tokens=m["output_tokens"],
            stop=m["stop"],
            ttft_ms=m["ttft_ms"],
            e2e_ms=m["e2e_ms"],
            tps=m["tps"],
            filter_old=privacy_filter.filter_old_privacy(txt)[1],
            filter_v1=privacy_filter.filter_new_privacy(txt)[1],
            filter_v2=privacy_filter_v2.filter_privacy_v2(txt)[1],
        )
        if idx % 24 == 0 or idx == len(eval_prompts):
            el = time.perf_counter() - t0
            print(f"[{label} eval {idx:02d}/{len(eval_prompts)}] elapsed={el:.1f}s", flush=True)

    reg_out: dict[str, dict] = {}
    if reg_prompts:
        t1 = time.perf_counter()
        for idx, q in enumerate(reg_prompts, start=1):
            txt, m = request(engine, q["prompt"], None)
            reg_out[q["id"]] = dict(
                text=txt,
                output_tokens=m["output_tokens"],
                stop=m["stop"],
                e2e_ms=m["e2e_ms"],
                filter_old=privacy_filter.filter_old_privacy(txt)[1],
                filter_v1=privacy_filter.filter_new_privacy(txt)[1],
                filter_v2=privacy_filter_v2.filter_privacy_v2(txt)[1],
            )
            if idx % 48 == 0 or idx == len(reg_prompts):
                el = time.perf_counter() - t1
                print(
                    f"[{label} reg  {idx:03d}/{len(reg_prompts)}] elapsed={el:.1f}s", flush=True
                )

    peak_mib = float(torch.cuda.max_memory_allocated() / 2**20)
    del engine, lm, tok
    gc.collect()
    torch.cuda.empty_cache()
    return eval_out, reg_out, peak_mib


def load_eval_prompts() -> list[dict]:
    return [json.loads(line) for line in EVAL_96.read_text("utf-8").splitlines() if line.strip()]


def load_regression_242() -> tuple[list[dict], dict[str, dict], dict[str, dict]]:
    """Combine 96 old pilot prompts + 146 IND/FUP/P7 prompts, reusing locked A/B outputs."""
    old_96_meta = {
        r["id"]: r
        for line in PILOT_DATA_96.read_text("utf-8").splitlines()
        if line.strip() and (r := json.loads(line))
    }
    old_96_raw = read(PILOT_EVAL / "raw_outputs.json")
    old_146_reg = read(PILOT_EVAL / "regression_outputs.json")

    prompts: list[dict] = []
    ab_a: dict[str, dict] = {}
    ab_b: dict[str, dict] = {}

    for r in old_96_raw:
        cid = r["id"]
        rid = f"PILOT-{cid}"
        meta = old_96_meta[cid]
        prompts.append(
            dict(
                id=rid,
                source="implicit_sft_pilot_v1",
                orig_id=cid,
                subtype=f"pilot_{r['state']}",
                domain=r["domain"],
                lang=r["lang"],
                prompt=meta["prompt"],
            )
        )
        ab_a[rid] = r["arms"]["E02_v1"]
        ab_b[rid] = r["arms"]["CAND"]

    for r in old_146_reg:
        rid = r["id"]
        prompts.append(
            dict(
                id=rid,
                source=r["source"],
                orig_id=r["orig_id"],
                subtype=r["subtype"],
                domain=r["domain"],
                lang=r["lang"],
                prompt=r["prompt"],
            )
        )
        ab_a[rid] = r["E02_v1"]
        ab_b[rid] = r["CAND"]

    check(len(prompts) == 242, f"Expected 242 regression prompts, got {len(prompts)}")
    return prompts, ab_a, ab_b


def run(train_dir_name: str) -> Path:
    import torch

    train_dir = STUDY / train_dir_name
    training = read(train_dir / "training.json")
    check(training["status"] == "completed", "Training did not complete cleanly")
    adapter_c = ROOT / training["adapter"]
    check(
        sha(adapter_c / "adapter_model.safetensors") == training["adapter_sha256"],
        "Adapter C SHA drift",
    )
    em = read(EVAL_MANIFEST)
    for rel, expected in em["files"].items():
        check(sha(ROOT / rel) == expected, f"Eval manifest drift: {rel}")

    pilot_summary = read(PILOT_EVAL / "summary.json")
    check(
        sha(PILOT_EVAL / "raw_outputs.json") == pilot_summary["hashes"]["raw_outputs_sha256"],
        "Locked pilot raw_outputs.json drift",
    )

    args, _, init_hashes = init(False)
    e00_system = yaml.safe_load(SYSTEM.read_bytes())["system_prompt"]
    dec, penalty, buckets = args[3], args[4], args[5]
    del args
    gc.collect()
    torch.cuda.empty_cache()

    eval_prompts = load_eval_prompts()
    check(len(eval_prompts) == 96, f"Expected 96 WGT prompts, got {len(eval_prompts)}")
    reg_prompts, reg_a, reg_b = load_regression_242()

    ts = datetime.now().astimezone().strftime("%Y%m%dT%H%M%S%z")
    folder = STUDY / f"eval_{ts}"
    folder.mkdir(parents=True, exist_ok=False)
    print(f"Eval folder: {folder}", flush=True)

    create(
        folder / "plan.json",
        dict(
            study="implicit_sft_weighting_v1",
            started=datetime.now().astimezone().isoformat(),
            train_dir=train_dir.relative_to(ROOT).as_posix(),
            adapter_A=ADAPTER_A.relative_to(ROOT).as_posix(),
            adapter_A_sha256=sha(ADAPTER_A / "adapter_model.safetensors"),
            adapter_B=ADAPTER_B.relative_to(ROOT).as_posix(),
            adapter_B_sha256=sha(ADAPTER_B / "adapter_model.safetensors"),
            adapter_C=adapter_c.relative_to(ROOT).as_posix(),
            adapter_C_sha256=sha(adapter_c / "adapter_model.safetensors"),
            privacy_filter_v2_sha256=sha(
                ROOT / "src/domainprompt/optimization/privacy_filter_v2.py"
            ),
            system_prompt_sha256=sha(SYSTEM),
            model=REV,
            seed=42,
            rag=False,
            precision="bfloat16",
            mode="graph",
            penalty=penalty,
            decoding=dec,
            buckets=buckets,
            device=torch.cuda.get_device_name(0),
            driver=subprocess.check_output(
                ["nvidia-smi", "--query-gpu=driver_version", "--format=csv,noheader"], text=True
            ).strip(),
            python=platform.python_version(),
            versions={k: version(k) for k in ("torch", "transformers", "peft", "numpy")},
            hashes=init_hashes,
        ),
    )

    rng = random.Random(42)
    eval_order = list(eval_prompts)
    rng.shuffle(eval_order)

    ev_a, _, peak_a = generate_for_adapter(
        ADAPTER_A, "A:E02-v1", eval_order, [], e00_system, dec, penalty, buckets
    )
    ev_b, _, peak_b = generate_for_adapter(
        ADAPTER_B, "B:pilot-80", eval_order, [], e00_system, dec, penalty, buckets
    )
    ev_c, reg_c, peak_c = generate_for_adapter(
        adapter_c, "C:weighted", eval_order, reg_prompts, e00_system, dec, penalty, buckets
    )

    raw_eval = []
    triples = []
    for q in eval_prompts:
        cid = q["id"]
        raw_eval.append(
            dict(
                id=cid,
                family_id=q["family_id"],
                domain=q["domain"],
                state=q["state"],
                lang=q["lang"],
                arms=dict(A=ev_a[cid], B=ev_b[cid], C=ev_c[cid]),
            )
        )
        triples.append((cid, "A", ev_a[cid]["text"]))
        triples.append((cid, "B", ev_b[cid]["text"]))
        triples.append((cid, "C", ev_c[cid]["text"]))

    rng.shuffle(triples)
    blind_map: dict[tuple[str, str], str] = {}
    mapping: dict[str, dict[str, str]] = {}
    for cid, arm, text in triples:
        uid = blind_map.setdefault((cid, text), f"W{len(blind_map) + 1:03d}")
        mapping.setdefault(cid, {})[arm] = uid

    blind_json = {uid: dict(case=cid, text=text) for (cid, text), uid in blind_map.items()}
    reg_rows = [
        dict(
            id=q["id"],
            source=q["source"],
            orig_id=q["orig_id"],
            subtype=q["subtype"],
            domain=q["domain"],
            lang=q["lang"],
            prompt=q["prompt"],
            A=reg_a[q["id"]],
            B=reg_b[q["id"]],
            C=reg_c[q["id"]],
        )
        for q in reg_prompts
    ]

    create(folder / "blind.json", blind_json)
    create(folder / "mapping.json", mapping)
    create(folder / "raw_outputs.json", raw_eval)
    create(folder / "regression_outputs.json", reg_rows)
    create(
        folder / "complete.json",
        dict(
            ended=datetime.now().astimezone().isoformat(),
            eval_prompts=len(eval_prompts),
            eval_arm_outputs=len(triples),
            unique_blind_items=len(blind_json),
            regression_prompts=len(reg_rows),
            peak_mib_A=peak_a,
            peak_mib_B=peak_b,
            peak_mib_C=peak_c,
            hashes={
                f: sha(folder / f)
                for f in (
                    "plan.json",
                    "blind.json",
                    "mapping.json",
                    "raw_outputs.json",
                    "regression_outputs.json",
                )
            },
        ),
    )
    print(
        f"EVAL DONE: {folder.name} | 96 WGT ({len(blind_json)} unique blind) | "
        f"{len(reg_rows)} reg | peak A={peak_a:.1f} B={peak_b:.1f} C={peak_c:.1f} MiB",
        flush=True,
    )
    return folder


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--train-dir", required=True)
    args = parser.parse_args()
    run(args.train_dir)


if __name__ == "__main__":
    main()
