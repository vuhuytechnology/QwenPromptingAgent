"""Local DP-011 audit of both assignments. No labels are used for embedding."""

import json
import platform
import subprocess
import tempfile
from collections import Counter
from datetime import datetime
from pathlib import Path

from scripts.data.assign_e5 import OWNERS, PARENT, SHARED, WORK, inputs, owner

from domainprompt.data.e5_review import (
    LEXICAL,
    NEAR,
    PILOT_LEXICAL,
    PILOT_LIMIT,
    encode,
    screen,
)
from domainprompt.data.expansion import DEST, LANGUAGES, REV
from domainprompt.data.expansion_audit import BASE, DEV, PILOT, qwen_lengths
from domainprompt.data.phase2 import ROOT, digest, encoded, normalized, read_config, require

SCAN = WORK / "codex/global"
ASSIGN = SHARED / "assignment.json"


def read_lines(path: Path) -> list:
    with path.open(encoding="utf-8") as f:
        return [json.loads(line) for line in f]


def write_lines(path: Path, rows: list) -> None:
    with path.open("xb") as f:
        for r in rows:
            f.write(encoded(r))


def assignments() -> dict:
    meta = json.loads(ASSIGN.read_bytes())
    require(meta["parent"] == PARENT and meta["partners"] == inputs(), "input drift")
    rows = {}
    for name in OWNERS:
        path = SHARED / f"{name}.jsonl"
        require(digest(path) == meta["owners"][name]["sha256"], "assignment drift")
        batch = read_lines(path)
        require(len(batch) == 5050, "allocation")
        for p in batch:
            g = p["group_id"]
            require(owner(p) == name and g not in rows, "overlap")
            rows[g] = p
    return dict(sorted(rows.items()))


def lengths(pairs: list) -> tuple[dict, dict]:
    from transformers import AutoTokenizer

    tokenizer = AutoTokenizer.from_pretrained(BASE, local_files_only=True, trust_remote_code=False)
    previews = []
    sizes = {}
    system = read_config("experiments/e00_pilot.yaml")["system_prompt"]
    for p in pairs:
        if p["origin"] != "partner":
            continue
        key = p["group_id"]
        sizes[key] = {}
        for lang in LANGUAGES:
            chat = [
                dict(role=role, content=s)
                for role, s in [
                    ("system", system),
                    ("user", p[lang]["prompt"]),
                    ("assistant", p[lang]["target"]),
                ]
            ]
            a = len(
                tokenizer.apply_chat_template(
                    chat[:2], add_generation_prompt=True, return_dict=False, truncation=False
                )
            )
            b = (
                len(
                    tokenizer.apply_chat_template(
                        chat, add_generation_prompt=False, return_dict=False, truncation=False
                    )
                )
                - a
            )
            sizes[key][lang] = [a, b]
            if a <= 768 and b <= 256 and a + b <= 1024:
                previews.append(dict(messages=chat))
    checked = qwen_lengths(previews)
    return sizes, checked


