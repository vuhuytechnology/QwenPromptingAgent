# Kế hoạch kiểm thử

Ba kiểm thử CPU ở [test_e00.py](unit/test_e00.py) kiểm phân vị, tập ca development, tách nhãn và thống kê lượt lặp. Chạy `.\.venv\Scripts\python.exe -m unittest discover -s tests/unit -v`. Kiểm tra GPU thực hiện riêng bằng [CLI E00](../scripts/inference/e00.py). Kiểm mask SFT, tích hợp retrieval và benchmark thuộc giai đoạn sau.

Phase 3 kiểm CPU từ gốc bằng `.venv-phase02/Scripts/python.exe -m pytest -q tests/unit tests/integration/test_e01.py`. Kiểm riêng quyền ví dụ, thứ tự chat, ngân sách, chấm, bản ghi E01 và phiếu ẩn danh. Không chạy kiểm thử tích hợp của Phase 2 trong phiên phát triển E01 vì phần đó cần đọc tệp kín.

Sau Phase 0, dùng fixture nhỏ có quyền, tách ca GPU, chặn mạng ngoài cho test thông thường. Không chạy mã từ raw. Kiểm lỗi vượt context, input rỗng và nguồn xung đột theo [tiêu chí](../planning/ACCEPTANCE_CRITERIA.md).
