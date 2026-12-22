# DomainPrompt (`QwenPromptingAgent`)

**Domain-Aware Prompt Optimization using Fine-tuned Small Language Models and Retrieval-Augmented Generation**

Nghiên cứu và xây dựng hệ thống tối ưu prompt **song ngữ Việt–Anh** chạy cục bộ trên **laptop 8 GB VRAM** với mô hình `Qwen/Qwen2.5-1.5B-Instruct`. Hệ thống chỉ thực hiện hai hành động: **viết lại prompt rõ ràng hơn** (giữ trọn ý định, con số và ràng buộc) hoặc **đặt câu hỏi làm rõ** khi thiếu dữ kiện quyết định — **không giải hộ** yêu cầu gốc và **không tự bịa thông tin**.

> **Trạng thái hiện tại (22/12/2026):** **E02-v1** (`checkpoint-01484`, QLoRA 1 epoch trên 23.742 mẫu, suy luận BF16 + CUDA Graphs) đang được **giữ làm cấu hình mặc định**. Các nhánh thử nghiệm **E02-v2**, **E03 (RAG)**, **E04 (QLoRA + RAG)** và **hậu xử lý Phase 7** đã có số đo đối chứng đầy đủ nhưng chưa bật mặc định. Xem toàn bộ trạng thái chi tiết tại [planning/PROGRESS.md](planning/PROGRESS.md) và [reports/README.md](reports/README.md).

---

## 1. Kết quả thực nghiệm chính

### 1.1. So sánh các nhánh nghiên cứu (E00 → E04 & Phase 7)

| Nhánh / Giai đoạn | Mô tả | Kết quả đo thực tế | Trạng thái | Báo cáo |
|---|---|---|---|---|
| **E00 · Base Qwen** | `Qwen2.5-1.5B-Instruct` gốc (BF16, SDPA, greedy) | 6/8 ca pilot đúng hành động, còn trả lời hộ & đổi ngôn ngữ; trên 24 ca check E03/E04 đạt `6/24` | Baseline (DONE) | [Phase 1](reports/PHASE_01_BASELINE_REPORT.md) |
| **E01 · Prompting** | 7 nhánh prompt + `e01-frame-v2` (pilot) | `framed_few` đạt `5/16` (12/16 đúng hành động), tốn thêm `+305,5` token input | Pilot khóa (DONE) | [Phase 3](reports/PHASE_03_PROMPT_ENGINEERING.md) |
| **E02-v1 · QLoRA SFT** | 1 epoch / 23.742 mẫu `e02-long-v1`, LoRA `r=16` | **Holdout Val (2.968):** EM `29,99%`, Loss `0,0870`, TokAcc `97,72%` · **Test (2.968):** EM **`28,37%`**, Loss **`0,0893`**, TokAcc **`97,68%`** · Trên 24 ca check E04 đạt **`13/24`** (0 giải hộ, 0 sai tiếng) | **Mặc định** | [E02 Holdout](reports/E02_HOLDOUT.md) · [Excel](reports/E02_holdout_comparison.xlsx) |
| **E02-v2 · Remedial** | Học tiếp 36 bước trên 288 mẫu sửa (không replay) | Pilot đề mới tăng `2/16 → 9/16`, nhưng **Holdout Test tụt xuống EM `5,12%`**, Loss `0,1745` (`−23,25 pp`), giảm lệnh trực tiếp `7/16 → 5/16`, có 1 lỗi hỏi PII thừa | Đối chiếu (không bật) | [E02-v2](reports/E02_V2.md) · [E02 Holdout](reports/E02_HOLDOUT.md) |
| **E02 · Penalty Ablation** | Tự sinh 128 ca validation ở mức phạt `1,10 / 1,05 / 1,00` | Khớp `30 / 39 / 40` trên 128; cả `1,05` và `1,00` đều có 1 ca bị cắt ở 256 token | Giữ `1,10` | [Penalty Gen](reports/E02_PENALTY_GENERATION.md) |
| **E03 · Base + RAG** | FAISS CPU + `multilingual-e5-small` (34 mục / 37 đoạn, `k=1, cos ≥ 0,825`) | Truy xuất `23,54 ms` TB (đúng `8/16` ca có nguồn, `8/8` không chèn ngoài kho); chất lượng `5/24` vs base `6/24` | Pilot nội bộ | [E03 RAG](reports/E03_RAG.md) · [Excel](reports/E03_review.xlsx) |
| **E04 · QLoRA + RAG** | Kết hợp E02-v1 và chỉ mục E03 (96 lượt / 4 nhánh) | `E02-v1` đạt `13/24`, `E04` đạt `9/24` (E2E tăng `494,6 → 873,0 ms`) | Pilot nội bộ | [E04 RAG](reports/E04_RAG.md) · [Excel](reports/E04_review.xlsx) |
| **Phase 7 · Hậu xử lý** | Kiểm tra giữ điều kiện, tách dòng & chặn hỏi PII (72 ca mới) | Tách dòng `11/48 → 20/48` (thuần bố cục); hỏi rõ + chặn PII `11/24 → 15/24` (`16/24` sau sửa), chặn 2 lỗi PII giả lập (`+0,21–0,29 ms`) | Thử nghiệm | [Phase 7](reports/PHASE_07_BILINGUAL.md) · [Excel](reports/Phase07_review.xlsx) |

