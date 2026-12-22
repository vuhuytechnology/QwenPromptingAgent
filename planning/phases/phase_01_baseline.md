# Phase 1 · Baseline và phần cứng

Tuần 1 · 6 giờ dự kiến · xem trạng thái hiện tại trong [bảng việc](../TASKS.md).

**Đạt M1 ngày 20/12/2026.** Đã đối chiếu 25 phiên bản package, kernel CUDA trên GPU thật, chín tệp model và hai lần đo E00 trên 8 prompt. Xem [báo cáo](../../reports/PHASE_01_BASELINE_REPORT.md) và [nhật ký](../../experiments/EXPERIMENT_LOG.md). Chưa đo benchmark downstream.

## Mục tiêu và điều kiện vào

Xác định Qwen gốc có chạy ổn định trên GPU và thường nhầm sang trả lời khi nào.

Phase 0 đã kiểm tra, người dùng yêu cầu Phase 1. Đủ đĩa cho wheel, cache và weights.

**Kiến thức cần có.** Môi trường Python, CUDA, Transformers, template Qwen, đo thời gian GPU.

## Công việc và phụ thuộc

- **DP-007** · Xác minh wheel CUDA và kernel trên máy (2 giờ). Kiểm tra torch, runtime, GPU, arch list và phép toán đồng bộ, lưu log.
- **DP-008** · Chuẩn bị base đúng commit và kiểm chat template (2 giờ). Hash, tokenizer, special tokens và hành vi không trust_remote_code được xác minh.
- **DP-009** · Đo E00 trên ca development được phép (2 giờ). Ghi lỗi trả lời hộ, thời gian, token, VRAM và giới hạn bộ nhớ.

Lịch dự kiến sau [Phase 0](phase_00_initialization.md). Quan hệ phụ thuộc cụ thể theo từng ID trong bảng việc, có thể chuẩn bị phần độc lập khi đã được phép.

## Bàn giao và nghiệm thu

- **Sản phẩm.** Bảng tương thích thực đo, lock môi trường và run E00 trên development.
- **Tiêu chí.** Có log CUDA, decoding, peak VRAM, latency và ít nhất một ca vi/en đã duyệt. Chưa dùng test.
- **Rủi ro.** Thiếu sm_120, DLL, nhiệt hoặc OOM. Ghi lỗi và thử môi trường riêng theo hướng dẫn.
- **Definition of Done.** Tái lập được lần chạy ngắn từ revision đã ghi. Chỉ chốt cách chạy đã kiểm chứng. Lưu bằng chứng, cập nhật tiến độ và ghi ngoại lệ chưa xử lý.

Tham chiếu [mốc nghiệm thu](../MILESTONES.md) và [quy tắc ra quyết định](../ACCEPTANCE_CRITERIA.md).
