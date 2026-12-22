"""Local QLoRA and causal loss restricted to target tokens, batch size one."""

import json
from pathlib import Path

import numpy as np
import torch
from torch.nn import functional as F

from domainprompt.training.inputs import BASE, BASE_LOG, CACHE, PIN, REV, SYSTEM, check, sha


class Examples:
    def __init__(self, part: str, meta: dict) -> None:
        check(part in ("train", "validation"), "Only internal inputs allowed")
        path = CACHE / (part + ".npz")
        check(sha(path) == meta[part]["sha256"], "Cache drift")
        with np.load(path, allow_pickle=False) as data:
            self.tokens = torch.from_numpy(data["tokens"]).long()
            self.left = data["prefix"].tolist()
            self.offset = data["starts"].tolist()
        check(
            len(self.left) == meta[part]["rows"] and len(self.tokens) == self.offset[-1],
            "Cache size",
        )
        check(all(self.tokens[b - 1].item() == meta["eos"] for b in self.offset[1:]), "EOS drift")

    def __len__(self) -> int:
        return len(self.left)

    def target_size(self, i: int) -> int:
        return self.offset[i + 1] - self.offset[i] - self.left[i]

    def sample(self, i: int) -> torch.Tensor:
        return self.tokens[self.offset[i] : self.offset[i + 1]].to("cuda")


def verify(cfg: dict) -> dict:
    p = CACHE / "manifest.json"
    check(
        cfg["split_sha256"] == PIN and sha(p) == cfg["input_manifest_sha256"], "Run input revision"
    )
    meta = json.loads(p.read_bytes())
    check(
        meta["revision"] == REV
        and meta["split_sha256"] == PIN
        and meta["system_sha256"] == sha(SYSTEM)
        and meta["model_sha256"] == sha(BASE_LOG)
        and meta["script_sha256"] == sha(Path(__file__).with_name("inputs.py")),
        "Cache mismatch",
    )
    for name, item in json.loads(BASE_LOG.read_bytes())["files"].items():
        check(sha(BASE / name) == item["sha256"], "Base drift " + name)
    return meta


def prepare_model(cfg: dict) -> tuple:
    import bitsandbytes as bnb
    from peft import LoraConfig, get_peft_model, prepare_model_for_kbit_training
    from transformers import AutoModelForCausalLM, BitsAndBytesConfig

    check(torch.cuda.is_available() and torch.cuda.is_bf16_supported(), "CUDA BF16 required")
    check(
        "sm_120" in torch.cuda.get_arch_list() and bnb.cextension.lib.compiled_with_cuda,
        "CUDA build",
    )
    lora = cfg["lora"]
    q = cfg["quantization"]
    check(q["bits"] == 4 and q["compute_dtype_candidate"] == "bfloat16", "quantization drift")
    torch.manual_seed(cfg["seed"])
    model = AutoModelForCausalLM.from_pretrained(
        BASE,
        local_files_only=True,
        trust_remote_code=False,
        use_safetensors=True,
        device_map={"": 0},
        dtype=torch.bfloat16,
        attn_implementation="sdpa",
        quantization_config=BitsAndBytesConfig(
            load_in_4bit=True,
            bnb_4bit_quant_type=q["type"],
            bnb_4bit_use_double_quant=q["double_quantization"],
            bnb_4bit_compute_dtype=torch.bfloat16,
        ),
    )
    model.config.use_cache = False
    layers = model.config.num_hidden_layers
    targets = lora["target_modules_candidate"]
    projected = [v for k, v in model.named_modules() if k.split(".")[-1] in targets]
    check(
        len(projected) == layers * len(targets)
        and all(
            isinstance(m, bnb.nn.Linear4bit)
            and m.weight.quant_state.quant_type == "nf4"
            and m.weight.quant_state.nested
            for m in projected
        ),
        "NF4 projections",
    )
    model = prepare_model_for_kbit_training(
        model,
        use_gradient_checkpointing=True,
        gradient_checkpointing_kwargs={"use_reentrant": False},
    )
    # Qwen ties the frozen vocabulary matrix to lm_head. Keep it at base BF16.
    model.get_input_embeddings().to(dtype=torch.bfloat16)
    check(
        model.get_output_embeddings().weight is model.get_input_embeddings().weight, "Weight tying"
    )
    model = get_peft_model(
        model,
        LoraConfig(
            task_type="CAUSAL_LM",
            r=lora["rank"],
            lora_alpha=lora["alpha"],
            lora_dropout=lora["dropout"],
            target_modules=targets,
            bias="none",
        ),
    )
    tunable = [(n, p) for n, p in model.named_parameters() if p.requires_grad]
    check(
        len(tunable) == 2 * len(projected) and all("lora_" in n and p.is_cuda for n, p in tunable),
        "Only LoRA on device",
    )
    check(model.is_gradient_checkpointing and not model.config.use_cache, "Checkpointing required")
    model.train()
    return model, [p for _, p in tunable]


def completion_loss(model: object, ids: torch.Tensor, count: int) -> torch.Tensor:
    # Sequence prefix P and target Y incl. EOS. Last |Y| predictions on [P,Y[:-1]]
    # start at the last prefix token. Equivalent to shifting labels with P masked.
    check(0 < count < len(ids), "Empty prefix/target")
    logits = model(input_ids=ids[None, :-1], use_cache=False, logits_to_keep=count).logits[0]
    return F.cross_entropy(logits.float(), ids[-count:], reduction="sum")


def loss(model: object, data: Examples, i: int) -> torch.Tensor:
    with torch.autocast("cuda", dtype=torch.bfloat16):
        return completion_loss(model, data.sample(i), data.target_size(i))


def probe(model: object, params: list, data: Examples, probes: dict) -> dict:
    stats = {}
    for name, i in probes.items():
        model.zero_grad(set_to_none=True)
        size = data.target_size(i)
        value = loss(model, data, i) / size
        value.backward()
        norm = torch.nn.utils.clip_grad_norm_(params, 1.0, error_if_nonfinite=True)
        check(
            bool(torch.isfinite(value))
            and norm.item() > 0
            and all(p.grad is not None for p in params),
            "Gradients",
        )
        check(all(p.grad is None for p in model.parameters() if not p.requires_grad), "Frozen base")
        stats[name] = dict(target_tokens=size, loss=value.item(), gradient_norm=norm.item())
    model.zero_grad(set_to_none=True)
    torch.cuda.synchronize()
    peak = torch.cuda.max_memory_allocated()
    check(peak < torch.cuda.get_device_properties(0).total_memory, "VRAM")
    return dict(
        cases=stats,
        peak_bytes=peak,
        peak_reserved_bytes=torch.cuda.max_memory_reserved(),
        trainable_parameters=sum(p.numel() for p in params),
        base_frozen=True,
    )
