# Phase 4 · SFT với một adapter QLoRA

**22/12/2026.** DP-016 đạt. DP-017 đã hoàn thành [một epoch](../../experiments/E02_sft_qlora/E02_fast_20261222T093756+0700/epoch1.md) và tạm dừng theo yêu cầu. DP-018 đã kiểm khả năng nạp adapter và [hiệu năng suy luận](../../experiments/E02_sft_qlora/E02_fast_20261222T093756+0700/latency_epoch1/RUN.md). [Pilot 128 đầu ra](../../reports/DP018_QUALITY.md) cho thấy E02 cần cải thiện khả năng giữ điều kiện. Control giảm từ 9/16 xuống 7/16. Chưa nghiệm thu chính thức.

Tuần 3–4 · 15 giờ dự kiến · xem trạng thái hiện tại trong [bảng việc](../TASKS.md).

## Mục tiêu và điều kiện vào

Kiểm khả năng học hành vi tối ưu qua E02 dưới giới hạn VRAM.

Base chạy được, train được cấp quyền, template và validation đã khóa.

**Kiến thức cần có.** NF4, LoRA, TRL, gradient accumulation, checkpointing và loss mask.

## Công việc và phụ thuộc

- **DP-016** · Thử NF4 và kiểm mask trên lô nhỏ (3 giờ). Giải mã đích đúng cho viết lại và hỏi lại, backward hữu hạn.
- **DP-017** · Huấn luyện E02 và theo dõi validation (8 giờ). Có loss theo bước, LR, peak, seed, thời lượng và quyết định dừng.
- **DP-018** · Kiểm lại adapter và quên năng lực (4 giờ). So base cùng precision, nạp lại được, đánh giá control không dùng test.

Lịch dự kiến sau [Phase 3](phase_03_prompt_engineering.md). Quan hệ phụ thuộc cụ thể theo từng ID trong bảng việc, có thể chuẩn bị phần độc lập khi đã được phép.

## Bàn giao và nghiệm thu

- **Sản phẩm.** Adapter chung, cấu hình, đường cong, đánh giá quên và run đối chứng.
- **Tiêu chí.** Loss chỉ trên đích, gradient hữu hạn, adapter nạp lại được, peak VRAM đo trên máy.
- **Rủi ro.** Lỗi kernel hoặc overfit. Hạ sequence, rank và dừng sớm theo validation.
- **Definition of Done.** Chọn checkpoint theo validation, giữ base riêng, lưu hash và log cả lần hỏng. Lưu bằng chứng, cập nhật tiến độ và ghi ngoại lệ chưa xử lý.

Tham chiếu [mốc nghiệm thu](../MILESTONES.md) và [quy tắc ra quyết định](../ACCEPTANCE_CRITERIA.md).
