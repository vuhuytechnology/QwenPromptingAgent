# Báo cáo và bằng chứng thực nghiệm

Tất cả bảng số liệu trong thư mục này đều ghi rõ `run_id`, cỡ mẫu `n`, revision mô hình/dữ liệu, đơn vị đo, khoảng tin cậy (khi áp dụng) và giới hạn phạm vi. Không lưu dữ liệu raw hay nội dung chứa PII.

## 1. Đánh giá E02, RAG và Hậu xử lý (Phase 4–7)

| Giai đoạn / Nhánh | Báo cáo chính | PDF / Excel / Biểu đồ | Tóm tắt ngắn |
|---|---|---|---|
| **E02 Holdout (Val & Test)** | [E02_HOLDOUT.md](E02_HOLDOUT.md) | [PDF](E02_HOLDOUT.pdf) · [Excel 8 trang](E02_holdout_comparison.xlsx) · [SVG 01](figures/e02_holdout/01_overall_v1_vs_v2.svg) · [02](figures/e02_holdout/02_domain_and_language.svg) · [03](figures/e02_holdout/03_band_and_action.svg) · [04](figures/e02_holdout/04_generation_and_agreement.svg) · [05](figures/e02_holdout/05_flips_and_error_positions.svg) | Đo trọn 2.968 val + 2.968 test `e02-long-v1` (test đã mở). V1 vượt trội V2 (Test EM `28,37%` vs `5,12%`). Giữ **E02-v1** mặc định. |
| **E02 Phạt lặp (Validation)** | [E02_PENALTY_GENERATION.md](E02_PENALTY_GENERATION.md) · [E02_VALIDATION_PENALTY.md](E02_VALIDATION_PENALTY.md) | [PDF](E02_PENALTY_GENERATION.pdf) | So `1,10 / 1,05 / 1,00` trên 128 ca tự sinh validation; giữ mặc định `1,10` vì hai mức mới bị cắt 1 ca ở 256 token. |
| **E02-v2 Hiệu chỉnh** | [E02_V2.md](E02_V2.md) | [PDF](E02_v2_review.pdf) · [Excel](E02_v2_review.xlsx) | 36 bước trên 288 mẫu bổ sung; cải thiện pilot `9/16` nhưng giảm control, phát sinh 1 lỗi PII và lệch CUDA Graphs. |
| **DP-018 Chất lượng & Tốc độ** | [DP018_QUALITY.md](DP018_QUALITY.md) · [PHASE_04_E02_START.md](PHASE_04_E02_START.md) · [E02_TOM_TAT_HUAN_LUYEN.md](E02_TOM_TAT_HUAN_LUYEN.md) | [DP018 PDF](DP018_Qwen.pdf) · [DP018 Excel](DP018_review.xlsx) · [Tóm tắt E02 PDF](E02_Qwen_tom_tat.pdf) · [Đo độ trễ V1](../experiments/E02_sft_qlora/E02_fast_20261222T093756+0700/latency_epoch1/20261222T105940+0700/report.md) | Hoàn thành 1 epoch E02 (23.742 mẫu), chọn CUDA Graphs (`~48 tok/s`, E2E `975 ms`, khớp 16/16). |
| **Phase 5 · E03 RAG** | [E03_RAG.md](E03_RAG.md) | [Excel 24 ca](E03_review.xlsx) | Pilot FAISS + E5 trên Qwen gốc (`k=1, cos ≥ 0,825`); E03 đạt `5/24` vs base `6/24`. |
| **Phase 6 · E04 QLoRA + RAG** | [E04_RAG.md](E04_RAG.md) | [Excel 96 lượt](E04_review.xlsx) | So 4 nhánh (`E00 6/24`, `E02-v1 13/24`, `E03 5/24`, `E04 9/24`). Chưa bật RAG mặc định. |
| **Phase 7 · Song ngữ & Riêng tư** | [PHASE_07_BILINGUAL.md](PHASE_07_BILINGUAL.md) | [Excel 72 ca](Phase07_review.xlsx) | Thử nghiệm hậu xử lý tách dòng, hỏi rõ và chặn PII giả lập (chưa đo downstream, chưa chạy DP-025). |

## 2. Khởi tạo, Baseline, Dữ liệu và Prompt Engineering (Phase 0–3)

| Giai đoạn | Báo cáo | Tài liệu kèm theo |
|---|---|---|
| **Tổng hợp Phase 0–3** | [DomainPrompt_Bao_cao_cac_giai_doan.pdf](DomainPrompt_Bao_cao_cac_giai_doan.pdf) | Bản PDF tổng hợp các giai đoạn đầu |
| **Phase 0 · Khởi tạo** | [PHASE_00_INITIALIZATION_REPORT.md](PHASE_00_INITIALIZATION_REPORT.md) | Kiểm kê nguồn, cấu trúc và giấy phép ban đầu |
| **Phase 1 · Baseline E00** | [PHASE_01_BASELINE_REPORT.md](PHASE_01_BASELINE_REPORT.md) | Xác minh RTX 5050 Laptop (sm_120, CUDA 12.8) và E00 pilot |
| **Phase 2 · Dataset & QA** | [PHASE_02_DATASET_REPORT.md](PHASE_02_DATASET_REPORT.md) · [DATA_EXPANSION.md](DATA_EXPANSION.md) · [E5_REVIEW.md](E5_REVIEW.md) · [LONG_PROMPTS.md](LONG_PROMPTS.md) · [LONG_REVIEW.md](LONG_REVIEW.md) · [LONG_V2.md](LONG_V2.md) · [LONG_V2_COMBINED.md](LONG_V2_COMBINED.md) · [LONG_V2_LABEL_QA.md](LONG_V2_LABEL_QA.md) · [LONG_V2_APPLIED.md](LONG_V2_APPLIED.md) | [tables/phase02_windows.json](tables/phase02_windows.json) *(Phiếu `Phase02_Review*.xlsx` và `Phase03_Review*.xlsx` giữ cục bộ ngoài Git)* |
| **Phase 3 · Prompt Engineering E01** | [PHASE_03_PROMPT_ENGINEERING.md](PHASE_03_PROMPT_ENGINEERING.md) | Khóa nhánh pilot `framed_few` ([e01_pilot.lock.json](../prompts/e01_pilot.lock.json)) |

Các thư mục `figures/`, `tables/`, `benchmarks/`, `research/` và `presentations/` lưu hình ảnh, bảng tổng hợp và tài liệu trình bày đã rà soát theo từng giai đoạn. Xem thêm [kế hoạch demo](../docs/20_demo_plan.md).
