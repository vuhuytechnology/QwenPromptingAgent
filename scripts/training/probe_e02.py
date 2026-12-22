"""Reproduce DP-016 in a fresh experiment directory, keeping earlier probe results."""

import json
import platform
from datetime import datetime
from importlib.metadata import version

import torch
import yaml

from domainprompt.training.inputs import ROOT, sha, verify_split
from domainprompt.training.qlora import Examples, prepare_model, probe, verify


def stamp() -> str:
    return datetime.now().astimezone().isoformat()


def main() -> None:
    config = "configs/training/e02_long_v1.yaml"
    cfg = yaml.safe_load((ROOT / config).read_bytes())
    base = yaml.safe_load((ROOT / cfg["base_plan"]).read_bytes())
    out = ROOT / "experiments/E02_sft_qlora" / cfg["run_id"]
    if (out / "progress.json").exists():
        raise ValueError("Use a new run ID for another probe")
    out.mkdir(parents=True, exist_ok=True)
    files = [
        "src/domainprompt/training/inputs.py",
        "src/domainprompt/training/qlora.py",
        config,
        cfg["base_plan"],
        "requirements/phase04-win-py311.lock",
    ]
    rec = dict(
        start=stamp(),
        run_id=cfg["run_id"],
        step="DP-016",
        platform=platform.platform(),
        device=torch.cuda.get_device_name(0),
        cuda=torch.version.cuda,
        version={
            p: version(p) for p in ["torch", "peft", "accelerate", "bitsandbytes", "transformers"]
        },
        sha256={p: sha(ROOT / p) for p in files},
    )
    try:
        verify_split()
        meta = verify(cfg)
        train = Examples("train", meta)
        model, params = prepare_model(base)
        rec.update(probe(model, params, train, meta["train"]["probes"]))
        rec["status"] = "passed"
    except Exception as exc:
        rec["status"] = "failed"
        rec["error"] = type(exc).__name__
        raise
    finally:
        rec["end"] = stamp()
        path = out / f"probe_{len(list(out.glob('probe_*.json'))) + 1}.json"
        with path.open("x", encoding="utf8") as f:
            json.dump(rec, f, indent=2)


if __name__ == "__main__":
    main()
