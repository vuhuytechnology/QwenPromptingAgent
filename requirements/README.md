# Phạm vi dependency

base dành cho model và dữ liệu. training, retrieval, evaluation kế thừa base. application và development có thể cài tách riêng. Các khoảng phiên bản cần được giải và khóa trong môi trường đích.

Phase 1 dùng [manifest E00](phase01.in) và [lock Windows x64 Python 3.11](phase01-win-py311.lock) với URL torch 2.8.0+cu128 cùng hash. Đã kiểm 25 phiên bản cài đặt. Không dùng lock này cho huấn luyện, WSL2 hoặc ứng dụng. Xem [hướng dẫn môi trường](../docs/17_setup_guide.md).

Phase 2 dùng venv riêng với lock Phase 1 và [lock bổ sung](phase02-win-py311.lock) từ [năm dependency](phase02.in). JSON Schema và RFC 3339 kiểm hợp đồng, PyArrow chỉ đọc cột đề và ID MBPP, openpyxl xuất phiếu, pytest chạy kiểm thử. Đã kiểm 39 package tương thích. Xem [cách chạy](../reports/PHASE_02_DATASET_REPORT.md).

Phase 3 tái sử dụng môi trường Phase 1 cho inference. Dùng môi trường Phase 2 để kiểm dữ liệu và schema, chấm E01, xuất Excel và chạy Pytest. Không cài thêm gói.

Phase 4 có [lock riêng](phase04-win-py311.lock) cho Windows CPython 3.11.15. Dùng `uv venv .venv-phase04 --python 3.11.15` rồi `uv pip install --python .venv-phase04/Scripts/python.exe --require-hashes -r requirements/phase04-win-py311.lock`. Lock giữ 25 phiên bản đã xác minh và thêm [ba gói](phase04.in) cho vòng lặp [QLoRA nội bộ](../reports/PHASE_04_E02_START.md). Không cần TRL hoặc MLflow cho lượt dùng log JSONL này.

Phase 8 (demo Streamlit cục bộ `DP-027`, `DP-028`) có [manifest](phase08.in) và [lock riêng](phase08-win-py311.lock) với 35 package (gồm `streamlit==1.69.0`, giữ nguyên các pin tương thích chung với Phase 4 như `numpy==2.2.6`, `packaging==26.4`, `pyyaml==6.0.5`). Dùng `uv venv .venv-phase08 --python 3.11.15` rồi `uv pip install --python .venv-phase08/Scripts/python.exe --require-hashes -r requirements/phase08-win-py311.lock`. Khi chạy demo qua `scripts/demo/start_streamlit.ps1`, ứng dụng tái sử dụng runtime `.venv-phase04` qua `PYTHONPATH` mà không cài sửa `.venv-phase04`.
