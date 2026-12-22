"""Apply the accepted DP-011 QA edits to a separate review revision."""

import hashlib
import json
from collections import Counter
from pathlib import Path

from scripts.data.audit_labels import OUT as QA
from scripts.data.audit_labels import PARENT, RIGHTS, checks, patched, proposal, write
from scripts.data.check_long import tokenizer_check
from scripts.data.release_complete import DST
from scripts.data.scan_long_both import references
from scripts.data.select_long import lines, texts

from domainprompt.data.e5_review import (
    LEXICAL,
    NEAR,
    PILOT_LEXICAL,
    PILOT_LIMIT,
    encode,
    grams,
    jaccard,
)
from domainprompt.data.long_cases import LANGS
from domainprompt.data.phase2 import ROOT, digest, normalized, require

REV = "long-v2-qa1-applied"
OUT = DST.parent / REV
QA_SHA = "75db5fdad3ca196376fa505e4b09331229efa1f6aa57f5a24f2ce0eac2637a60"


def apply_one(row: dict, decision: dict, change: dict | None) -> tuple:
    g = row["group_id"]
    sha = hashlib.sha256(json.dumps(row, sort_keys=True, ensure_ascii=False).encode()).hexdigest()
    require(sha == decision["sha256"] and decision["group_id"] == g, g + " parent")
    for item in [row, decision] + ([change] if change is not None else []):
        require(all(item[k] is False for k in RIGHTS), g + " permission")
    state = decision["status"]
    if change is not None:
        require(
            change["group_id"] == g and change["sha256"] == sha and change["status"] == state,
            g + " patch",
        )
    if state == "hold":
        return None, []
    if state == "screened":
        require(change is None, g + " unexpected change")
        return row, []
    require(state == "edit" and change is not None and bool(change["patch"]), g + " edit")
    fields = change["patch"]
    require(fields == proposal(row, decision["issues"]), g + " proposal drift")
    new = patched(row, fields)
    synced = []
    if "casing" in decision["issues"]:
        require(row["missing"] == row["vi"]["target"], g + " missing")
        new["missing"] = new["vi"]["target"]
        synced.append("missing")
    if "sessions" in decision["issues"]:
        require(row["intent"] in row["vi"]["prompt"], g + " intent")
        new["intent"] = row["intent"].replace("Lập kế hoạch số chỗ học bù", "Tính số buổi học bù")
        require(
            new["intent"] in new["vi"]["prompt"] and new["intent"] != row["intent"],
            g + " intent sync",
        )
        synced.append("intent")
    require(not checks(new)[1], g + " residual issue")
    new["lengths"] = change["proposed_lengths"]
    return new, synced


def prepare() -> tuple:
    require(
        digest(QA / "manifest.json") == QA_SHA and digest(DST / "candidate_pairs.jsonl") == PARENT,
        "revision",
    )
    meta = json.loads((QA / "manifest.json").read_bytes())
    for path in (DST / "candidate_pairs.jsonl", DST / "manifest.json"):
        require(digest(path) == meta["inputs"][path.relative_to(ROOT).as_posix()], "parent")
    for name in ("audit.jsonl", "proposals.jsonl"):
        require(digest(QA / name) == meta["files"][name], name)
    changes = {p["group_id"]: p for p in lines(QA / "proposals.jsonl")}
    data = []
    edited = []
    changed = []
    ledger = []
    for row, a in zip(lines(DST / "candidate_pairs.jsonl"), lines(QA / "audit.jsonl"), strict=True):
        g = row["group_id"]
        c = changes.pop(g, None)
        new, sync = apply_one(row, a, c)
        fields = sorted(c["patch"]) if new and c else []
        ledger.append(
            dict(
                group_id=g,
                action={"edit": "applied", "hold": "excluded", "screened": "unchanged"}[
                    a["status"]
                ],
                issues=a["issues"],
                fields=fields,
                synced=sync,
                parent_sha256=a["sha256"],
            )
        )
        if new is None:
            continue
        data.append(new)
        if fields:
            edited.append(new)
            if any(k.endswith(".prompt") for k in fields):
                changed.append(len(data) - 1)
    require(
        not changes
        and len({x["group_id"] for x in ledger}) == 15000
        and len(data) == 14839
        and len(edited) == 83
        and len(changed) == 22,
        "coverage",
    )
    return data, edited, changed, ledger


