"""Validation-only matched free generation for E02-v1. No text is persisted."""

import hashlib
import json
import re
import time
import unicodedata
from collections import Counter, defaultdict
from datetime import datetime
from pathlib import Path

import torch
import yaml
from scripts.evaluation import e02_holdout as hold
from transformers import GenerationConfig, LogitsProcessorList, RepetitionPenaltyLogitsProcessor

from domainprompt.inference import e02_runtime
from domainprompt.training.inputs import PIN, REV, ROOT, SPLIT, SYSTEM, check, sha, verify_split
from domainprompt.training.qlora import verify

OUT = ROOT / "experiments/E02_sft_qlora/E02_validation_penalty_20261222T142248+0700"
FACTORS = (1.1, 1.05, 1.0)


class GroupPenalties:
    """Apply independent HF processors to equal-size blocks of the same inputs."""

    def __init__(self) -> None:
        self.functions = [RepetitionPenaltyLogitsProcessor(x) if x != 1 else None for x in FACTORS]

    def __call__(self, input_ids: torch.Tensor, scores: torch.Tensor) -> torch.Tensor:
        check(len(input_ids) == len(scores) and len(scores) % len(FACTORS) == 0, "Group size")
        for f, ids, part in zip(self.functions, input_ids.chunk(3), scores.chunk(3), strict=True):
            if f is not None:
                value = f(ids, part)
                if value is not part:
                    part.copy_(value)
        return scores


def select(index: dict) -> dict:
    groups = defaultdict(list)
    for gid, x in index.items():
        if x["split"] == "validation":
            digest = hashlib.sha256(f"42|validation|{gid}".encode()).hexdigest()
            groups[x["domain"], x["band"], x["action"]].append((digest, gid))
    check(len(groups) == 32 and all(len(v) >= 2 for v in groups.values()), "Coverage")
    return {
        gid: "AB"[k] for bucket in groups.values() for k, (_, gid) in enumerate(sorted(bucket)[:2])
    }


def words(text: str) -> list[str]:
    return re.findall(r"\w+", unicodedata.normalize("NFC", text).casefold())


