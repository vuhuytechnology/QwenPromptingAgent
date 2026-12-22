# Phase 0 · Khởi tạo không gian nghiên cứu

Tuần 1 · 7 giờ dự kiến · xem trạng thái hiện tại trong [bảng việc](../TASKS.md).

## Mục tiêu và điều kiện vào

Khoanh phạm vi, kiểm phần cứng ở mức hệ thống và bảo toàn nguồn cho giai đoạn sau.

Workspace có quyền ghi, mạng công khai và yêu cầu Phase 0.

**Kiến thức cần có.** Git, PowerShell, dữ liệu Hub, SHA-256, JSON Schema và giấy phép.

## Công việc và phụ thuộc

- **DP-001** · Tạo cây dự án, Git và bảo vệ tệp cục bộ (1 giờ). Đủ đường dẫn, raw và secrets bị bỏ qua, không remote.
- **DP-002** · Kiểm kê máy và tách dependency (1 giờ). Python 3.11 cục bộ, 6 manifest và giới hạn CUDA ghi rõ.
- **DP-003** · Lấy 5 dataset và đối chiếu metadata (1 giờ). Đúng hash, số hàng, split, license và bất thường được ghi.
- **DP-004** · Chọn tài liệu và lấy metadata model (1 giờ). 7 nguồn có license, 3 model có card và cấu hình, không weights.
- **DP-005** · Thiết kế nghiên cứu và lập kế hoạch (2 giờ). 20 chương, 7 schema, YAML, 10 RQ, E00–E06 và phân công.
- **DP-006** · Kiểm kê cuối và viết báo cáo Phase 0 (1 giờ). Đối chiếu cây, link, checksum, Git, số byte và phạm vi.

Không phụ thuộc phase trước. Chỉ kiểm kê và chuẩn bị tài sản, không triển khai.

## Bàn giao và nghiệm thu

- **Sản phẩm.** Kho Git cục bộ, raw và manifest, thiết kế, kế hoạch, báo cáo kiểm tra.
- **Tiêu chí.** Không tạo logic, weights hoặc index. Các sai lệch và quyền chưa rõ đã được ghi nhận.
- **Rủi ro.** License thiếu, tải dở, đếm sai CSV nhiều dòng. Đối chiếu hash và đếm độc lập.
- **Definition of Done.** Chốt báo cáo, cập nhật tiến độ và dừng chờ yêu cầu rõ ràng. Lưu bằng chứng, cập nhật tiến độ và ghi ngoại lệ chưa xử lý.

Tham chiếu [mốc nghiệm thu](../MILESTONES.md) và [quy tắc ra quyết định](../ACCEPTANCE_CRITERIA.md).
