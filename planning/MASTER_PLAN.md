# Kế hoạch tổng và checklist

Một người phát triển bán thời gian, 102 giờ ước tính trong 8 tuần. Đây là dự toán theo công việc, không phải thời gian đã đo. [Lịch tuần](../ROADMAP.md) phân bổ 12–13 giờ mỗi tuần. [Bảng việc](TASKS.md) giữ mức ưu tiên, trạng thái, điều kiện và thời lượng chi tiết.

## MVP

Qwen2.5-1.5B-Instruct tối ưu yêu cầu chung và ba miền Cybersecurity phòng thủ, Software Engineering, Machine Learning. Hỗ trợ tiếng Việt và tiếng Anh, một adapter QLoRA chung, basic RAG, benchmark đối chứng và demo Streamlit. Marketing dành riêng cho OOD. E05–E06 và [hạng mục nâng cao](BACKLOG.md) nằm ngoài 102 giờ.

## Checklist theo giai đoạn

### [Phase 0 · Khởi tạo không gian nghiên cứu](phases/phase_00_initialization.md)

- [x] DP-001 · Tạo cây dự án, Git và bảo vệ tệp cục bộ
- [x] DP-002 · Kiểm kê máy và tách dependency
- [x] DP-003 · Lấy 5 dataset và đối chiếu metadata
- [x] DP-004 · Chọn tài liệu và lấy metadata model
- [x] DP-005 · Thiết kế nghiên cứu và lập kế hoạch
- [x] DP-006 · Kiểm kê cuối và viết báo cáo Phase 0

### [Phase 1 · Baseline và phần cứng](phases/phase_01_baseline.md)

- [x] DP-007 · Xác minh wheel CUDA và kernel trên máy
- [x] DP-008 · Chuẩn bị base đúng commit và kiểm chat template
- [x] DP-009 · Đo E00 trên ca development được phép

### [Phase 2 · Dataset và kiểm soát chất lượng](phases/phase_02_dataset.md)

[Đã chuẩn bị p2-rc1](../reports/PHASE_02_DATASET_REPORT.md). Cả ba mục chờ xác nhận độc lập. [Bộ bổ sung dp25-v1](../reports/DATA_EXPANSION.md) có 20.000 dòng nội bộ chờ rà riêng.

- [ ] DP-010 · Rà quyền và tuyển mẫu viết lại · Chờ duyệt PII và nguồn
- [ ] DP-011 · Rà nhãn và họ ý định trước khi chia tập. [Bản E5](../reports/E5_REVIEW.md) có phiếu chấm riêng. [Lô prompt dài](../reports/LONG_PROMPTS.md) dùng 4.429 ID đại diện, loại 108 cặp cần rà và 5 ID cách ly khỏi nguồn chọn. [Đã đối chiếu lô B](../reports/LONG_REVIEW.md). [Bản long-v2-a](../reports/LONG_V2.md) được giữ trong [bản gộp 15.000 cặp](../reports/LONG_V2_COMBINED.md). [Đã rà 629 cờ và chất lượng nhãn](../reports/LONG_V2_LABEL_QA.md). [Đã sửa 83 cặp và loại 161 cặp](../reports/LONG_V2_APPLIED.md). Nghiệm thu cần rà độc lập các nhãn và họ ý định. [Đã chia e02-long-v1](../reports/PHASE_04_E02_START.md) cho SFT nội bộ. Còn [R32](RISK_REGISTER.md) về tương đương ý nghĩa VI–EN trong tập train.
- [ ] DP-012 · Kiểm schema và đóng băng benchmark · Đã khóa hash ứng viên, chờ duyệt M2

### [Phase 3 · Prompt Engineering](phases/phase_03_prompt_engineering.md)

[Đã hoàn tất pilot riêng theo phạm vi được duyệt](../reports/PHASE_03_PROMPT_ENGINEERING.md). Không suy ra M2 đã đạt.

- [x] DP-013 · Thiết kế biến thể E01 có version
- [x] DP-014 · Chạy ablation trên validation
- [x] DP-015 · Khóa template và quy tắc chọn

### [Phase 4 · SFT với một adapter QLoRA](phases/phase_04_fine_tuning.md)

