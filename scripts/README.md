# Tiện ích dòng lệnh (`scripts/`)

Tất cả script được thiết kế để chạy cục bộ từ thư mục gốc dự án với `PYTHONPATH=src` và môi trường Python 3.11 đã khóa tương ứng (`.venv`, `.venv-phase02`, `.venv-phase04`, `.venv-phase05`). Logic cốt lõi có thể tái sử dụng và kiểm thử nằm trong `src/domainprompt/`.

- **`scripts/data/`:** Xây dựng và xác minh `p2-rc1` (`phase2.py`, `check_long_inputs.py`), pipeline mở rộng dữ liệu song ngữ, sàng lọc E5/Jaccard, rà lỗi nhãn (`audit_labels.py`, `apply_label_qa.py`), chia split theo họ (`split_e02.py`) và tạo bản sửa remedial (`remedial.py`).
- **`scripts/training/`:** Kiểm tra NF4/mask (`probe_e02.py`), huấn luyện QLoRA 1 epoch (`e02.py`, `e02_fast.py`, `epoch_one.py`), hiệu chỉnh v2 (`remedial.py`) cùng các script theo dõi PowerShell (`start_fast.ps1`, `watch_e02.ps1`, `dashboard.py`).
- **`scripts/inference/`:** Chạy suy luận và đo độ trễ cho E00 (`e00.py`), E01 (`e01.py`, `e01_frame.py`), E02 (`e02.ps1`, `e02_latency.py`, `remedial_latency.py`), E03 (`e03.ps1`), E04 (`e04.ps1`) và nhánh hậu xử lý thử nghiệm (`bilingual.py`, `clarify.py`).
- **`scripts/evaluation/`:** Đánh giá holdout toàn tập `e02-long-v1` (`e02_holdout.py`, `e02_holdout_analyze.py`), kiểm tra phạt lặp tự sinh (`penalty_generation.py`, `score_penalty_generation.py`), đối chiếu DP-018 / v2 / E03 / E04 / Phase 7 (`dp018.py`, `remedial.py`, `verify_e03.py`, `score_e04.py`, `verify_phase07.py`).

Xem quy ước lập trình và an toàn nguồn tại [AGENTS.md](../AGENTS.md) và hướng dẫn môi trường tại [docs/17_setup_guide.md](../docs/17_setup_guide.md).
