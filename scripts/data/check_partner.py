"""Read completed batches in place without executing or importing any submitted file."""

import json
import re
from collections import Counter

from domainprompt.data.expansion import DEST, DOMAINS, LANGUAGES, check_pair
from domainprompt.data.phase2 import MARKETING, PII, ROOT, normalized, require

INBOX = ROOT / "data/interim/partner_inbox/v1"


def validate_group(row: dict, domain: str) -> None:
    require(domain in DOMAINS and row["domain"] == domain, "domain")
    require(
        bool(re.fullmatch("EXT-" + DOMAINS[domain][0] + r"-\d{5}", row["group_id"])), "group id"
    )
    require(row["source"] == "original_synthetic" and row["human_verified"] is False, "scope")
    require(row["difficulty"] in {"easy", "medium", "hard"}, "difficulty")
    require(row["action"] in {"rewrite", "clarify"}, "action")
    clarify = row["action"] == "clarify"
    require(
        (isinstance(row["missing"], str) and bool(row["missing"].strip()))
        if clarify
        else row["missing"] is None,
        "missing",
    )
    for k in ["author", "subdomain", "intent", "rule"] + (["missing"] if clarify else []):
        s = row[k]
        require(
            isinstance(s, str)
            and bool(s.strip())
            and not PII.search(s)
            and not MARKETING.search(s)
            and s != "MODEL_NAME",
            k,
        )
    for lang in LANGUAGES:
        item = row[lang]
        require(set(item) == {"prompt", "target"}, lang + " fields")
        check_pair(lang, item["prompt"], item["target"], clarify)


def main() -> None:
    seen = set()
    groups = set()
    counts = Counter()
    files = sorted(INBOX.glob("*.jsonl"))
    if files and DEST.is_dir():
        for path in DEST.glob("*/*/optimized.jsonl"):
            with path.open(encoding="utf-8") as f:
                seen.update(normalized(json.loads(line)["original_prompt"]) for line in f)
    for path in files:
        require(path.resolve().parent == INBOX.resolve(), "unsafe path")
        domain, sep, number = path.stem.rpartition("-")
        require(domain in DOMAINS and sep and number.isdigit(), "filename")
        subdomains = set()
        actions = Counter()
        with path.open(encoding="utf-8") as f:
            for i, line in enumerate(f, 1):
                try:
                    row = json.loads(line)
                    validate_group(row, domain)
                    require(row["group_id"] not in groups, "duplicate id")
                    groups.add(row["group_id"])
                    for lang in LANGUAGES:
                        s = normalized(row[lang]["prompt"])
                        require(s not in seen, "duplicate input")
                        seen.add(s)
                    subdomains.add(row["subdomain"])
                    actions[row["action"]] += 1
                except (ValueError, TypeError, KeyError, AttributeError) as exc:
                    raise ValueError(
                        f"{path.name} line {i}: invalid {type(exc).__name__}"
                    ) from None
        require(
            actions == {"rewrite": 17, "clarify": 8} and len(subdomains) >= 8,
            path.name + " distribution",
        )
        counts[domain] += sum(actions.values())
    print(dict(groups_by_domain=dict(counts), rows=len(groups) * 2, merged=0))


if __name__ == "__main__":
    main()