![E02-v1 vs E02-v2 Holdout Overview](reports/figures/e02_holdout/01_overall_v1_vs_v2.svg)

### 1.2. Hiệu năng suy luận thực tế trên RTX 5050 Laptop 8 GB

Đo trên Windows 11, PyTorch `2.8.0+cu128`, Transformers `4.57.6`, PEFT `0.17.1`, BF16 + LoRA `r=16`, batch 1, greedy, `repetition_penalty=1,10`:

| Cấu hình suy luận | Decode (`tok/s`) | E2E gộp (`tok/s`) | TTFT TB / p50 / p95 | TPOT TB | E2E TB | Peak VRAM (PyTorch) | Khớp `generate` |
|---|---:|---:|---:|---:|---:|---:|---:|
| **E02-v1 · CUDA Graphs (mặc định)** | **~51,4 tok/s** | **~47,8–48,1 tok/s** | **61,7 / 56,1 / 99,8 ms** | **19,5 ms** | **0,97 s** | **2.997 MiB** | **16/16** |
| **E02-v1 · `Transformers generate`** | ~12,7 tok/s | ~10,8–11,6 tok/s | 101,8 / 106,9 / 158,1 ms | 78,8 ms | 4,01 s | 3.055 MiB | 16/16 |
| **E04 · E02-v1 + RAG (24 ca ngắn)** | ~51,4 tok/s | 43,8 tok/s (TB ca) | 85,2 ms (gồm 29,9 ms E5+FAISS) | 19,4 ms | 0,87 s | 3.005 MiB | 10/10 no-hit |

*(Chi tiết độ trễ: [E02-v1 latency](experiments/E02_sft_qlora/E02_fast_20261222T093756+0700/latency_epoch1/20261222T105940+0700/report.md) · [E02-v2 latency](experiments/E02_sft_qlora/E02_v2_20261222T113845+0700/latency/20261222T115120+0700/report.md) · [E04 timing](reports/E04_RAG.md).)*

---

## 2. Cấu trúc thư mục

Repository chỉ lưu **mã nguồn, cấu hình, schema, metadata checksum, log thực nghiệm đã loại PII và báo cáo**. Dữ liệu thô (`data/raw/`), split nội bộ (`data/splits/`), trọng số mô hình (`models/base/`, `models/checkpoints/`, `models/embeddings/`), kho tài liệu raw và vector store (`knowledge_base/raw/`, `knowledge_base/vector_store/`) được cố ý loại khỏi Git qua [.gitignore](.gitignore) để bảo vệ bản quyền, tránh rò rỉ dữ liệu kín và giữ kho gọn nhẹ.

