"""Build once or verify p2-rc1 locally. Run from the repository root with PYTHONPATH=src."""

import argparse
import hashlib
import importlib.metadata
import json
import platform
import sys
from datetime import datetime
from pathlib import Path

from domainprompt.data.leakage import DEV, SUMS, audit, check_encoder, inventory
from domainprompt.data.phase2 import ROOT, digest, prepare, read_config, require

HERE = Path(__file__).resolve()
META = ROOT / "data/metadata/p2-rc1"
MANIFEST = META / "manifest.json"
CHECKS = META / "SHA256SUMS"
SCREEN = META / "leakage.json"


def project_path(path: Path) -> str:
    return path.relative_to(ROOT).as_posix()


def as_json(value: dict) -> bytes:
    return (json.dumps(value, ensure_ascii=False, indent=2, sort_keys=True) + "\n").encode()


def pins(sources: list) -> dict:
    paths = [
        *sources,
        DEV,
        SUMS,
        HERE,
        ROOT / "configs/datasets/sources.yaml",
        ROOT / "configs/datasets/phase02.yaml",
        ROOT / "configs/evaluation/rubric.yaml",
        ROOT / "configs/inference/baseline.yaml",
        ROOT / "configs/model/qwen.yaml",
        ROOT / "models/metadata/e5.json",
        ROOT / "docs/08_dataset_strategy.md",
        ROOT / "src/domainprompt/data/phase2.py",
        ROOT / "src/domainprompt/data/leakage.py",
        *sorted((ROOT / "data/metadata").glob("*.json")),
        *(
            ROOT / f"data/schemas/{name}.schema.json"
            for name in ("raw_prompt", "optimized_prompt", "evaluation_dataset")
        ),
        *(ROOT / f"requirements/phase0{i}-win-py311.lock" for i in (1, 2)),
    ]
    return {project_path(path): digest(path) for path in paths}


def freeze(files: dict, meta: dict) -> None:
    files[project_path(MANIFEST)] = as_json(
        dict(meta, outputs={name: hashlib.sha256(data).hexdigest() for name, data in files.items()})
    )
    files[project_path(CHECKS)] = (
        hashlib.sha256(files[project_path(MANIFEST)]).hexdigest()
        + "  "
        + project_path(MANIFEST)
        + "\n"
    ).encode()
    require(not any((ROOT / name).exists() for name in files), "output exists, use a new revision")
    for name, data in files.items():
        path = ROOT / name
        require(
            path.resolve().is_relative_to(ROOT / "data") and "raw" not in path.parts,
            "invalid destination",
        )
        path.parent.mkdir(parents=True, exist_ok=True)
        with path.open("xb") as stream:
            stream.write(data)


def verify(files: dict, inputs: dict, settings: dict, rights: list) -> dict:
    require(
        CHECKS.read_text().split() == [digest(MANIFEST), project_path(MANIFEST)], "manifest hash"
    )
    saved = json.loads(MANIFEST.read_bytes())
    require(saved["inputs"] == inputs and saved["sources"] == rights, "input revision")
    require(
        saved["version"] == settings["version"]
        and saved["human_verified"] is False
        and saved["approved_for_training"] is False
        and saved["approved_for_evaluation"] is False,
        "review gate",
    )
    require(set(saved["outputs"]) == set(files) | {project_path(SCREEN)}, "output inventory")
    for name, checksum in saved["outputs"].items():
        require(digest(ROOT / name) == checksum, f"output checksum {name}")
        if name in files:
            require((ROOT / name).read_bytes() == files[name], f"rebuild differs {name}")
    screen = json.loads(SCREEN.read_bytes())
    require(screen["encoder_files"] == check_encoder(settings["encoder_revision"]), "E5 manifest")
    return screen


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=["build", "verify", "audit", "workbook"])
    args = parser.parse_args()
    settings = read_config("datasets/phase02.yaml")
    rights = inventory()
    files, texts, sources, maxima = prepare(settings)
    inputs = pins(sources)
    if args.action == "build":
        require(not MANIFEST.exists(), "candidate frozen, use verify")
        report = audit(texts, settings)
        require(pins(sources) == inputs and inventory() == rights, "inputs changed during audit")
        versions = {
            p: importlib.metadata.version(p)
            for p in (
                "numpy",
                "torch",
                "transformers",
                "tokenizers",
                "pyarrow",
                "jsonschema",
                "rfc3339-validator",
                "openpyxl",
            )
        }
        meta = dict(
            version=settings["version"],
            built_at=datetime.now().astimezone().isoformat(),
            author=settings["author"],
            rubric=read_config("evaluation/rubric.yaml")["version"],
            status="pending_independent_review",
            scope=settings["scope"],
            reviewer=None,
            approved_for_training=False,
            approved_for_evaluation=False,
            human_verified=False,
            sources=rights,
            inputs=inputs,
            groups=settings["expected_groups"],
            qwen_tokenizer=read_config("model/qwen.yaml")["tokenizer_revision"],
            qwen_tokenizer_sha256=settings["qwen_tokenizer_sha256"],
            n=len(texts),
            max_tokens=maxima,
            raw_files_verified=17,
            audit_runtime=dict(
                python=sys.version.split()[0],
                os=platform.platform(),
                device="cpu",
                precision="float32",
                packages=versions,
                seed=settings["audit"]["seed"],
            ),
        )
        files[project_path(SCREEN)] = as_json(report)
        freeze(dict(files), meta)
    screen = verify(files, inputs, settings, rights)
    if args.action == "audit":
        require(audit(texts, settings) == screen, "E5 audit differs from frozen report")
    if args.action == "workbook":
        from domainprompt.data.review import workbook

        workbook(settings, screen, digest(MANIFEST), rights)
    print(f"{args.action} OK | {len(texts)} drafts | {len(screen['review'])} flagged group pairs")
    print(f"manifest SHA-256 {digest(MANIFEST)} | pending independent review")


if __name__ == "__main__":
    main()