def repeats(text: str) -> tuple:
    pieces = Counter(tuple(words(p)) for p in re.split(r"[.!?。！？\n]+", text))
    lines = {p for p, n in pieces.items() if len(p) >= 4 and n >= 2}
    w = words(text)
    loops = set()
    for size in range(1, min(len(w) // 3, 12) + 1):
        for j in range(len(w) - 3 * size + 1):
            q = w[j : j + size]
            if w[j + size : j + 3 * size] == q * 2:
                loops.add(tuple(q))
    grams = Counter(tuple(w[j : j + 4]) for j in range(len(w) - 3))
    return lines, loops, grams


def signals(prompt: str, target: str, response: str, action: str) -> dict:
    original, ref, out = [set(re.findall(r"\d+", t)) for t in [prompt, target, response]]
    must = original & ref
    a, b, c = map(repeats, (prompt, target, response))
    return dict(
        empty=not response.strip(),
        q_error=response.rstrip().endswith("?") != (action == "clarify"),
        numeric=bool(must),
        missing=bool(must - out),
        added=bool(out - original - ref),
        sentence=bool(c[0] - a[0] - b[0]),
        loop=bool(c[1] - a[1] - b[1]),
        repeat4=any(n > max(1, a[2][key], b[2][key]) for key, n in c[2].items()),
        text_match=response.split() == target.split(),
    )


@torch.inference_mode()
def run(folder: Path) -> None:
    started = time.monotonic()
    index = verify_split()
    meta = verify(yaml.safe_load((ROOT / "configs/training/e02_long_v1.yaml").read_bytes()))
    groups = select(index)
    old = hold.RUN_DIR / "gen_validation_v1.csv"
    old_status = json.loads((hold.RUN_DIR / "status.json").read_bytes())
    check(sha(old) == old_status["stages"]["gen_validation_v1"]["sha256"], "Old results")
    prev = {(x["group_id"], x["lang"]): x["gen_tokens_sha256"] for x in hold.read_csv_rows(old)}
    check(
        len(prev) == 64 and {k[0] for k in prev} == {k for k, v in groups.items() if v == "A"},
        "Cohort drift",
    )
    adapter = hold.ADAPTERS["v1"]
    weights = adapter / "adapter_model.safetensors"
    config = adapter / "adapter_config.json"
    check(
        sha(weights) == hold.EXPECTED_ADAPTER_SHA["v1"]
        and sha(config) == "99a18a347fb318f5d0a1d8296a62c44ec293eaac99e0520c83eb1ee26d62a4aa",
        "Adapter drift",
    )
    torch.manual_seed(42)
    paths = [
        Path(__file__).resolve(),
        Path(hold.__file__),
        Path(e02_runtime.__file__),
        old,
        weights,
        config,
        OUT / "RUN.md",
        SYSTEM,
        SPLIT / "validation.jsonl",
        SPLIT / "assignment.jsonl",
        hold.LOCK_FILE,
    ]
    info = dict(
        at=hold.now(),
        revision=REV,
        tokenizer=REV,
        manifest=PIN,
        seed=42,
        hardware=hold.gather_hardware_info(),
        batch=24,
        precision="BF16 + FP32 LoRA",
        factors=FACTORS,
        hashes={x.relative_to(ROOT).as_posix(): sha(x) for x in paths},
    )
    hold.write_json_atomic(folder / "plan.json", info)
    tok, model = e02_runtime.load(adapter)
    check(
        hashlib.sha256(tok.chat_template.encode()).hexdigest() == meta["template_sha256"],
        "Template",
    )
    data = {}
    system = yaml.safe_load(SYSTEM.read_bytes())["system_prompt"]
    for i, line in enumerate((SPLIT / "validation.jsonl").read_bytes().splitlines()):
        item = json.loads(line)
        gid = item["group_id"]
        if gid not in groups:
            continue
        check(
            item["split"] == "validation" and "<|" not in item["prompt"] + item["target"],
            "Validation",
        )
        chat = [dict(role="system", content=system), dict(role="user", content=item["prompt"])]
        ids = tok.apply_chat_template(chat, tokenize=True, add_generation_prompt=True)
        full = tok.apply_chat_template(
            chat + [dict(role="assistant", content=item["target"])], tokenize=True
        )
        label = hold.suffix(ids, full, tok.eos_token_id)
        check(
            tok.decode(label[:-1], clean_up_tokenization_spaces=False) == item["target"],
            "Roundtrip",
        )
        data[i] = (ids, label, item)
    check(
        len(data) == 128 and len({(t["group_id"], t["lang"]) for _, _, t in data.values()}) == 128,
        "Sample",
    )
    eos = model.generation_config.eos_token_id
    options = GenerationConfig(
        do_sample=False,
        num_beams=1,
        use_cache=True,
        pad_token_id=tok.pad_token_id,
        eos_token_id=eos,
        max_new_tokens=256,
        repetition_penalty=1.0,
    )
    processors = LogitsProcessorList([GroupPenalties()])
    done = 0
    with (folder / "metrics.jsonl").open("x", encoding="utf8") as f:
        for phase in "AB":
            order = sorted(
                (i for i in data if groups[data[i][2]["group_id"]] == phase),
                key=lambda i: (len(data[i][0]), i),
                reverse=True,
            )
            check(len(order) == 64, "Cohort size")
            for j in range(0, 64, 8):
                batch = order[j : j + 8]
                n = max(len(data[i][0]) for i in batch)
                ids = torch.full((8, n), tok.pad_token_id, dtype=torch.long, device="cuda")
                mask = torch.zeros_like(ids)
                for k, i in enumerate(batch):
                    x = data[i][0]
                    ids[k, -len(x) :] = torch.tensor(x, device="cuda")
                    mask[k, -len(x) :] = 1
                seq = model.generate(
                    input_ids=ids.repeat(3, 1),
                    attention_mask=mask.repeat(3, 1),
                    generation_config=options,
                    logits_processor=processors,
                )
                check(len(seq) == 24, "Output count")
                for z, tail in enumerate(seq[:, n:].tolist()):
                    i = batch[z % 8]
                    _, target, t = data[i]
                    parsed = hold.parse_generated_sequence(tail, set(eos), target, tok.eos_token_id)
                    answer = tok.decode(
                        parsed["gen_no_eos"],
                        skip_special_tokens=True,
                        clean_up_tokenization_spaces=False,
                    )
                    prior = prev.get((t["group_id"], t["lang"]))
                    row = dict(
                        idx=i,
                        phase=phase,
                        factor=FACTORS[z // 8],
                        exact=parsed["gen_exact_match"],
                        clipped=not parsed["gen_stop_eos"],
                        length=parsed["gen_content_tokens"],
                        digest=parsed["gen_tokens_sha256"],
                        prior_match=prior == parsed["gen_tokens_sha256"] if prior else None,
                        **signals(t["prompt"], t["target"], answer, t["action"]),
                    )
                    f.write(json.dumps(row) + "\n")
                f.flush()
                done += 24
                print(
                    hold.now(), phase, done, 384, round(time.monotonic() - started, 1), flush=True
                )
    hold.write_json_atomic(
        folder / "complete.json",
        dict(
            at=hold.now(),
            n=done,
            elapsed=time.monotonic() - started,
            peak_mib=torch.cuda.max_memory_allocated() / 2**20,
            sha256=sha(folder / "metrics.jsonl"),
        ),
    )


if __name__ == "__main__":
    dest = OUT / datetime.now().astimezone().strftime("%Y%m%dT%H%M%S%z")
    dest.mkdir(exist_ok=False)
    try:
        run(dest)
    except Exception as exc:
        hold.write_json_atomic(dest / "error.json", dict(at=hold.now(), error=type(exc).__name__))
        raise
