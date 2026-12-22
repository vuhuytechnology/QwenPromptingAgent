# Phase 5 · Knowledge base và RAG

**22/12/2026 · Đã chạy [pilot E03](../../reports/E03_RAG.md) độc lập.** DP-019–021 đang thực hiện. Chỉ mục thử nghiệm FAISS dùng nguồn chọn riêng và validation tự soạn. Nghiệm thu chính thức còn chờ M2 và đối chiếu trùng ngữ nghĩa với phần kín. E02-v1 vẫn là mặc định.

Tuần 5 · 13 giờ dự kiến · xem trạng thái hiện tại trong [bảng việc](../TASKS.md).

## Mục tiêu và điều kiện vào

Kiểm giá trị của nguồn chuyên môn bằng E03 độc lập với adapter.

Nguồn có quyền, benchmark khóa và cấu hình base ổn định.

**Kiến thức cần có.** Chunking, multilingual E5, cosine, metadata filter, Precision/Recall@k.

## Công việc và phụ thuộc

- **DP-019** · Thẩm định và tách đoạn nguồn được phép (4 giờ). Đoạn có heading, locator, license, không chứa test hoặc marketing.
- **DP-020** · Lập chỉ mục và kiểm truy xuất song ngữ (5 giờ). Khôi phục được snapshot, nguồn và chiều vector nhất quán.
- **DP-021** · Đánh giá E03 và chọn k trên validation (4 giờ). Có precision, recall, no-hit, latency, so no-context và oracle.

Lịch dự kiến sau [Phase 4](phase_04_fine_tuning.md). Quan hệ phụ thuộc cụ thể theo từng ID trong bảng việc, có thể chuẩn bị phần độc lập khi đã được phép.

## Bàn giao và nghiệm thu

- **Sản phẩm.** Snapshot đã lọc, index phục hồi được, relevance pool và đánh giá E03.
- **Tiêu chí.** Truy vết đến đoạn gốc, đo retrieval vi/en và có fallback khi thiếu bằng chứng.
- **Rủi ro.** Đoạn lỗi thời hoặc trùng test. Loại theo revision và kiểm giao trước index.
- **Definition of Done.** Khóa corpus, encoder, giới hạn context, k và ngưỡng bằng validation. Lưu bằng chứng, cập nhật tiến độ và ghi ngoại lệ chưa xử lý.

Tham chiếu [mốc nghiệm thu](../MILESTONES.md) và [quy tắc ra quyết định](../ACCEPTANCE_CRITERIA.md).
