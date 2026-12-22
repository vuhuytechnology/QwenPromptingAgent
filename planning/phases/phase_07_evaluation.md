# Phase 7 · Benchmark và đánh giá

**22/12/2026 · [Đánh giá nội bộ trên 72 câu](../../reports/PHASE_07_BILINGUAL.md).** Thử riêng cách giữ điều kiện và hỏi rõ, bổ sung phân tích độ bất định của E04. Chưa chạy benchmark chính thức DP-025. Còn thiếu người chấm độc lập và đo downstream.

Tuần 6–7 · 15 giờ dự kiến · xem trạng thái hiện tại trong [bảng việc](../TASKS.md).

## Mục tiêu và điều kiện vào

Định lượng tác động E00–E04 và độ tin cậy trên vi/en, OOD và downstream.

Bundle khóa, nhãn test độc lập, có người chấm và cơ chế cô lập benchmark.

**Kiến thức cần có.** Paired test, cluster bootstrap, human review, chi phí và phân tích sai số.

## Công việc và phụ thuộc

- **DP-024** · Đăng ký protocol và hiệu chuẩn chấm (5 giờ). Chốt downstream, cỡ mẫu, seed, tiêu chí và thứ tự mù trước test.
- **DP-025** · Đo U và E00–E04 trên test khóa (6 giờ). Đủ log paired, OOD tách riêng, lỗi được giữ và không chạy mã ngoài sandbox.
- **DP-026** · Phân tích hiệu ứng và độ bất định (4 giờ). CI, hiệu chỉnh đa so sánh, chi phí, sai lệch và giới hạn có nguồn.

Lịch dự kiến sau [Phase 6](phase_06_integration.md). Quan hệ phụ thuộc cụ thể theo từng ID trong bảng việc, có thể chuẩn bị phần độc lập khi đã được phép.

## Bàn giao và nghiệm thu

- **Sản phẩm.** Bảng metric, CI, đánh giá mù, ablation, báo cáo sai lệch và run manifest.
- **Tiêu chí.** Cùng prompt, downstream, budget và rubric. Báo đủ mẫu số và trường hợp lỗi kể cả kết quả âm.
- **Rủi ro.** Thiếu lực thống kê, nhiễm benchmark và judge bias. Hạn chế tuyên bố theo phạm vi đo.
- **Definition of Done.** Kiểm lại thống kê, khóa kết quả và liên kết từng nhận định với run. Lưu bằng chứng, cập nhật tiến độ và ghi ngoại lệ chưa xử lý.

Tham chiếu [mốc nghiệm thu](../MILESTONES.md) và [quy tắc ra quyết định](../ACCEPTANCE_CRITERIA.md).
