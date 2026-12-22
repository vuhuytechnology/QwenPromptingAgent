"""Local Qwen base with optional FAISS context. No adapter or external services."""

import argparse
import hashlib
import json
import platform
import random
import sys
import time
from datetime import datetime
from pathlib import Path
from typing import Any

import yaml

from domainprompt.retrieval import context, e03
from domainprompt.retrieval.e03 import AREA, STORE, Encoder, accept, create, read, restore, search
from domainprompt.training.inputs import BASE, REV, ROOT, SYSTEM, check, sha


def init() -> tuple:
    import faiss
    import torch
    from transformers import AutoModelForCausalLM, AutoTokenizer, GenerationConfig

    from domainprompt.training.qlora import verify

    torch.manual_seed(42)
    faiss.omp_set_num_threads(1)
    meta = verify(yaml.safe_load((ROOT / "configs/training/e02_long_v1.yaml").read_bytes()))
    lock = read(AREA / "lock.json")
    check(
        sha(AREA / "RUN.md") == lock["protocol"] and sha(AREA / "cases.json") == lock["cases"],
        "Study drift",
    )
    enc = Encoder()
    index, parts = restore(enc, lock["manifest"])
    tok = AutoTokenizer.from_pretrained(BASE, local_files_only=True, trust_remote_code=False)
    check(
        hashlib.sha256(tok.chat_template.encode()).hexdigest() == meta["template_sha256"],
        "Template",
    )
    model = (
        AutoModelForCausalLM.from_pretrained(
            BASE,
            local_files_only=True,
            trust_remote_code=False,
            use_safetensors=True,
            dtype=torch.bfloat16,
            attn_implementation="sdpa",
        )
        .to("cuda")
        .eval()
    )
    cfg = yaml.safe_load(SYSTEM.read_bytes())
    check(cfg["repetition_penalty"] == 1.1, "Penalty changed")
    opts = GenerationConfig(
        do_sample=False,
        num_beams=1,
        use_cache=True,
        pad_token_id=tok.pad_token_id,
        eos_token_id=model.generation_config.eos_token_id,
        max_new_tokens=256,
        repetition_penalty=1.1,
    )
    return enc, index, parts, lock, tok, model, cfg["system_prompt"], opts


def generate(tok: Any, model: Any, opts: Any, chats: list) -> tuple:
    import torch

    sequences = [
        tok.apply_chat_template(c, tokenize=True, add_generation_prompt=True) for c in chats
    ]
    size = max(map(len, sequences))
    check(size <= 768, "Input budget")
    ids = torch.full((len(chats), size), tok.pad_token_id, dtype=torch.long, device="cuda")
    mask = torch.zeros_like(ids)
    for i, x in enumerate(sequences):
        ids[i, -len(x) :] = torch.tensor(x, device="cuda")
        mask[i, -len(x) :] = 1
    torch.cuda.synchronize()
    start = time.perf_counter()
    with torch.inference_mode():
        results = model.generate(input_ids=ids, attention_mask=mask, generation_config=opts)
    torch.cuda.synchronize()
    seconds = time.perf_counter() - start
    out = []
    for tail in results[:, size:].tolist():
        last = next((i for i, k in enumerate(tail) if k in opts.eos_token_id), len(tail))
        text = tok.decode(tail[:last], skip_special_tokens=True, clean_up_tokenization_spaces=False)
        out.append(dict(text=text, tokens=last, eos=last < len(tail)))
    return out, seconds


def interactive() -> None:
    enc, index, parts, lock, tok, model, system, opts = init()
    lookup = {v["id"]: v for v in parts}
    print("E03 · thử nghiệm cục bộ · nhập một yêu cầu mỗi dòng", file=sys.stderr)
    for prompt in sys.stdin:
        prompt = prompt.strip()
        if not prompt:
            continue
        try:
            context.compose(tok, system, prompt, [])
            refs = []
            if len(enc.tok.encode("query: " + prompt)) <= 512:
                found = search(index, parts, enc.encode([prompt]))
                refs = accept(found, lock)
            chat, used, _, _ = context.compose(tok, system, prompt, [lookup[k] for k in refs])
        except ValueError:
            print("Đầu vào không hợp lệ hoặc vượt 768 token.", file=sys.stderr)
            continue
        results, _ = generate(tok, model, opts, [chat])
        print(results[0]["text"], flush=True)
        print([lookup[k]["locator"] for k in used] or "Không dùng nguồn bổ sung.", file=sys.stderr)
        if not results[0]["eos"]:
            print("Đầu ra đạt giới hạn 256 token.", file=sys.stderr)


