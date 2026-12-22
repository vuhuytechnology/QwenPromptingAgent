"""Local checks for review only. No retrieval index, held-out files or model training."""

import hashlib
import json
import platform
import subprocess
from collections import Counter
from pathlib import Path

from .expansion import SEED
from .leakage import DEV, E5, check_encoder
from .phase2 import ROOT, digest, encoded, normalized, require

ENCODER = "614241f622f53c4eeff9890bdc4f31cfecc418b3"
BASE = ROOT / "models/base/Qwen2.5-1.5B-Instruct"
PILOT = ROOT / "experiments/E01_prompt_engineering/pilot_validation.json"


def qwen_lengths(previews: list[dict]) -> dict:
    from transformers import AutoTokenizer

    tok = AutoTokenizer.from_pretrained(BASE, local_files_only=True, trust_remote_code=False)
    tokenizer_sha = digest(BASE / "tokenizer.json")
    chat_sha = hashlib.sha256(tok.chat_template.encode()).hexdigest()
    require(
        tokenizer_sha == "c0382117ea329cdf097041132f6d735924b697924d6f6fc3945713e96ce87539",
        "Qwen tokenizer drift",
    )
    require(
        chat_sha == "cd8e9439f0570856fd70470bf8889ebd8b5d1107207f67a5efb46e342330527f",
        "Qwen template drift",
    )
    maximum = [0, 0, 0]
    for start in range(0, len(previews), 256):
        chats = [p["messages"] for p in previews[start : start + 256]]
        prompts = tok.apply_chat_template(
            [c[:2] for c in chats],
            add_generation_prompt=True,
            tokenize=True,
            return_dict=False,
            truncation=False,
        )
        full = tok.apply_chat_template(
            chats, add_generation_prompt=False, tokenize=True, return_dict=False, truncation=False
        )
        for left, right in zip(prompts, full, strict=True):
            lengths = [len(left), len(right) - len(left), len(right)]
            require(
                right[: len(left)] == left and tok.eos_token_id in right[len(left) :],
                "Qwen assistant boundary",
            )
            require(
                lengths[0] <= 768 and 0 < lengths[1] <= 256 and lengths[2] <= 1024, "Qwen length"
            )
            maximum = list(map(max, maximum, lengths))
    return dict(
        model=BASE.name,
        revision="989aa7980e4cf806f80c7fef2b1adb7bc71aa306",
        tokenizer_sha256=tokenizer_sha,
        chat_sha256=chat_sha,
        rows=len(previews),
        max_input=maximum[0],
        max_target_with_end=maximum[1],
        max_total=maximum[2],
    )


def semantic(rows: list[tuple], output: Path) -> dict:
    import torch
    import transformers
    from transformers import AutoModel, AutoTokenizer

    checksums = check_encoder(ENCODER)
    refs = [
        (key + "-" + c["id"], c["prompt"])
        for key, path in (("E00", DEV), ("E01", PILOT))
        for c in json.loads(path.read_bytes())["cases"]
    ]
    uid = [r["id"] for r, _, _ in rows]
    n = len(rows)
    prompts = [r["original_prompt"] for r, _, _ in rows]
    exact = set(map(normalized, prompts)) & {normalized(s) for _, s in refs}
    require(not exact, "development overlap")
    texts = ["query: " + s for s in prompts + [s for _, s in refs]]
    order = sorted(range(len(texts)), key=lambda i: len(texts[i]))
    torch.manual_seed(SEED)
    device = "cuda" if torch.cuda.is_available() else "cpu"
    tok = AutoTokenizer.from_pretrained(E5, local_files_only=True, trust_remote_code=False)
    model = (
        AutoModel.from_pretrained(
            E5,
            local_files_only=True,
            trust_remote_code=False,
            use_safetensors=True,
            dtype=torch.float32,
        )
        .to(device)
        .eval()
    )
    vec = torch.empty(len(texts), model.config.hidden_size, device=device)
    ids = {}
    family = torch.tensor(
        [ids.setdefault(t["family_id"], len(ids)) for _, _, t in rows], device=device
    )
    counts = Counter()
    with torch.inference_mode(), output.open("xb") as stream:
        for start in range(0, len(order), 128):
            batch = order[start : start + 128]
            inp = tok(
                [texts[i] for i in batch], return_tensors="pt", padding=True, truncation=False
            ).to(device)
            require(inp.input_ids.shape[1] <= 512, "E5 overflow")
            mask = inp.attention_mask.unsqueeze(-1)
            hidden = model(**inp).last_hidden_state
            vec[batch] = torch.nn.functional.normalize((hidden * mask).sum(1) / mask.sum(1), dim=1)
        require(bool(torch.isfinite(vec).all()), "nonfinite E5")
        peak_dev = peak_other = 0
        for start in range(0, n, 256):
            stop = min(start + 256, n)
            scores = vec[start:stop] @ vec.T
            cross = scores[:, :n]
            cross.masked_fill_(family[start:stop, None] == family[None, :], -2)
            sim, nearest = cross.max(dim=1)
            dev, reference = scores[:, n:].max(dim=1)
            for i, (s, j, d, k) in enumerate(
                zip(sim.tolist(), nearest.tolist(), dev.tolist(), reference.tolist(), strict=True),
                start,
            ):
                counts["cross_ge_090"] += int(s >= 0.90)
                counts["cross_ge_097"] += int(s >= 0.97)
                counts["dev_ge_090"] += int(d >= 0.90)
                counts["same_pattern"] += int(rows[i][2]["pattern"] == rows[j][2]["pattern"])
                peak_dev = max(d, peak_dev)
                peak_other = max(s, peak_other)
                stream.write(
                    encoded(
                        dict(
                            id=uid[i],
                            nearest=uid[j],
                            cross_cosine=s,
                            nearest_dev=refs[k][0],
                            dev_cosine=d,
                        )
                    )
                )
    driver = None
    if device == "cuda":
        driver = subprocess.check_output(
            ["nvidia-smi", "--query-gpu=driver_version", "--format=csv,noheader"], text=True
        ).strip()
    return dict(
        model=E5.name,
        revision=ENCODER,
        sha256=checksums,
        python=platform.python_version(),
        torch=torch.__version__,
        transformers=transformers.__version__,
        cuda=torch.version.cuda,
        driver=driver,
        device=torch.cuda.get_device_name() if device == "cuda" else device,
        dtype="float32",
        batch=128,
        seed=SEED,
        development_rows=len(refs),
        development_hashes={p.name: digest(p) for p in [DEV, PILOT]},
        exact_dev=len(exact),
        max_cross=peak_other,
        max_dev=peak_dev,
        counts=counts,
    )
