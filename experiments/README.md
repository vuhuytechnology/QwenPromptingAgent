# Quản lý thí nghiệm (`experiments/`)

Các thư mục `E00`–`E06` lưu phiếu đăng ký trước khi chạy (`RUN.md`), cấu hình (`plan.json`), trạng thái (`status.json` / `progress.json`) và số liệu tổng hợp của từng biến thể theo [ma trận thí nghiệm](../planning/EXPERIMENT_MATRIX.md) và [nhật ký thực nghiệm](EXPERIMENT_LOG.md).

| Thư mục | Biến thể | Trạng thái hiện tại |
|---|---|---|
| `E00_original_model/` | Base `Qwen2.5-1.5B-Instruct` | Hoàn tất xác minh phần cứng, tokenizer và 2 lần pilot (`DP-007–009`) |
| `E01_prompt_engineering/` | 7 nhánh prompt + `e01-frame-v2` | Hoàn tất pilot riêng (`DP-013–015`), khóa `framed_few` cho pilot |
| `E02_sft_qlora/` | QLoRA SFT (`v1`, `v2`), Holdout Val+Test, Penalty Ablation, Phase 7 Pilot | Hoàn tất 1 epoch `v1`, hiệu chỉnh `v2`, đo độ trễ CUDA Graphs, holdout 5.936 mẫu, kiểm phạt lặp 128 mẫu và pilot song ngữ/riêng tư |
| `E03_rag/` | Base Qwen + FAISS + `multilingual-e5-small` | Đã chạy pilot nội bộ `validation_faiss_v1` (56 câu chọn/kiểm tra, 34 mục nguồn) |
| `E04_qlora_rag/` | Kết hợp E02-v1 + chỉ mục E03 | Đã chạy pilot đối chiếu 4 nhánh × 24 câu (`validation_v1`) |
| `E05_multi_adapter/` | Adapter chuyên miền | Để sau MVP (`DEFERRED`) |
| `E06_dpo/` | Preference optimization (DPO) | Để sau MVP (`DEFERRED`) |

**Quy ước:** Mỗi run mang ID chứa mốc thời gian có múi giờ (`+0700`), khóa seed và SHA-256 trước khi chạy theo [EXPERIMENT_TEMPLATE.md](EXPERIMENT_TEMPLATE.md). Không ghi đè run cũ khi chạy lại; không commit trọng số, dữ liệu thô, nội dung test kín hoặc thông tin cá nhân (PII).