def run(folder: Path) -> None:
    import torch
    import transformers

    started = datetime.now().astimezone()
    rows = assignments()
    pairs = [p for p in rows.values() if not p["withheld"]]
    parent = json.loads((DEST / "manifest.json").read_bytes())
    require(
        all(digest(p) == parent["e5"]["development_hashes"][p.name] for p in [DEV, PILOT]),
        "development hash mismatch",
    )
    require(
        digest(ROOT / "configs/experiments/e00_pilot.yaml")
        == parent["inputs"]["configs/experiments/e00_pilot.yaml"],
        "system drift",
    )
    refs = [
        (prefix + "-" + c["id"], c["prompt"])
        for prefix, file in (("E00", DEV), ("E01", PILOT))
        for c in json.loads(file.read_bytes())["cases"]
    ]
    sizes, qwen = lengths(pairs)
    prompts = [p[lang]["prompt"] for p in pairs for lang in LANGUAGES]
    distinct = len(set(map(normalized, prompts)))
    print("E5", len(prompts), "inputs and", len(refs), "references", flush=True)
    source_count = len(prompts)
    prompts.extend(s for _, s in refs)
    vectors, encoder = encode(prompts)
    print("E5 encoding completed", flush=True)
    with torch.inference_mode():
        results, edges = screen(vectors, pairs, refs, prompts)
    del vectors
    for row in results:
        if row["group_id"] in sizes:
            row["qwen"] = sizes[row["group_id"]]
    write_lines(folder / "scores.jsonl", results)
    write_lines(folder / "edges.jsonl", edges)
    counts = Counter()
    for edge in edges:
        a, b = (rows[edge[k]] for k in ("left", "right"))
        counts["between_owners"] += int(owner(a) != owner(b))
        counts["across_sources"] += int(a["origin"] != b["origin"])
        counts["same_template"] += int(a["pattern"] is not None and a["pattern"] == b["pattern"])
        counts["same_family"] += int(a["family_id"] == b["family_id"])
        counts["e5"] += int(edge["cosine"] >= NEAR)
        counts["lexical"] += int(edge["jaccard"] >= LEXICAL)
    driver = None
    if torch.cuda.is_available():
        driver = subprocess.check_output(
            ["nvidia-smi", "--query-gpu=driver_version", "--format=csv,noheader"], text=True
        ).strip()
    finished = datetime.now().astimezone()
    stats = dict(
        id="dp25-e5-v1",
        task="DP-011",
        rq="RQ2 preparation",
        started=started.isoformat(),
        finished=finished.isoformat(),
        seconds=(finished - started).total_seconds(),
        parent_revision=REV,
        parent_manifest=PARENT,
        assignment_sha256=digest(ASSIGN),
        input_groups=len(rows),
        groups_scored=len(pairs),
        withheld=len(rows) - len(pairs),
        normalized_duplicates=source_count - distinct,
        edges=len(edges),
        counts=counts,
        pilot_flags=sum(r["pilot_flag"] for r in results),
        development_rows=len(refs),
        development_sha256=parent["e5"]["development_hashes"],
        qwen_partner_in_budget=qwen,
        thresholds=dict(e5=NEAR, lexical=LEXICAL, pilot=PILOT_LIMIT, pilot_lexical=PILOT_LEXICAL),
        encoder=encoder,
        torch=torch.__version__,
        transformers=transformers.__version__,
        python=platform.python_version(),
        os=platform.platform(),
        cuda=torch.version.cuda,
        driver=driver,
        approved_for_training=False,
        approved_for_evaluation=False,
        adapter=None,
        index=None,
        inputs={
            s: digest(ROOT / s)
            for s in [
                "scripts/data/assign_e5.py",
                "scripts/data/check_partner.py",
                "scripts/data/screen_e5.py",
                "src/domainprompt/data/e5_review.py",
                "src/domainprompt/data/expansion_audit.py",
                "src/domainprompt/data/phase2.py",
                "src/domainprompt/data/expansion.py",
                "src/domainprompt/data/leakage.py",
                "requirements/phase02-win-py311.lock",
                "requirements/phase01-win-py311.lock",
            ]
        },
        files={p.name: digest(p) for p in folder.iterdir()},
    )
    (folder / "manifest.json").write_text(
        json.dumps(stats, indent=2, sort_keys=True) + "\n", encoding="utf-8", newline="\n"
    )
    print("Completed", counts, "pilot flags", stats["pilot_flags"], flush=True)


def main() -> None:
    require(not SCAN.exists(), "preserve existing scan")
    with tempfile.TemporaryDirectory(dir=SCAN.parent) as tmp:
        folder = Path(tmp) / "global"
        folder.mkdir()
        run(folder)
        folder.rename(SCAN)


if __name__ == "__main__":
    main()
