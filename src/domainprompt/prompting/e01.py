"""E01. Build chat turns without exposing scoring criteria to the optimizer."""

import hashlib
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
AREA = ROOT / "experiments/E01_prompt_engineering"
CATALOG = ROOT / "prompts/system/e01_v1.yaml"
CONFIG = ROOT / "configs/experiments/e01.yaml"
MANIFEST = ROOT / "data/metadata/p2-rc1/manifest.json"
TRAIN = ROOT / "data/splits/train/p2-rc1"
REQUIRED = {"one": ["P2G03"], "few": ["P2G03", "P2S02"]}
DOMAINS = {"general", "cybersecurity", "software_engineering", "machine_learning"}


def validate_cases(cases: list[dict]) -> None:
    pairs = set()
    seen = set()
    owners = {}
    for case in cases:
        group, lang = case["group"], case["lang"]
        if (
            lang not in ("vi", "en")
            or case["id"] != f"{group}-{lang}"
            or case["domain"] not in DOMAINS
            or owners.setdefault(group, case["domain"]) != case["domain"]
        ):
            raise ValueError("Unexpected language, domain or group")
        prompt = case["prompt"].strip().casefold()
        if not prompt or prompt in seen or (group, lang) in pairs or "<|" in prompt:
            raise ValueError("Invalid, unsafe or duplicate input")
        seen.add(prompt)
        pairs.add((group, lang))
    if not pairs or len(pairs) != 2 * len(owners):
        raise ValueError("Every group needs two languages")


def permitted(config: dict, approval: dict) -> tuple[list[str], dict[str, str]]:
    if config["branches"] != {
        "E00": [],
        "zero": [],
        "constraint": [],
        "role": [],
        "structured": [],
        **REQUIRED,
    }:
        raise ValueError("E01 branch definition changed")
    trusted = (
        approval.get("scope") == "e01-local-illustration"
        and approval.get("manifest_sha256") == config["train_manifest_sha256"]
        and bool(approval.get("reviewer"))
        and bool(approval.get("evidence"))
    )
    allowed = set(approval["approved_ids"]) if trusted else set()
    active = []
    blocked = {}
    for arm, groups in config["branches"].items():
        needs = {f"{g}-{lang}" for g in groups for lang in ("vi", "en")}
        if needs - allowed:
            blocked[arm] = "pending_train_review"
        else:
            active.append(arm)
    return active, blocked


def train_examples(config: dict, approval: dict) -> dict:
    active, _ = permitted(config, approval)
    wanted = {
        f"{g}-{lang}" for arm in active for g in config["branches"][arm] for lang in ("vi", "en")
    }
    if not wanted:
        return {}
    data = MANIFEST.read_bytes()
    if hashlib.sha256(data).hexdigest() != config["train_manifest_sha256"]:
        raise ValueError("Wrong training release")
    hashes = json.loads(data)["outputs"]

    def load(filename: str) -> dict:
        path = TRAIN / filename
        content = path.read_bytes()
        if hashlib.sha256(content).hexdigest() != hashes[path.relative_to(ROOT).as_posix()]:
            raise ValueError("Train file integrity failure")
        rows = {}
        for line in content.splitlines():
            item = json.loads(line)
            if item["id"] in wanted:
                if item["id"] in rows:
                    raise ValueError("Duplicate demo")
                rows[item["id"]] = item
        if rows.keys() != wanted:
            raise ValueError("Missing train example")
        return rows

    lineage = load("lineage.jsonl")
    demos = {}
    for key, row in load("optimized_prompt.jsonl").items():
        parent = lineage[key]
        gid, lang = key.split("-")
        ask = gid == "P2S02"
        if (
            parent["split"] != "train"
            or parent["group_id"] != gid
            or parent["language"] != lang
            or row["language"] != lang
            or parent["source_sha256"] != row["source_revision"]
            or row["domain"] not in DOMAINS
            or row["clarification_required"] != ask
        ):
            raise ValueError("Invalid demo provenance")
        target = row["clarification_questions"][0] if ask else row["optimized_prompt"]
        demos[key] = (row["original_prompt"], target)
    return demos


def turns(
    branch: str, lang: str, prompt: str, catalog: dict, baseline: str, demos: dict
) -> list[dict]:
    system = baseline if branch == "E00" else catalog["base"][lang]
    if branch in {"role", "constraint", "structured"}:
        extra = catalog[branch][lang]
        system = extra + "\n" + system if branch == "role" else system + "\n" + extra
    elif branch not in {"E00", "zero", *REQUIRED}:
        raise ValueError("Unknown branch")
    chat = [{"role": "system", "content": system}]
    for gid in REQUIRED.get(branch, []):
        user, assistant = demos[f"{gid}-{lang}"]
        chat.extend(
            [{"role": "user", "content": user}, {"role": "assistant", "content": assistant}]
        )
    chat.append({"role": "user", "content": prompt})
    if any("<|" in item["content"] or not item["content"].strip() for item in chat):
        raise ValueError("Invalid turn")
    return chat


def preflight(tokenizer, chat: list, limit: int) -> int:
    rendered = tokenizer.apply_chat_template(chat, tokenize=False, add_generation_prompt=True)
    ids = tokenizer.apply_chat_template(chat, tokenize=True, add_generation_prompt=True)
    if len(ids) > limit:
        raise ValueError("Input budget exceeded, no truncation")
    if (
        rendered.count("<|im_end|>") != len(chat)
        or not rendered.endswith("<|im_start|>assistant\n")
        or tokenizer.decode(ids, skip_special_tokens=False) != rendered
    ):
        raise ValueError("Chat boundaries or round trip changed")
    return len(ids)


def parse_output(branch: str, text: str) -> tuple[str, str | None, bool]:
    """Do not silently fix a malformed structured response."""
    if branch != "structured":
        return text, None, bool(text.strip())
    try:
        obj = json.loads(text)
    except json.JSONDecodeError:
        return text, None, False
    if (
        not isinstance(obj, dict)
        or obj.keys() != {"action", "text"}
        or obj["action"] not in ("rewrite", "clarify")
        or not isinstance(obj["text"], str)
        or not obj["text"].strip()
    ):
        return text, None, False
    return obj["text"], obj["action"], True