def recheck_prompts(data: list, changed: list) -> dict:
    import torch

    prompts = texts(data)
    refs = [s for _, s in references()]
    matrix, meta = encode(prompts + refs, batch_size=24)
    idx = [2 * i + j for i in changed for j in range(2)]
    sim = matrix[idx] @ matrix.T
    n = len(prompts)
    for pos, i in enumerate(idx):
        sim[pos, 2 * (i // 2) : 2 * (i // 2) + 2] = -2
    score = float(sim[:, :n].max())
    pilot = float(sim[:, n:].max())
    selected = [grams(prompts[i]) for i in idx]
    lex = 0.0
    for j, s in enumerate(prompts):
        b = grams(s)
        for i, a in zip(idx, selected, strict=True):
            if i // 2 != j // 2 and min(len(a), len(b)) >= LEXICAL * max(len(a), len(b)):
                lex = max(lex, jaccard(a, b))
    pilot_lex = max(jaccard(a, grams(s)) for a in selected for s in refs)
    return dict(
        encoder=meta,
        peak_bytes=torch.cuda.max_memory_allocated() if matrix.is_cuda else None,
        changed_pairs=len(changed),
        reference_count=len(refs),
        max_cosine=score,
        pilot_cosine=pilot,
        near=score >= NEAR,
        near_pilot=pilot >= PILOT_LIMIT,
        lexical=lex >= LEXICAL,
        pilot_lexical=pilot_lex >= PILOT_LEXICAL,
    )


def workbook(path: Path, data: list, ledger: list) -> None:
    from openpyxl import Workbook, load_workbook
    from scripts.data.pack_long import height
    from scripts.data.pack_long_both import TABS, cell, tab, theme

    wb = Workbook(write_only=True)
    theme(wb)
    changes = {r["group_id"]: r["fields"] for r in ledger if r["fields"]}
    index = {r["group_id"]: r for r in data}
    home = tab(
        wb, "Tổng quan", ["DomainPrompt", "long-v2-qa1-applied  •  DP-011"], [32, 88], 0, "A2"
    )
    for i, (k, v) in enumerate(
        [
            (
                "Bản nội bộ",
                "14.839 cặp VI–EN, 29.678 dòng. Chưa phê duyệt huấn luyện hoặc đánh giá.",
            ),
            (
                "Đã cập nhật",
                "Đã sửa 83 cặp trên 4 miền. Từng trang xếp các cặp đã sửa lên đầu. Xem cột C.",
            ),
            (
                "Đã loại",
                "161 ID tạm giữ vắng ở cả hai ngôn ngữ. Tra cứu lý do trong decisions.jsonl.",
            ),
        ],
        2,
    ):
        home.row_dimensions[i].height = 40
        home.append([cell(home, k, "alt"), cell(home, v)])
    for domain, title in TABS.items():
        part = [r for r in data if r["domain"] == domain]
        part.sort(key=lambda r: r["group_id"] not in changes)
        home.append(
            [cell(home, title, link=f"'{title}'!A1"), cell(home, f"{len(part)} cặp", "label")]
        )
        sh = tab(
            wb,
            title,
            [
                "ID",
                "Bản",
                "Đã sửa",
                "Yêu cầu",
                "Nhãn AI",
                "Hành động",
                "Token",
                "Khoảng",
                "Họ",
                "Khung",
                "Nguồn",
            ],
            [21, 8, 20, 85, 76, 16, 10, 14, 26, 29, 23],
            len(part) * 2,
        )
        for i, r in enumerate(part):
            g = r["group_id"]
            for j, lang in enumerate(LANGS):
                x, y = r[lang]["prompt"], r[lang]["target"]
                flags = ", ".join(
                    k.split(".")[1] for k in changes.get(g, []) if k.startswith(lang + ".")
                )
                sh.row_dimensions[2 + 2 * i + j].height = max(height(x, 68), height(y, 59))
                values = [
                    g,
                    lang.upper(),
                    flags,
                    x,
                    y,
                    r["action"],
                    r["lengths"][lang],
                    r["band"],
                    r["family_id"],
                    r["pattern_id"],
                    r["source_batch"],
                ]
                sh.append(
                    [
                        cell(
                            sh,
                            v,
                            "note"
                            if k == 2 and flags
                            else "label"
                            if k == 4
                            else "alt"
                            if i % 2
                            else "body",
                        )
                        for k, v in enumerate(values)
                    ]
                )
    wb.save(path)
    wb = load_workbook(path, read_only=True)
    seen = set()
    for domain, title in TABS.items():
        for row in wb[title].iter_rows(min_row=2, values_only=True):
            g, lang = row[0], row[1].lower()
            r = index[g]
            require(
                (g, lang) not in seen
                and r["domain"] == domain
                and row[3:7]
                == (r[lang]["prompt"], r[lang]["target"], r["action"], r["lengths"][lang]),
                g,
            )
            seen.add((g, lang))
    wb.close()
    require(len(seen) == 2 * len(index), "Excel coverage")


def publish(data: list, ledger: list, info: dict, scan: dict) -> None:
    import platform
    from tempfile import TemporaryDirectory

    import torch
    import transformers

    require(info["rows"] == 166 and scan["changed_pairs"] == 22, "check size")
    for k in ("target", "prompt"):
        require(len({normalized(r[lang][k]) for r in data for lang in LANGS}) == 2 * len(data), k)
    require(
        all(r["state"] == "pending_review" and all(r[k] is False for k in RIGHTS) for r in data),
        "rights",
    )
    require(not OUT.exists(), "preserve existing output")
    inputs = [
        QA / "manifest.json",
        QA / "audit.jsonl",
        QA / "proposals.jsonl",
        DST / "manifest.json",
        DST / "candidate_pairs.jsonl",
        Path(__file__).resolve(),
        ROOT / "scripts/data/audit_labels.py",
        ROOT / "scripts/data/check_long.py",
        ROOT / "src/domainprompt/data/e5_review.py",
        ROOT / "scripts/data/scan_long_both.py",
        ROOT / "scripts/data/pack_long_both.py",
        ROOT / "scripts/data/pack_long.py",
        ROOT / "configs/datasets/long_v1.json",
    ]
    with TemporaryDirectory(dir=OUT.parent) as tmp:
        folder = Path(tmp) / REV
        folder.mkdir()
        write(folder / "candidate_pairs.jsonl", data)
        write(folder / "decisions.jsonl", ledger)
        workbook(folder / "review.xlsx", data, ledger)
        manifest = dict(
            revision=REV,
            date="2026-12-21",
            task="DP-011",
            parent=DST.name,
            qa=QA.name,
            pairs=len(data),
            samples=2 * len(data),
            status="pending_review",
            actions=Counter(r["action"] for r in data),
            domains=Counter(r["domain"] for r in data),
            bands=Counter(r["band"] for r in data),
            decisions=Counter(x["action"] for x in ledger),
            edited_fields=Counter(k for x in ledger for k in x["fields"]),
            synced_fields=Counter(k for x in ledger for k in x["synced"]),
            inputs={p.relative_to(ROOT).as_posix(): digest(p) for p in inputs},
            files={p.name: digest(p) for p in folder.iterdir()},
            **RIGHTS,
            python=platform.python_version(),
            torch=torch.__version__,
            transformers=transformers.__version__,
            qwen_edited=info,
            similarity=scan,
            thresholds=dict(
                e5=NEAR, lexical=LEXICAL, pilot_e5=PILOT_LIMIT, pilot_lexical=PILOT_LEXICAL
            ),
        )
        write(folder / "manifest.json", [manifest])
        folder.rename(OUT)
    print("verified", manifest["decisions"], manifest["files"])


def main() -> None:
    data, edited, changed, ledger = prepare()
    sizes, info = tokenizer_check(edited)
    require(sizes == [r["lengths"] for r in edited], "token mismatch")
    scan = recheck_prompts(data, changed)
    print("similarity", scan, flush=True)
    publish(data, ledger, info, scan)


if __name__ == "__main__":
    main()
