# 17 · Môi trường và cách tái lập

## Những gì hiện có

Workspace `D:\qwenforprompting` chạy PowerShell 5.1, Git 2.52.0.windows.1, curl 8.18.0 và uv 0.11.21. Python mặc định thuộc 3.13. Launcher liệt kê Python 3.11 từ Windows Store nhưng `py -3.11 --version` lỗi “The system cannot find the file specified”. uv đã đặt CPython 3.11.15 dưới `.tools/python` và tạo `.venv` trong dự án. Cả hai đều bị Git bỏ qua. Không cần kích hoạt shell hay thay ExecutionPolicy.

Kiểm tra chỉ đọc bằng `.\.venv\Scripts\python.exe --version`, `uv pip list --python .venv\Scripts\python.exe`, `git status --short --branch` và `nvidia-smi`. DuckDB CLI và check-jsonschema được gọi bằng uvx trong môi trường công cụ tách biệt. Venv của Phase 1 hiện có 25 package, gồm PyTorch và Transformers.

Khi phục hồi ở máy mới, cài Git và uv, chọn CPython x64 3.11.15 đã có hoặc đặt biến phiên `UV_PYTHON_INSTALL_DIR` vào thư mục .tools/python thuộc gốc mới, rồi dùng `uv venv --managed-python --python 3.11.15 .venv` nếu chưa có venv. Không sao chép junction hay môi trường Windows sang Linux. Khôi phục raw có kiểm checksum theo [biên bản](../data/DOWNLOAD_REPORT.md).

## Tái lập E00 trên Windows x64

Ngày 20/12/2026 đã kiểm đủ 25 phiên bản trong [lock Phase 1](../requirements/phase01-win-py311.lock), gồm torch 2.8.0+cu128, Transformers 4.57.6, Hugging Face Hub 0.36.2 và Safetensors 0.7.0. [Manifest tối thiểu](../requirements/phase01.in) tách E00 khỏi nhóm dữ liệu và huấn luyện. Trên máy hiện tại đã khôi phục wheel từ bản tải được xác minh SHA-256, cài lại bằng uv và kiểm phiên bản từng package. Không cần tải hoặc cài lại nếu dùng nguyên môi trường đã kiểm.

**Máy mới.** Từ gốc dự án, tạo venv Python 3.11.15 như trên. Dùng `uv pip install --python .venv/Scripts/python.exe --require-hashes -r requirements/phase01-win-py311.lock`. Lock có URL wheel CUDA chính thức. Đã đối chiếu lock với môi trường thực, chưa thử tái dựng toàn bộ từ đầu bằng lệnh này trên máy khác.

**Kiểm tra trước khi chạy.** Dùng `uv pip check --python .venv/Scripts/python.exe` và `.\.venv\Scripts\python.exe -m unittest discover -s tests/unit -v`. Kiểm tra GPU bằng lệnh hardware, khôi phục 9 tệp Qwen theo [hồ sơ model](../models/README.md) nếu cần, sau đó verify. Chỉ chạy pilot khi hai bước kiểm tra đã thành công.

```powershell
.\.venv\Scripts\python.exe -X utf8 scripts/inference/e00.py hardware
.\.venv\Scripts\python.exe -X utf8 scripts/inference/e00.py verify
.\.venv\Scripts\python.exe -X utf8 scripts/inference/e00.py pilot
```

Khi cần kiểm khả năng lặp, gọi lại lệnh pilot trong tiến trình mới sau khi lần thứ nhất kết thúc. So sánh `tokens_sha256` theo `case_id` trong 5 tệp round của mỗi run. Mỗi lệnh lưu hồ sơ riêng trong [E00](../experiments/E00_original_model/). CLI chỉ đọc tệp cục bộ, không cho phép chạy mã Hub. Giữ nguyên các tệp cấu hình và ca development đã băm để so sánh được. Đọc [quy trình đo](../experiments/E00_original_model/PROTOCOL.md) trước khi diễn giải số liệu.

