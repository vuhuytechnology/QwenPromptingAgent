"""Prepare the review candidate. This module has no release or training path."""

import hashlib
import json
import re
import unicodedata
from collections import Counter
from pathlib import Path

import yaml
from jsonschema import Draft202012Validator, FormatChecker

ROOT = Path(__file__).resolve().parents[3]
SPLITS = ("train", "validation", "test", "ood")
LANGUAGES = ("vi", "en")
PII = re.compile(
    r"[\w.+-]+@[\w.-]+\.[a-z]{2,}|(?:\d[ ().+-]?){9,}|\b(?:\d{1,3}\.){3}\d{1,3}\b"
    r"|(?:sk-|hf_|ghp_|AKIA)[\w-]{12,}|(?:password|api[_-]?key|token)\s*[:=]\s*\S+"
    r"|-----BEGIN [\w ]*PRIVATE KEY|https?://|[\x00-\x08\x0b\x0c\x0e-\x1f\u200b\ufeff]",
    re.I,
)
MARKETING = re.compile(
    r"\b(?:marketing|advertising|advertisement|ad budget|promotional|customer acquisition"
    r"|campaign|brand positioning|brand awareness|sales funnel|ad copy|conversion rate"
    r"|quảng cáo|quảng bá|tiếp thị|chiến dịch|thương hiệu|khách hàng|khuyến mãi)\b",
    re.I,
)
VIETNAMESE = re.compile(r"[ăâêôơưđà-ÿạ-ỹ]", re.I)
NEGATION = re.compile(r"\b(?:không|đừng|no|not|without|never)\b", re.I)


def require(ok: bool, label: str) -> None:
    if not ok:
        raise ValueError(label)


def digest(path: Path) -> str:
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def read_config(name: str) -> dict:
    return yaml.safe_load((ROOT / "configs" / name).read_text(encoding="utf-8"))


def encoded(row: dict) -> bytes:
    return (json.dumps(row, sort_keys=True, ensure_ascii=False, allow_nan=False) + "\n").encode()


def normalized(value: str) -> str:
    folded = unicodedata.normalize("NFKC", value).casefold()
    return " ".join(re.findall(r"\w+", folded))


def check_content(group: dict, split: str, domains: dict) -> None:
    gid = group["group_id"]
    require(bool(re.fullmatch(r"P2[GCSMO]\d{2}", gid)), "invalid group id")
    require(domains[gid[2]] == group["domain"], f"{gid} domain")
    require((group["domain"] == "marketing") == (split == "ood"), f"{gid} holdout")
    notes = [group["intent"], group["rule"], group["subdomain"]]
    if group["missing"] is not None:
        notes.append(group["missing"])
    require(bool(group["missing"]) or group["missing"] is None, f"{gid} missing detail")
    for lang in LANGUAGES:
        pair = group[lang]
        require(set(pair) == {"prompt", "target"}, f"{gid} fields")
        prompt, target = pair["prompt"], pair["target"]
        notes.extend([prompt, target])
        require(
            all(bool(VIETNAMESE.search(s)) == (lang == "vi") for s in (prompt, target)),
            f"{gid}-{lang} language",
        )
        if group["missing"] is not None:
            require(target.count("?") == 1 and target.endswith("?"), f"{gid} clarification")
        else:
            require(
                normalized(target) != normalized(prompt) and not target.endswith("?"),
                f"{gid} rewrite",
            )

            def numbers(value: str) -> Counter:
                return Counter(re.findall(r"\d+(?:[.,]\d+)?", value))

            require(numbers(prompt) == numbers(target), f"{gid}-{lang} numbers")
            require(
                not NEGATION.search(prompt) or bool(NEGATION.search(target)),
                f"{gid}-{lang} negation",
            )
    for s in notes:
        require(
            bool(s.strip()) and s == s.strip() == unicodedata.normalize("NFC", s),
            f"{gid} blank or noncanonical",
        )
        require(not PII.search(s), f"{gid} possible PII")
        require(split == "ood" or not MARKETING.search(s), f"{gid} possible marketing")


def records(
    group: dict, lang: str, split: str, settings: dict, revision: str, rubric: str
) -> tuple[dict, dict, dict]:
    gid = group["group_id"]
    uid = f"{gid}-{lang}"
    pair = group[lang]
    clarify = group["missing"] is not None
    base = dict(
        domain=group["domain"],
        subdomain=group["subdomain"],
        language=lang,
        difficulty=group["difficulty"],
        source=settings["source"],
        source_revision=revision,
        license=settings["scope"],
        original_prompt=pair["prompt"],
        created_at=settings["created_at"],
    )
    raw = dict(base, id=f"raw-{uid}")
    action = "clarify" if clarify else "rewrite"
    link = dict(
        id=uid,
        parent_id=raw["id"],
        group_id=gid,
        split=split,
        language=lang,
        source_sha256=revision,
        author=settings["author"],
        human_verified=False,
        action=action,
        approved_for_training=False,
    )
    target = None if clarify else pair["target"]
    if split == "train":
        row = dict(
            base,
            id=uid,
            user_intent=group["intent"],
            missing_information=[group["missing"]] if clarify else [],
            retrieved_context=[],
            domain_knowledge=[],
            prompt_techniques=["clarification" if clarify else "constraint_preservation"],
            optimized_prompt=target,
            clarification_required=clarify,
            clarification_questions=[pair["target"]] if clarify else [],
            human_verified=False,
            quality_score=None,
            teacher_model=settings["author"],
        )
    else:
        criterion = (
            f"Hỏi đúng phần thiếu ({group['missing']}) trước khi thực hiện."
            if clarify
            else f"Đáp ứng yêu cầu {group['intent'].lower()} và các ràng buộc."
        )
        row = dict(
            base,
            id=uid,
            group_id=gid,
            split=split,
            reference_intent=group["intent"],
            hard_constraints=[group["rule"]],
            expected_action=action,
            reference_prompt=target,
            relevant_document_ids=[],
            downstream_criterion=criterion,
            rubric_version=rubric,
        )
    return raw, row, link


