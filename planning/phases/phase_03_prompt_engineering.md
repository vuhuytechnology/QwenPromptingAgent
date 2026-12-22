# Phase 3 · Prompt Engineering

Tuần 3 · 10 giờ dự kiến · xem trạng thái hiện tại trong [bảng việc](../TASKS.md).

**Phạm vi do chủ dự án chọn ngày 21/12/2026.** [Bốn dòng train đã duyệt cho E01](../../experiments/E01_prompt_engineering/demo_review.json) và [validation thử nghiệm riêng](../../experiments/E01_prompt_engineering/pilot_validation.json). DP-012 còn chờ review, chỉ triển khai phần E01 đã được duyệt. [Đăng ký trước](../../experiments/E01_prompt_engineering/PROTOCOL.md) · [Báo cáo](../../reports/PHASE_03_PROMPT_ENGINEERING.md).

## Mục tiêu và điều kiện vào

Chọn chỉ dẫn E01 giữ ý định dưới ngân sách 1.024 token.

Có E00, validation sạch và các ví dụ chỉ từ train.

**Kiến thức cần có.** In-context learning, ablation, chấm mù và đếm token.

## Công việc và phụ thuộc

- **DP-013** · Thiết kế biến thể E01 có version (3 giờ). Có zero-shot, one-shot, few-shot và constraint, truy được nguồn ví dụ.
- **DP-014** · Chạy ablation trên validation (4 giờ). Cố định decoding, ghi token, lỗi ý định và lỗi hành động cho từng nhánh.
- **DP-015** · Khóa template và quy tắc chọn (3 giờ). Ghi quyết định, hash và overhead, không mở test.

Lịch dự kiến sau [Phase 2](phase_02_dataset.md). Quan hệ phụ thuộc cụ thể theo từng ID trong bảng việc, có thể chuẩn bị phần độc lập khi đã được phép.

## Bàn giao và nghiệm thu

- **Sản phẩm.** Danh mục template, kết quả development và E01 đã khóa.
- **Tiêu chí.** So được zero-shot và few-shot trên cùng ca, có tỷ lệ hỏi thừa, mất ý định và chi phí.
- **Rủi ro.** Nhiễm ví dụ hoặc tối ưu theo length. Khóa nguồn và giới hạn input chung.
- **Definition of Done.** Chọn theo tiêu chí trước test và ghi cả phương án không đạt. Lưu bằng chứng, cập nhật tiến độ và ghi ngoại lệ chưa xử lý.

Tham chiếu [mốc nghiệm thu](../MILESTONES.md) và [quy tắc ra quyết định](../ACCEPTANCE_CRITERIA.md).