- [x] DP-016 · Thử NF4 và kiểm mask trên lô nhỏ · [Đạt](../reports/PHASE_04_E02_START.md)
- [x] DP-017 · Huấn luyện E02 một epoch và theo dõi validation · [Kết quả](../experiments/E02_sft_qlora/E02_fast_20261222T093756+0700/epoch1.md) · [Hiệu chỉnh riêng E02-v2](../reports/E02_V2.md)
- [x] DP-018 · Kiểm lại adapter và quên năng lực · [Đo tốc độ suy luận](../experiments/E02_sft_qlora/E02_fast_20261222T093756+0700/latency_epoch1/RUN.md) · [Đánh giá pilot](../reports/DP018_QUALITY.md) · [So sánh v1 và v2](../reports/E02_v2_review.pdf) · [Tự sinh trên validation](../reports/E02_PENALTY_GENERATION.md)

### [Phase 5 · Knowledge base và RAG](phases/phase_05_rag.md)

- [ ] DP-019 · Thẩm định và tách đoạn nguồn được phép · [34 mục nguồn](../reports/E03_RAG.md) trong pilot, chờ nghiệm thu
- [ ] DP-020 · Lập chỉ mục và kiểm truy xuất song ngữ · [FAISS, 37 đoạn](../reports/E03_RAG.md) trong pilot, chờ nghiệm thu
- [ ] DP-021 · Đánh giá E03 và chọn k trên validation · [24 ca đối chiếu](../reports/E03_RAG.md) trong pilot, chờ nghiệm thu

### [Phase 6 · Tích hợp E04](phases/phase_06_integration.md)

- [ ] DP-022 · Kết nối RAG và adapter, hỗ trợ ablation · [Đã chạy 4 cấu hình](../reports/E04_RAG.md) trong pilot, chờ nghiệm thu
- [ ] DP-023 · Kiểm fallback, an toàn và hồi quy · [Đã kiểm fallback và giới hạn](../reports/E04_RAG.md) trong pilot, chờ nghiệm thu

### [Phase 7 · Benchmark và đánh giá](phases/phase_07_evaluation.md)

Đã hoàn tất [đánh giá holdout nội bộ E02-v1 vs E02-v2 trên validation và test `e02-long-v1`](../reports/E02_HOLDOUT.md) (tập test `e02-long-v1` đã mở lúc 13:25:30 ngày 22/12/2026; giữ v1 mặc định). Phép đo này không thay thế benchmark chính thức U và E00–E04 nên DP-024–026 vẫn mở.

- [ ] DP-024 · Đăng ký protocol và hiệu chuẩn chấm · [Hai bộ đề phát triển](../reports/PHASE_07_BILINGUAL.md), chưa nghiệm thu
- [ ] DP-025 · Đo U và E00–E04 trên test khóa
- [ ] DP-026 · Phân tích hiệu ứng và độ bất định · [Khoảng tin cậy và lỗi theo cặp](../reports/PHASE_07_BILINGUAL.md), chưa nghiệm thu

### [Phase 8 · Giao diện minh họa](phases/phase_08_application.md)

- [x] DP-027 · Dựng demo Streamlit cục bộ có chế độ làm giàu chuyên môn.
- [x] DP-028 · Thử kịch bản và chế độ lỗi. [Bằng chứng demo nội bộ](../reports/PHASE08_STREAMLIT_DEMO.md).

### [Phase 9 · Bàn giao nghiên cứu](phases/phase_09_deployment.md)

- [ ] DP-029 · Tái lập môi trường và kiểm rollback
- [ ] DP-030 · Hoàn thiện báo cáo và thuyết trình

## Nguyên tắc điều chỉnh

Nếu thiếu thời gian, giảm số biến thể, số vòng tìm kiếm hoặc số ca có giải thích về lực thống kê. Không bỏ rà quyền, tách test, bảo vệ dữ liệu hoặc đối chứng U. Khi GPU chưa qua kiểm tra, ghi BLOCKED cho việc phụ thuộc và tiếp tục công việc độc lập trong phạm vi được phép. M2 chưa nghiệm thu. Chưa chuyển Phase 4. Đối chiếu [mốc](MILESTONES.md) và [tiêu chí](ACCEPTANCE_CRITERIA.md) trước khi đánh dấu.