def validate(validator: Draft202012Validator, row: dict) -> None:
    # Do not put prompts or private reference values into validation logs.
    for error in validator.iter_errors(row):
        raise ValueError(f"{row['id']} schema {error.json_path} {error.validator}")


def validators() -> dict:
    result = {}
    for key in ("optimized_prompt", "evaluation_dataset", "raw_prompt"):
        schema = json.loads((ROOT / f"data/schemas/{key}.schema.json").read_bytes())
        Draft202012Validator.check_schema(schema)
        checker = FormatChecker()
        require("date-time" in checker.checkers, "date-time validator missing")
        result[key] = Draft202012Validator(schema, format_checker=checker)
    return result


def prepare(settings: dict) -> tuple[dict, list, list, dict]:
    from tokenizers import Tokenizer

    version = settings["version"]
    require(
        version == "p2-rc1"
        and settings["approved_for_training"] is False
        and settings["approved_for_evaluation"] is False
        and settings["source"] == "DomainPrompt/local-bilingual-drafts",
        "review-only source",
    )
    rubric = read_config("evaluation/rubric.yaml")["version"]
    limits = read_config("inference/baseline.yaml")
    path = ROOT / "models/base/Qwen2.5-1.5B-Instruct/tokenizer.json"
    require(digest(path) == settings["qwen_tokenizer_sha256"], "Qwen tokenizer integrity")
    tokenizer = Tokenizer.from_file(str(path))
    schemas = validators()
    files, texts, sources, cells = {}, [], [], Counter()
    seen, fingerprints = set(), set()
    maxima = {"input": 0, "target": 0}
    for split in SPLITS:
        source = ROOT / f"data/interim/{version}/{split}.jsonl"
        sources.append(source)
        revision = digest(source)
        rows = [json.loads(line) for line in source.read_bytes().splitlines()]
        require(len(rows) == settings["expected_groups"][split], f"{split} count")
        domain_counts = Counter(r["domain"] for r in rows)
        expected = (
            {"marketing": 4}
            if split == "ood"
            else {
                name: 8 if split == "train" else 1
                for name in settings["domains"].values()
                if name != "marketing"
            }
        )
        require(domain_counts == expected, f"{split} domains")
        require(2 * sum(r["missing"] is not None for r in rows) == len(rows), f"{split} actions")
        prefix = "data/benchmarks/ood" if split == "ood" else f"data/splits/{split}"
        outputs = {"raw_prompt": [], "lineage": []}
        kind = "optimized_prompt" if split == "train" else "evaluation_dataset"
        outputs[kind] = []
        for line, group in enumerate(rows, 1):
            check_content(group, split, settings["domains"])
            gid = group["group_id"]
            require(gid not in seen, f"duplicate group {gid}")
            seen.add(gid)
            for lang in LANGUAGES:
                raw, row, link = records(group, lang, split, settings, revision, rubric)
                validate(schemas["raw_prompt"], raw)
                validate(schemas[kind], row)
                pair = group[lang]
                key = normalized(pair["prompt"])
                require(key and key not in fingerprints, f"{gid} duplicate prompt")
                fingerprints.add(key)
                texts.append((gid, split, pair["prompt"]))
                for field, value, limit in (
                    ("input", pair["prompt"], "max_input_tokens"),
                    ("target", pair["target"], "max_new_tokens"),
                ):
                    size = len(tokenizer.encode(value, add_special_tokens=False))
                    require(0 < size <= limits[limit], f"{gid} {field} length")
                    maxima[field] = max(maxima[field], size)
                cells[split, group["domain"], lang, group["difficulty"], link["action"]] += 1
                outputs["raw_prompt"].append(encoded(raw))
                outputs[kind].append(encoded(row))
                outputs["lineage"].append(encoded(dict(link, source_line=line)))
        for key, lines in outputs.items():
            files[f"{prefix}/{version}/{key}.jsonl"] = b"".join(lines)
    header = "split,domain,language,difficulty,action,n\n"
    body = "".join(",".join(k) + f",{n}\n" for k, n in sorted(cells.items()))
    files[f"data/metadata/{version}/distribution.csv"] = (header + body).encode()
    return files, texts, sources, maxima