## Phân nhóm dependency ứng viên

| Manifest | Vai trò và giới hạn |
|---|---|
| [base](../requirements/base.txt) | PyTorch GPU, Transformers, Hub, Accelerate, Safetensors. Datasets, Pandas, NumPy, PyArrow và Pydantic kiểm dữ liệu. PyYAML đọc cấu hình |
| [training](../requirements/training.txt) | Kế thừa base, PEFT, TRL, BitsAndBytes và MLflow cục bộ. Chưa cần trong Phase 0 |
| [retrieval](../requirements/retrieval.txt) | Sentence Transformers, SentencePiece và ChromaDB. FAISS CPU là lựa chọn thay thế cần xác nhận wheel |
| [evaluation](../requirements/evaluation.txt) | Scikit-learn, SciPy, Evaluate, ROUGE và BERTScore. Judge và human review cần protocol riêng |
| [application](../requirements/application.txt) | Streamlit và Plotly cho demo, FastAPI/Uvicorn để tích hợp khi cần |
| [development](../requirements/development.txt) | Ruff, Pytest, Jupyter và JupyterLab. Docker hoãn, không phải package Python của dự án |

## Lựa chọn cho môi trường mở rộng hoặc thao tác cài thủ công

1. Xác nhận dung lượng cho cache wheel, model, log và rollback. Ghi OS, driver, nguồn điện và trạng thái GPU. Dùng [bảng kiểm phần cứng](13_hardware_optimization.md).
2. Thử Windows native trước. Chọn **riêng torch** từ [index CUDA 12.8 chính thức](https://download.pytorch.org/whl/cu128/torch/) với build 2.8.0+cu128 cp311 win_amd64. Trong venv sạch có thể cài torch riêng bằng `uv pip install --index-url https://download.pytorch.org/whl/cu128 torch==2.8.0+cu128` rồi mới dùng `uv pip install -r requirements/base.txt` với PyPI, giữ bản torch đã thỏa mãn. Không dùng PyPI đơn thuần để tìm build +cu128. Xem lại cảnh báo bảo mật và wheel trước cài.
3. Kiểm dependency thực qua `uv pip check`, ghi runtime CUDA, arch list và kernel smoke test. Nếu đạt, khóa phiên bản bắc cầu, nguồn wheel, hash và phiên bản driver theo OS. Chỉ tải weights từ đúng revision sau khi có yêu cầu. Dùng Safetensors và tắt remote code.
4. Tách nhóm học, retrieval và giao diện. Kiểm thêm NF4 khi cần. Khi DLL native không khả dụng, cân nhắc WSL2 Linux x86-64 với driver Windows, môi trường riêng trên filesystem Linux. Không cài driver NVIDIA Linux đè lớp WSL. Xác minh lại GPU và khóa dependency riêng. Chưa cấu hình WSL2 trong Phase 0.

**Vì sao chọn nhóm này?** Bản torch đã có wheel đúng ABI. BitsAndBytes 0.48.2 có wheel win_amd64, yêu cầu torch từ 2.3 và dưới 3. TRL 0.23.1 yêu cầu Transformers từ 4.56.1, Datasets từ 3 và Accelerate từ 1.4. Transformers 4.57.6 nằm trong nhánh 4.x phù hợp candidate Sentence Transformers 5.2.0 và Hub 0.x. PEFT 0.17.1 là ứng viên cùng nhóm API. Đã đối chiếu một số ràng buộc trực tiếp qua [metadata package](19_references.md). Lock của Phase 1 chỉ áp dụng cho E00. Chưa xác minh các nhóm mở rộng.

Nghiệm thu môi trường thực nghiệm bằng log cài sạch, kiểm kernel thực tế, manifest khóa và run lặp. `pyproject.toml` chỉ giữ metadata và quy ước công cụ, không tự cài stack.
