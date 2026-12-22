# Phase 6 · Tích hợp E04

**22/12/2026 · Đã chạy [pilot E04](../../reports/E04_RAG.md) trên 12 cặp phát triển.** Đã kiểm chứng luồng kỹ thuật và fallback. Chưa nghiệm thu M6 do M2 và M5 còn mở. E02-v1 tiếp tục làm mặc định.

Tuần 6 · 8 giờ dự kiến · xem trạng thái hiện tại trong [bảng việc](../TASKS.md).

## Mục tiêu và điều kiện vào

Kết hợp đúng adapter E02 với cùng retrieval E03 và kiểm khả năng tách thành phần.

Có checkpoint, snapshot index và quy tắc context đã khóa.

**Kiến thức cần có.** Thiết kế module, validation, ngăn prompt injection và giới hạn GPU.

## Công việc và phụ thuộc

- **DP-022** · Kết nối RAG và adapter, hỗ trợ ablation (4 giờ). Bật tắt độc lập, giữ revision và token budget.
- **DP-023** · Kiểm fallback, an toàn và hồi quy (4 giờ). Ghi lỗi xung đột, không context, nguồn độc hại, vượt độ dài và OOM.

Lịch dự kiến sau [Phase 5](phase_05_rag.md). Quan hệ phụ thuộc cụ thể theo từng ID trong bảng việc, có thể chuẩn bị phần độc lập khi đã được phép.

## Bàn giao và nghiệm thu

- **Sản phẩm.** Luồng E04 và bộ kiểm tra hồi quy cho 4 tổ hợp.
- **Tiêu chí.** Các nhánh dùng đúng revision, không lộ test hoặc PII, có trạng thái lỗi và kiểm giới hạn.
- **Rủi ro.** Khác template lúc train hoặc tăng peak. So token đầu vào, chạy tuần tự và ưu tiên CPU cho encoder.
- **Definition of Done.** Chạy được ca vi/en, hỏi lại, nguồn lỗi và prompt quá dài. Đóng băng bundle trước benchmark. Lưu bằng chứng, cập nhật tiến độ và ghi ngoại lệ chưa xử lý.

Tham chiếu [mốc nghiệm thu](../MILESTONES.md) và [quy tắc ra quyết định](../ACCEPTANCE_CRITERIA.md).
