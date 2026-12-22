"""Freeze scoped bilingual assignments. No labels are approved or changed."""

import json
import tempfile
from collections import Counter
from pathlib import Path

from scripts.data.check_partner import INBOX, validate_group

from domainprompt.data.expansion import DEST, DOMAINS, LANGUAGES, REV
from domainprompt.data.phase2 import MARKETING, PII, ROOT, digest, encoded, require

WORK = ROOT / "data/interim/e5_review/v1"
SHARED = WORK / "shared"
OWNERS = ("codex", "gemini_neon")
PARENT = "1401a50bfac3432dccbcda19a17fa5c95b38db363da6f4975b9427dd4ded0e7a"


def owner(row: dict) -> str:
    if row["origin"] == "partner":
        odd = int(row["group_id"][-5:]) % 2
        return OWNERS[odd ^ int(row["domain"] in {"cybersecurity", "software_engineering"})]
    return OWNERS[(int(row["family_id"][-3:]) - 1) % 2]


def partner_item(row: dict, domain: str, line: int) -> dict:
    gid = row["group_id"]
    require(gid == f"EXT-{DOMAINS[domain][0]}-{line:05}" and row["domain"] == domain, "partner id")
    require(
        row["source"] == "original_synthetic" and row["human_verified"] is False, "partner scope"
    )
    require(row["action"] in {"rewrite", "clarify"}, "action")
    content = json.dumps(row, ensure_ascii=False)
    reasons = [
        label
        for label, rx in (("privacy_flag", PII), ("domain_flag", MARKETING))
        if rx.search(content)
    ]
    item = dict(
        group_id=gid,
        family_id=gid,
        pattern=None,
        domain=domain,
        origin="partner",
        action=row["action"],
        locator=line,
        withheld=bool(reasons),
        issues=reasons,
    )
    if reasons:
        return item
    try:
        validate_group(row, domain)
    except ValueError as err:
        code = str(err).split()[-1]
        require(code in {"numbers", "marker"}, gid + " unexpected rule")
        reasons.append("strict_" + code)
    for lang in LANGUAGES:
        require(
            set(row[lang]) == {"prompt", "target"}
            and all(isinstance(v, str) and v.strip() and "<|" not in v for v in row[lang].values()),
            gid + " prompt structure",
        )
        item[lang] = row[lang]
    item["difficulty"] = row["difficulty"]
    item["missing"] = row["missing"]
    return item


def groups() -> list[dict]:
    index = {}
    with (DEST / "lineage.jsonl").open(encoding="utf-8") as f:
        for line in f:
            trace = json.loads(line)
            require(trace["id"] not in index, "duplicate trace")
            index[trace["id"]] = trace
    pairs = {}
    for domain in DOMAINS:
        for lang in LANGUAGES:
            with (DEST / domain / lang / "optimized.jsonl").open(encoding="utf-8") as f:
                for line in f:
                    r = json.loads(line)
                    t = index.pop(r["id"])
                    gid = t["group_id"]
                    require(
                        r["id"] == gid + "-" + lang
                        and r["domain"] == domain
                        and r["language"] == lang
                        and r["human_verified"] is False,
                        gid + " source",
                    )
                    ask = r["clarification_required"]
                    meta = dict(
                        group_id=gid,
                        family_id=t["family_id"],
                        pattern=t["pattern"],
                        domain=domain,
                        origin=REV,
                        locator=t["locator"],
                        difficulty=r["difficulty"],
                        action="clarify" if ask else "rewrite",
                        issues=[],
                        withheld=False,
                        missing=r["missing_information"][0] if ask else None,
                    )
                    pair = pairs.setdefault(gid, meta.copy())
                    require(all(pair[k] == v for k, v in meta.items()) and lang not in pair, gid)
                    pair[lang] = dict(
                        prompt=r["original_prompt"],
                        target=(r["clarification_questions"][0] if ask else r["optimized_prompt"]),
                    )
    require(
        not index and len(pairs) == 10000 and all("en" in p and "vi" in p for p in pairs.values()),
        "pair coverage",
    )
    for domain in DOMAINS:
        with (INBOX / f"{domain}-01.jsonl").open(encoding="utf-8") as f:
            batch = [partner_item(json.loads(line), domain, i) for i, line in enumerate(f, 1)]
            require(len(batch) == 25, "partner size")
            pairs.update({p["group_id"]: p for p in batch})
    return [pairs[k] for k in sorted(pairs)]


def inputs() -> dict:
    parent = DEST / "manifest.json"
    require(digest(parent) == PARENT, "parent manifest")
    for k, v in json.loads(parent.read_bytes())["files"].items():
        require(digest(DEST / k) == v, k)
    return {f"{d}-01.jsonl": digest(INBOX / f"{d}-01.jsonl") for d in DOMAINS}


def main() -> None:
    require(not SHARED.exists(), "assignment already present")
    hashes = inputs()
    pairs = groups()
    require(hashes == inputs(), "source drift")
    for name in OWNERS:
        (WORK / name).mkdir(parents=True, exist_ok=True)
    meta = dict(parent=PARENT, partners=hashes, script=digest(Path(__file__)), owners={})
    with tempfile.TemporaryDirectory(dir=WORK) as tmp:
        folder = Path(tmp) / "shared"
        folder.mkdir()
        for name in OWNERS:
            batch = [p for p in pairs if owner(p) == name]
            require(len(batch) == 5050 and sum(p["origin"] == REV for p in batch) == 5000, name)
            path = folder / f"{name}.jsonl"
            with path.open("xb") as out:
                for p in batch:
                    out.write(encoded(p))
            meta["owners"][name] = dict(
                sha256=digest(path),
                groups=len(batch),
                withheld=sum(p["withheld"] for p in batch),
                actions=Counter(p["action"] for p in batch),
                domains=Counter(p["domain"] for p in batch),
            )
        (folder / "assignment.json").write_bytes(encoded(meta))
        folder.rename(SHARED)
    print(meta["owners"])


if __name__ == "__main__":
    main()
