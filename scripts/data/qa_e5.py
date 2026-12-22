"""Write Codex content checks or validate one completed handoff without executing its files."""

import argparse
import json
import re
from collections import Counter
from pathlib import Path

from scripts.data.assign_e5 import OWNERS, SHARED, WORK, owner
from scripts.data.screen_e5 import SCAN, assignments, read_lines, write_lines

from domainprompt.data.expansion import LANGUAGES, check_pair
from domainprompt.data.phase2 import ROOT, VIETNAMESE, digest, normalized, require

NOTES = ROOT / "configs/datasets/e5_codex_notes.tsv"
KEYS = {"group_id", "status", "method", "issues", "note", "human_verified"}


def validate_results(batch: dict, rows: list) -> dict:
    result = {}
    for r in rows:
        g = r["group_id"]
        require(g in batch and g not in result and set(r) == KEYS, "schema or assignment mismatch")
        require(
            r["human_verified"] is False
            and r["status"] in {"clear", "needs_review", "hold"}
            and r["method"] in {"rules", "ai_review", "withheld"},
            g + " scope",
        )
        require(
            isinstance(r["issues"], list)
            and all(re.fullmatch("[a-z][a-z_0-9]*", s) for s in r["issues"])
            and (r["status"] == "clear") == (not r["issues"]),
            g + " issues",
        )
        require(isinstance(r["note"], str) and len(r["note"]) < 1500, g + " note")
        require(batch[g]["withheld"] == (r["method"] == "withheld"), g + " quarantine")
        if batch[g]["withheld"]:
            require(r["status"] == "hold" and set(batch[g]["issues"]) <= set(r["issues"]), g)
        result[g] = r
    require(result.keys() == batch.keys(), "incomplete handoff")
    return result


def over_budget(score: dict) -> bool:
    return any(a > 768 or b > 256 or a + b > 1024 for a, b in score.get("qwen", {}).values())


def check_a(batch: dict, scores: dict) -> list:
    reviewed = {}
    for line in NOTES.read_text(encoding="utf8").splitlines():
        g, issue, note = line.split("\t")
        require(g in batch and g not in reviewed, g + " note")
        reviewed[g] = (issue, note)
    freq = Counter(
        normalized(p[lang]["prompt"])
        for p in batch.values()
        if not p["withheld"]
        for lang in LANGUAGES
    )
    results = []
    for g, p in batch.items():
        issues = set(p["issues"])
        if p["withheld"]:
            method = "withheld"
            note = "Chỉ nhận ID và mã cảnh báo. Giữ riêng để rà phạm vi và thông tin cá nhân."
            status = "hold"
        else:
            method = "rules"
            note = "Chưa phát hiện lỗi theo quy tắc văn bản."
            for lang in LANGUAGES:
                prompt, target = p[lang]["prompt"], p[lang]["target"]
                try:
                    check_pair(lang, prompt, target, p["action"] == "clarify")
                except ValueError as e:
                    issues.add("strict_" + str(e).split()[-1].lower())
                if freq[normalized(prompt)] > 1:
                    issues.add("duplicate_text")
                if lang == "vi" and not all(VIETNAMESE.search(s) for s in [prompt, target]):
                    issues.add("language")
                if lang == "en" and re.search(r"\ba 8\d-minute\b", target, re.I):
                    issues.add("english_article")
                    note = "Cần sửa mạo từ trước số phút bắt đầu bằng tám trong bản tiếng Anh."
                if lang == "en" and re.search(r"\b(the the|a an|an an)\b", target, re.I):
                    issues.add("repeated_word")
            if g in reviewed:
                method = "ai_review"
                issue, note = reviewed[g]
                if issue != "-":
                    issues.add(issue)
            require(p["origin"] != "partner" or method == "ai_review", g + " unreviewed partner")
            if over_budget(scores[g]):
                issues.add("qwen_length")
            status = "needs_review" if issues else "clear"
        results.append(
            dict(
                group_id=g,
                method=method,
                status=status,
                issues=sorted(issues),
                note=note,
                human_verified=False,
            )
        )
    return results


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("task", choices=["write_a", *OWNERS])
    task = parser.parse_args().task
    name = "codex" if task == "write_a" else task
    path = WORK / name / "checks.jsonl"
    summary = path.with_name("summary.md")
    batch = {g: p for g, p in assignments().items() if owner(p) == name}
    if task == "write_a":
        require(not path.exists() and not summary.exists(), "protect existing work")
        scores = {s["group_id"]: s for s in read_lines(SCAN / "scores.jsonl")}
        results = check_a(batch, scores)
        validate_results(batch, results)
        write_lines(path, results)
    require(path.resolve().parent == (WORK / name).resolve(), "path")
    results = validate_results(batch, read_lines(path))
    counts = {k: dict(Counter(r[k] for r in results.values())) for k in ("method", "status")}
    print(name, counts)
    if task == "write_a":
        counts.update(
            {k: dict(Counter(r[k] for r in batch.values())) for k in ("domain", "origin")}
        )
        lines = [
            "# Codex · Nửa A · DP-011",
            "",
            "Đã kiểm nội dung theo quy tắc. Phép so E5 toàn bộ hai bên nằm riêng trong global/.",
            "Đọc hai ngôn ngữ của các cặp có ghi chú AI. "
            "Cờ clear chỉ áp dụng cho nội dung đã kiểm.",
            "Không xác nhận nhãn, không gộp partner và không cấp quyền huấn luyện.",
            "",
            "## Thống kê",
            "",
            "~~~json",
            json.dumps(counts, indent=2),
            "~~~",
            "",
            "## Cần ưu tiên",
            "",
            "Rà EXT-G-00014 về lệch trường đầu ra và EXT-S-00001 về suy diễn từ log.",
            "Giữ riêng các ID bị chặn. Các trường hợp strict_numbers có thể chỉ khác cách đánh số.",
            "",
            "## Dấu kiểm SHA-256",
            "",
        ]
        for file in [SHARED / "codex.jsonl", path, NOTES, Path(__file__)]:
            lines.append(f"- {file.name} · {digest(file)}")
        with summary.open("x", encoding="utf8", newline="\n") as f:
            f.write("\n".join(lines) + "\n")


if __name__ == "__main__":
    main()