```text
QwenPromptingAgent/
├── README.md                  # Tổng quan dự án, kết quả chính và hướng dẫn chạy
├── ROADMAP.md                 # Lộ trình nghiên cứu 8 tuần
├── CHANGELOG.md               # Nhật ký thay đổi theo từng cột mốc
├── AGENTS.md                  # Quy tắc an toàn, bảo vệ nguồn và quy trình kỹ thuật
├── pyproject.toml             # Cấu hình Python 3.11, Ruff và Pytest
│
├── src/domainprompt/          # Thư viện lõi (kiến trúc src)
│   ├── data/                  # Kiểm tra schema, rà trùng E5/Jaccard, dữ liệu Phase 2
│   ├── prompting/             # Quản lý template E01 và preflight ngân sách token
│   ├── training/              # Nạp dữ liệu khóa, QLoRA NF4, batched causal loss
│   ├── inference/             # Runtime suy luận BF16 + CUDA Graphs (E02/E04)
│   ├── retrieval/             # Tách đoạn, lập chỉ mục FAISS + E5, chèn ngữ cảnh (E03)
│   ├── optimization/          # Hậu xử lý giữ ràng buộc, hỏi rõ và chặn PII (Phase 7)
│   └── evaluation/            # Chấm điểm và tổng hợp ghép cặp
│
├── scripts/                   # Công cụ dòng lệnh (CLI) & PowerShell runners
│   ├── data/                  # Chuẩn bị, rà nhãn, lọc trùng và chia split dữ liệu
│   ├── training/              # Huấn luyện QLoRA E02 và bảng theo dõi terminal
│   ├── inference/             # Chạy tương tác (e02.ps1, e03.ps1, e04.ps1, bilingual, clarify)
│   └── evaluation/            # Đánh giá holdout, ablation phạt lặp, chấm E01/DP018/E03/E04/P7
│
├── tests/                     # 169 kiểm thử tự động (CPU unit + integration E01)
├── configs/                   # Cấu hình YAML cho model, inference, training, retrieval, datasets
├── prompts/                   # Phiên bản system prompt và khóa pilot E01
├── requirements/              # Tệp khóa môi trường theo từng giai đoạn (Windows Python 3.11)
├── docs/                      # 20 chương tài liệu nghiên cứu & vận hành (docs/01 → docs/20)
├── planning/                  # Tiến độ (PROGRESS), công việc (TASKS), mốc (MILESTONES), rủi ro
├── experiments/               # Phiếu RUN.md, log JSON/CSV tổng hợp, lịch sử E00–E04
├── reports/                   # Báo cáo Markdown, PDF tổng hợp, bảng Excel và 5 biểu đồ SVG
├── data/                      # Sổ quyền, danh mục dataset, JSON schemas & metadata SHA-256
├── knowledge_base/            # Sổ nguồn 7 kho tài liệu RAG (117 tài liệu) & SHA256SUMS
└── models/                    # Metadata và SHA256SUMS của Qwen2.5-1.5B, E5-small, BGE-M3
```

---

## 3. Cài đặt và chạy cục bộ (Windows 11 · Python 3.11)

Xem hướng dẫn chi tiết từng bước tại [docs/17_setup_guide.md](docs/17_setup_guide.md) và [docs/13_hardware_optimization.md](docs/13_hardware_optimization.md). Dự án dùng các môi trường ảo tách biệt theo giai đoạn (`.venv`, `.venv-phase02`, `.venv-phase04`, `.venv-phase05`) khớp các tệp `*.lock` trong [requirements/](requirements/README.md).

### Chạy kiểm thử tự động (không cần GPU hay mạng)

```powershell
$env:PYTHONPATH = "src;."
$env:PYTHONUTF8 = "1"
$env:HF_HUB_OFFLINE = "1"
.\.venv-phase02\Scripts\pytest.exe tests/unit tests/integration/test_e01.py -q
ruff check src scripts tests
```

### Chạy suy luận tương tác cục bộ (khi đã có trọng số cục bộ đúng SHA-256)

```powershell
# 1. Mặc định: E02-v1 (BF16 + CUDA Graphs, ~51 tok/s, TTFT ~62 ms)
.\scripts\inference\e02.ps1

# 2. Thử nghiệm E03 (Qwen gốc + FAISS RAG)
.\scripts\inference\e03.ps1

# 3. Thử nghiệm E04 (bật/tắt độc lập Adapter E02 và RAG: e00 | e02 | e03 | e04)
.\scripts\inference\e04.ps1 -Arm e04
```

### Tái kiểm các kết quả đánh giá đã lưu (không cần tải lại model)

```powershell
$env:PYTHONPATH = "src;."
$env:PYTHONUTF8 = "1"
# Tái tổng hợp Holdout E02 (bootstrap 10.000 lượt, SVG, Excel)
.\.venv-phase02\Scripts\python.exe -m scripts.evaluation.e02_holdout_analyze

# Xác minh lại chỉ mục & kết quả E03 / E04 / Phase 7
.\.venv-phase05\Scripts\python.exe -m scripts.evaluation.verify_e03
```

---

## 4. Báo cáo và Tài liệu chính

### Báo cáo thực nghiệm nổi bật
Xem danh mục đầy đủ tại [reports/README.md](reports/README.md):
- **Tổng hợp đa giai đoạn:** [DomainPrompt_Bao_cao_cac_giai_doan.pdf](reports/DomainPrompt_Bao_cao_cac_giai_doan.pdf)
- **E02 Holdout (Validation & Test · 5.936 mẫu):** [E02_HOLDOUT.md](reports/E02_HOLDOUT.md) · [PDF](reports/E02_HOLDOUT.pdf) · [Excel 8 trang](reports/E02_holdout_comparison.xlsx) · [Biểu đồ SVG](reports/figures/e02_holdout/01_overall_v1_vs_v2.svg)
- **E02 Chất lượng, Hiệu chỉnh v2 & Phạt lặp:** [DP018_QUALITY.md](reports/DP018_QUALITY.md) · [E02_V2.md](reports/E02_V2.md) · [E02_PENALTY_GENERATION.md](reports/E02_PENALTY_GENERATION.md)
- **RAG & Hậu xử lý (Phase 5–7):** [E03_RAG.md](reports/E03_RAG.md) · [E04_RAG.md](reports/E04_RAG.md) · [PHASE_07_BILINGUAL.md](reports/PHASE_07_BILINGUAL.md)
- **Khởi tạo, Baseline & Dữ liệu (Phase 0–3):** [Phase 0](reports/PHASE_00_INITIALIZATION_REPORT.md) · [Phase 1](reports/PHASE_01_BASELINE_REPORT.md) · [Phase 2](reports/PHASE_02_DATASET_REPORT.md) · [Phase 3](reports/PHASE_03_PROMPT_ENGINEERING.md)

