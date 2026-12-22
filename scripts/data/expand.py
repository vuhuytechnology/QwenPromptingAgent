"""Build the immutable review snapshot locally. Run from the repository root."""

import json
import shutil
import tempfile
from collections import Counter
from contextlib import ExitStack
from pathlib import Path

from domainprompt.data.expansion import (
    CACHE,
    CONFIG,
    DEST,
    DOMAINS,
    LANGUAGES,
    REV,
    SEED,
    generate,
    source_lock,
)
from domainprompt.data.expansion_audit import qwen_lengths, semantic
from domainprompt.data.phase2 import ROOT, digest, encoded, require, validate, validators

NOTICE = """# DomainPrompt dp25-v1

Bản nội bộ để rà soát. Toàn bộ nhãn do AI soạn và chưa được người duyệt xác nhận.
Không dùng để huấn luyện, làm ví dụ, đánh giá hay công bố. Các tệp qwen_preview.jsonl
chỉ cho xem cấu trúc hội thoại. Cột missing_information là ghi chú cho người duyệt.
Giữ toàn bộ biến thể cùng family_id và các họ cùng khung trong cùng phía khi chia dữ liệu.
Không chọn ngẫu nhiên từng dòng để làm tập đánh giá.

Dữ kiện đầu vào dùng tên địa danh và tọa độ làm tròn từ Natural Earth, mã và tiêu đề
kiểm soát từ NIST OSCAL, tên mô-đun từ CPython và tên API từ scikit-learn. Chỉ trích
siêu dữ liệu và tạo yêu cầu mới, không chạy mã nguồn. Xem sources.json, licenses/
và locator của mỗi dòng trong lineage.jsonl. Mốc thời gian, lượng người, kết quả và
bối cảnh trong các bài tập đều là giả định. Không có xác nhận của tác giả nguồn.
"""


def build(folder: Path) -> dict:
    lock = source_lock()
    (folder / "licenses").mkdir()
    for m in lock.values():
        file = m["license_file"]["file"]
        shutil.copyfile(CACHE / file, folder / "licenses" / file)
    shutil.copyfile(CONFIG / "dp25_sources.json", folder / "sources.json")
    (folder / "README.md").write_text(NOTICE, encoding="utf-8", newline="\n")
    validator = validators()["optimized_prompt"]
    rows = list(generate(lock))
    expected = {
        f"{d}/{lang}/{a}": n
        for d in DOMAINS
        for lang in LANGUAGES
        for a, n in [("rewrite", 1750), ("clarify", 750)]
    }
    counts = Counter()
    with ExitStack() as stack:
        trace = stack.enter_context((folder / "lineage.jsonl").open("xb"))
        files = {}
        for domain in DOMAINS:
            for lang in LANGUAGES:
                key = f"{domain}/{lang}"
                (folder / key).mkdir(parents=True)
                files[key] = [
                    stack.enter_context((folder / key / name).open("xb"))
                    for name in ["optimized.jsonl", "qwen_preview.jsonl"]
                ]
        for row, preview, lineage in rows:
            validate(validator, row)
            key = f"{row['domain']}/{row['language']}"
            counts[key + "/" + preview["target"]] += 1
            a, b = files[key]
            a.write(encoded(row))
            b.write(encoded(preview))
            trace.write(encoded(lineage))
    require(counts == expected, "unexpected distribution")
    print("Validated", len(rows), flush=True)
    qwen = qwen_lengths([p for _, p, _ in rows])
    print("Qwen", qwen, flush=True)
    e5 = semantic(rows, folder / "neighbors.jsonl")
    print("E5", e5["counts"], flush=True)
    inputs = list(CONFIG.glob("dp25_*")) + [
        Path(__file__),
        ROOT / "src/domainprompt/data/expansion.py",
        ROOT / "src/domainprompt/data/expansion_audit.py",
        ROOT / "src/domainprompt/data/phase2.py",
        ROOT / "src/domainprompt/data/leakage.py",
        ROOT / "configs/experiments/e00_pilot.yaml",
        ROOT / "data/schemas/optimized_prompt.schema.json",
    ]
    manifest = dict(
        revision=REV,
        rows=len(rows),
        groups=len({t["group_id"] for _, _, t in rows}),
        families=len({t["family_id"] for _, _, t in rows}),
        frames=len({t["pattern"] for _, _, t in rows}),
        origins=Counter(t["origin"] for _, _, t in rows),
        counts=counts,
        seed=SEED,
        approved_for_training=False,
        approved_for_evaluation=False,
        human_verified=0,
        split="unsplit_review_pool",
        qwen=qwen,
        e5=e5,
        inputs={p.resolve().relative_to(ROOT).as_posix(): digest(p) for p in inputs},
        files={
            f.relative_to(folder).as_posix(): digest(f) for f in folder.rglob("*") if f.is_file()
        },
    )
    (folder / "manifest.json").write_text(
        json.dumps(manifest, indent=2, sort_keys=True) + "\n", encoding="utf-8", newline="\n"
    )
    return manifest


def main() -> None:
    require(not DEST.exists(), "Existing immutable snapshot")
    DEST.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=DEST.parent) as tmp:
        folder = Path(tmp) / REV
        folder.mkdir()
        build(folder)
        folder.rename(DEST)
    print(DEST, digest(DEST / "manifest.json"))


if __name__ == "__main__":
    main()
