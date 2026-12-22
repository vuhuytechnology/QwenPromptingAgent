"""Stratified development inputs and per-request latency summaries for E02."""

import json
import math
from pathlib import Path
from statistics import mean

import numpy as np

from domainprompt.training.inputs import CACHE, SPLIT, check, sha


def cases(meta: dict, quantiles: list[float]) -> list[dict]:
    path = CACHE / "validation.npz"
    check(sha(path) == meta["validation"]["sha256"], "Validation token cache drift")
    with np.load(path, allow_pickle=False) as data:
        lengths = data["prefix"].tolist()
    groups = {}
    with (SPLIT / "validation.jsonl").open(encoding="utf8") as file:
        for length, line in zip(lengths, file, strict=True):
            row = json.loads(line)
            check(row["split"] == "validation", "Unexpected split")
            key = row["lang"] + "_" + row["action"]
            groups.setdefault(key, []).append((length, row["prompt"]))
    check(set(groups) == {"vi_rewrite", "en_rewrite", "vi_clarify", "en_clarify"}, "Groups drift")
    result = []
    for key, pool in sorted(groups.items()):
        pool.sort(key=lambda r: r[0])
        for q in quantiles:
            length, text = pool[round((len(pool) - 1) * q)]
            result.append(dict(case=f"{key}_q{round(100 * q)}", length=length, text=text))
    return result


def distribution(values: list[float]) -> dict:
    ordered = sorted(x for x in values if x is not None)
    if not ordered:
        return {"n": 0, "mean": None, "p50": None, "p95": None}
    return dict(
        n=len(ordered),
        mean=mean(ordered),
        p50=float(np.median(ordered)),
        p95=ordered[math.ceil(0.95 * len(ordered)) - 1],
    )


def summary(rows: list[dict]) -> dict:
    stats = {
        key: distribution([r[key] for r in rows])
        for key in ("ttft_ms", "tpot_ms", "tps", "e2e_ms", "input_tokens", "output_tokens")
    }
    total = sum(r["output_tokens"] for r in rows)
    return dict(
        stats,
        n=len(rows),
        tokens=total,
        throughput=1000 * total / sum(r["e2e_ms"] for r in rows),
        clipped=sum(r["stop"] == "length" for r in rows),
        empty=sum(not r["output_tokens"] for r in rows),
    )


def compare(rows: list[dict], modes: list[str]) -> dict:
    series = {m: [r for r in rows if r["mode"] == m] for m in modes}
    metrics = {m: summary(group) for m, group in series.items()}

    def outputs(group: list[dict]) -> dict:
        return {(r["case"], r["repeat"]): (r["digest"], r["eos"]) for r in group}

    base = outputs(series["generate"])
    check(
        all(
            len(group) == len(base) and outputs(group).keys() == base.keys()
            for group in series.values()
        ),
        "Unpaired requests",
    )
    for mode, group in series.items():
        current = outputs(group)
        metrics[mode]["equal_to_generate"] = sum(base[k] == current[k] for k in base)
        if "eager" in series:
            eager = outputs(series["eager"])
            metrics[mode]["equal_to_eager"] = sum(eager[k] == current[k] for k in base)
    eligible = [
        mode
        for mode, s in metrics.items()
        if s["equal_to_generate"] == len(base) and s["empty"] == 0
    ]
    check("generate" in eligible, "Empty baseline response")
    winner = min(eligible, key=lambda m: metrics[m]["e2e_ms"]["mean"])
    return dict(metrics=metrics, selected=winner)


def write_report(folder: Path, record: dict) -> None:
    stats = record["metrics"]
    lines = [
        "# E02 · Độ trễ suy luận trên máy cục bộ",
        "",
        f"Checkpoint {record['checkpoint']} · {record['device']} · BF16 + LoRA · batch 1.",
        f"Mỗi chế độ có {stats['generate']['n']} request đã làm nóng. "
        "Giá trị trong ô là trung bình / p50 / p95. TPS gộp dùng tổng token chia tổng giây E2E.",
        "",
        "| Chế độ | TTFT ms | TPOT ms | TPS gộp | E2E ms | Khớp generate |",
        "|---|---:|---:|---:|---:|---:|",
    ]

    def fmt(item: dict) -> str:
        return " / ".join(
            f"{item[k]:.2f}" if item[k] is not None else "–" for k in ("mean", "p50", "p95")
        )

    for mode, s in stats.items():
        lines.append(
            f"| {mode} | {fmt(s['ttft_ms'])} | {fmt(s['tpot_ms'])} | "
            f"{s['throughput']:.2f} | {fmt(s['e2e_ms'])} | "
            f"{s['equal_to_generate']}/{s['n']} |"
        )
    lines.extend(
        [
            "",
            f"Chế độ đã chọn **{record['selected']}** theo E2E trung bình thấp nhất "
            "trong các nhánh khớp chuỗi token và EOS với generate trên toàn bộ mẫu.",
            "Đây là phép đo nội bộ, không đánh giá chất lượng trên test. "
            "Xem RUN.md ở thư mục cha để biết cách đo và giới hạn.",
            "",
            f"Thời gian nạp {record['load_seconds']:.2f} giây. "
            f"Thiết lập các chế độ (giây) {record['setup_seconds']}.",
        ]
    )
    (folder / "report.md").write_text("\n".join(lines) + "\n", encoding="utf8")