### Bản đồ tài liệu kỹ thuật (`docs/`)

| Nghiên cứu và phương pháp | Vận hành, phần cứng và đánh giá |
|---|---|
| [01. Tổng quan](docs/01_project_overview.md) | [11. Phương pháp đánh giá](docs/11_evaluation_methodology.md) |
| [02. Bài toán](docs/02_problem_statement.md) | [12. Thiết kế thí nghiệm](docs/12_experiment_design.md) |
| [03. Mục tiêu](docs/03_research_objectives.md) | [13. Tối ưu phần cứng (8 GB VRAM)](docs/13_hardware_optimization.md) |
| [04. Tổng quan nghiên cứu](docs/04_literature_review.md) | [14. Chiến lược triển khai](docs/14_deployment_strategy.md) |
| [05. Kiến trúc hệ thống](docs/05_system_architecture.md) | [15. Rủi ro và giới hạn](docs/15_risks_and_limitations.md) |
| [06. Chọn mô hình](docs/06_model_selection.md) | [16. Đạo đức và an toàn](docs/16_ethics_and_safety.md) |
| [07. Prompt Engineering](docs/07_prompt_engineering.md) | [17. Hướng dẫn cài đặt môi trường](docs/17_setup_guide.md) |
| [08. Chiến lược dữ liệu](docs/08_dataset_strategy.md) | [18. Thuật ngữ](docs/18_glossary.md) |
| [09. Fine-tuning QLoRA](docs/09_fine_tuning_strategy.md) | [19. Tài liệu tham khảo](docs/19_references.md) |
| [10. Chiến lược RAG](docs/10_rag_strategy.md) | [20. Kế hoạch Demo](docs/20_demo_plan.md) |

### Quản trị nghiên cứu & Nguồn dữ liệu
- **Kế hoạch & theo dõi:** [PROGRESS.md](planning/PROGRESS.md) · [TASKS.md](planning/TASKS.md) · [MASTER_PLAN.md](planning/MASTER_PLAN.md) · [MILESTONES.md](planning/MILESTONES.md) · [RISK_REGISTER.md](planning/RISK_REGISTER.md) · [RESEARCH_QUESTIONS.md](planning/RESEARCH_QUESTIONS.md) · [EXPERIMENT_MATRIX.md](planning/EXPERIMENT_MATRIX.md)
- **Đăng ký tài sản:** [Dataset Registry](data/DATASET_REGISTRY.md) · [Data Licenses](data/DATA_LICENSES.md) · [RAG Source Registry](knowledge_base/SOURCE_REGISTRY.md) · [Models](models/README.md) · [Experiment Log](experiments/EXPERIMENT_LOG.md)

---

## 5. Phạm vi, Giới hạn và Quyền sử dụng

- **Phạm vi miền MVP:** Tiếng Việt và tiếng Anh trên 4 nhóm (`general`, `cybersecurity` phòng thủ, `software_engineering`, `machine_learning`). Miền `marketing` được niêm phong riêng cho kiểm tra OOD; `MBPP` dành riêng cho đánh giá.
- **Trạng thái nghiệm thu:** M2 (`DP-010–012`) đang chờ rà soát độc lập của con người trên `p2-rc1`; tập `test.jsonl` của `e02-long-v1` đã được mở để đánh giá nội bộ E02 ngày 22/12/2026 (không dùng lại cho tinh chỉnh hay đánh giá chính thức Phase 7). Các đánh giá E03, E04 và Phase 7 hiện ở mức pilot nội bộ, chưa có chấm mù độc lập của chuyên gia hoặc đo tác vụ cuối (downstream).
- **Giấy phép:** Không suy ra giấy phép chung cho toàn bộ workspace từ license của các mô hình hay bộ dữ liệu bên thứ ba; tuân thủ ghi công và phạm vi riêng từng nguồn trong [data/DATA_LICENSES.md](data/DATA_LICENSES.md) và [knowledge_base/SOURCE_REGISTRY.md](knowledge_base/SOURCE_REGISTRY.md).