def evaluate(folder: Path) -> None:
    import subprocess
    from importlib.metadata import version

    import torch

    started = datetime.now().astimezone().isoformat()
    enc, index, parts, lock, tok, model, system, opts = init()
    # Only local synthetic cases pinned in the protocol may have their outputs saved.
    cases = [q for q in read(AREA / "cases.json") if q["part"] == "check"]
    check(
        len(cases) == 24
        and sha(AREA / "cases.json")
        == "28af521cc7ed29f93847bfeaf2f3cd9b94fee30def4bd8dc31f05b3426d32eb5",
        "Study input",
    )
    expected = read(AREA / "check.json")["retrieved"]
    lookup = {v["id"]: v for v in parts}
    inputs = {}
    mapping = []
    for q in cases:
        hits = search(index, parts, enc.encode([q["prompt"]]))
        selected = accept(hits, lock)
        check(selected == expected[q["id"]], "Retrieval changed")
        oracle = [k + ":0" for k in q["relevant"]]
        for arm, refs in [("base", []), ("e03", selected), ("oracle", oracle)]:
            chat, used, n, c = context.compose(tok, system, q["prompt"], [lookup[k] for k in refs])
            key = hashlib.sha256(json.dumps(chat, ensure_ascii=False).encode()).hexdigest()
            inputs[key] = (n, chat)
            mapping.append(
                dict(case=q["id"], mode=arm, used=used, requested=refs, count=n, context=c, key=key)
            )
    files = [
        Path(__file__),
        Path(context.__file__),
        Path(e03.__file__),
        SYSTEM,
        AREA / "check.json",
        AREA / "lock.json",
        AREA / "cases.json",
        AREA / "RUN.md",
        STORE / "manifest.json",
    ]
    plan = dict(
        started=started,
        seed=42,
        model=REV,
        tokenizer=REV,
        adapter=None,
        config=opts.to_diff_dict(),
        device=torch.cuda.get_device_name(),
        precision=str(model.dtype),
        python=platform.python_version(),
        versions={k: version(k) for k in ["torch", "transformers", "faiss-cpu"]},
        driver=subprocess.check_output(
            ["nvidia-smi", "--query-gpu=driver_version", "--format=csv,noheader"], text=True
        ).strip(),
        hashes={p.resolve().relative_to(ROOT).as_posix(): sha(p) for p in files},
        batch=8,
        unique=len(inputs),
        comparisons=len(mapping),
    )
    create(folder / "plan.json", plan)
    generate(
        tok,
        model,
        opts,
        [context.compose(tok, system, "List three ways to arrange library books.", [])[0]],
    )
    torch.cuda.reset_peak_memory_stats()
    order = list(inputs)
    random.Random(42).shuffle(order)
    order.sort(key=lambda k: inputs[k][0], reverse=True)
    elapsed = []
    outputs = {}
    for i in range(0, len(order), 8):
        keys = order[i : i + 8]
        responses, sec = generate(tok, model, opts, [inputs[k][1] for k in keys])
        outputs.update(zip(keys, responses, strict=True))
        elapsed.append(sec)
        print(len(outputs), len(order), round(sec, 3), flush=True)
    rng = random.Random(42)
    rng.shuffle(mapping)
    blind = {}
    for row in mapping:
        ob = outputs[row["key"]]
        uid = next(
            (k for k, v in blind.items() if v["case"] == row["case"] and v["text"] == ob["text"]),
            None,
        )
        if uid is None:
            uid = f"B{len(blind) + 1:02d}"
            blind[uid] = dict(case=row["case"], text=ob["text"])
        row.update(blind=uid, eos=ob["eos"], tokens=ob["tokens"])
    create(folder / "blind.json", blind)
    create(folder / "mapping.json", mapping)
    create(
        folder / "complete.json",
        dict(
            ended=datetime.now().astimezone().isoformat(),
            batch_seconds=elapsed,
            peak_mib=torch.cuda.max_memory_allocated() / 2**20,
            hashes={n: sha(folder / n) for n in ("blind.json", "mapping.json", "plan.json")},
        ),
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--evaluate", action="store_true")
    if parser.parse_args().evaluate:
        dest = AREA / datetime.now().astimezone().strftime("%Y%m%dT%H%M%S%z")
        dest.mkdir(exist_ok=False)
        try:
            evaluate(dest)
        except Exception as exc:
            create(dest / "error.json", dict(error=type(exc).__name__))
            raise
    else:
        interactive()
