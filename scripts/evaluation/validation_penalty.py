"""Paired validation-only check from frozen E02 CSVs. No model or test access."""

import csv
import json
from collections import defaultdict

import numpy as np

from domainprompt.training.inputs import ROOT, check, sha

RUN = ROOT / "experiments/E02_sft_qlora/E02_holdout_20261222T125610+0700"


def comparison(rows: list[dict[str, str]]) -> tuple:
    # Columns hold n, number exact without penalty, with penalty, and changes.
    clusters = defaultdict(lambda: defaultdict(lambda: np.zeros(5, dtype=np.int64)))
    for row in rows:
        raw, penalized = int(row["raw_exact_match"]), int(row["pen_exact_match"])
        clusters[row["domain"]][row["block"]] += (
            1,
            raw,
            penalized,
            raw > penalized,
            raw < penalized,
        )
    rng = np.random.default_rng(42)
    totals = np.zeros(5, dtype=np.int64)
    sims = np.zeros((10000, 5), dtype=np.int64)
    for domain in sorted(clusters):
        blocks = clusters[domain]
        values = np.stack([blocks[b] for b in sorted(blocks)])
        totals += values.sum(0)
        ids = rng.integers(len(values), size=(len(sims), len(values)))
        sims += values[ids].sum(axis=1)
    diff = 100 * (sims[:, 1] - sims[:, 2]) / sims[:, 0]
    lo, hi = np.quantile(diff, [0.025, 0.975])
    return (*totals, 100 * (totals[1] - totals[2]) / totals[0], lo, hi)


def validated(model: str) -> list[dict[str, str]]:
    stage = "tf_validation_" + model
    path = RUN / (stage + ".csv")
    expected = json.loads((RUN / "status.json").read_bytes())["stages"][stage]
    check(sha(path) == expected["sha256"] and expected["status"] == "completed", "Stage drift")
    with path.open(encoding="utf-8-sig") as file:
        rows = list(csv.DictReader(file))
    check(
        len(rows) == 2968 and all(r["split"] == "validation" and r["model"] == model for r in rows),
        "Coverage",
    )
    return rows


def report() -> str:
    out = [
        "# E02 · Ảnh hưởng của phạt lặp trên validation",
        "",
        "Ngày 22/12/2026. Đối chiếu trên cùng 2.968 mẫu validation e02-long-v1 cho từng phiên bản. "
        "Mỗi bước đều có tiền tố nhãn đúng. Dùng hai cột điểm đã lưu trước và sau phạt lặp. "
        "Giữ nguyên cấu hình 1,1. Không chạy lại mô hình hoặc đọc nội dung test.",
        "",
        "| Bản | Nhóm | n | Khớp ở 1,1 | Khớp ở 1,0 | Thêm khi bỏ phạt | "
        "Mất khi bỏ phạt | Chênh lệch (điểm %) | Khoảng 95% |",
        "|---|---|---:|---:|---:|---:|---:|---:|---:|",
    ]
    for model in ("v1", "v2"):
        rows = validated(model)
        for action, name in [("", "Tổng"), ("rewrite", "Viết lại"), ("clarify", "Hỏi rõ")]:
            n, raw, pen, gain, loss, delta, lo, hi = comparison(
                [r for r in rows if not action or r["action"] == action]
            )
            out.append(
                (
                    f"| {model} | {name} | {n} | {pen} | {raw} | {gain} | {loss} | "
                    f"{delta:+.2f} | {lo:+.2f} đến {hi:+.2f} |"
                ).replace(".", ",")
            )
    out += [
        "",
        "Trên v1, bỏ phạt làm tăng số mẫu khớp từ 890 lên 1.028 "
        "nhưng cũng làm 94 mẫu đang khớp chuyển thành trượt. "
        "Mức tăng về khớp nhãn chưa đủ để kết luận đầu ra tự sinh bớt lỗi hay không lặp câu.",
        "",
        "Đây là phân tích bổ sung sau khi xem kết quả. Bootstrap 10.000 lần "
        "với seed 42 trên các block trong từng miền, "
        "giữ cả hai ngôn ngữ. Các khoảng mang tính mô tả. "
        "Tổng và từng hành động được lấy mẫu riêng.",
        "",
        "[Kết quả chính](E02_HOLDOUT.md) · "
        "[Mã tái tính](../scripts/evaluation/validation_penalty.py) · "
        "[Nguồn điểm](../experiments/E02_sft_qlora/E02_holdout_20261222T125610+0700/status.json).",
    ]
    return "\n".join(out) + "\n"


if __name__ == "__main__":
    print(report(), end="")
