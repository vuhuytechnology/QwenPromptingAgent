# Hạng mục sau MVP

Tất cả đang DEFERRED, chưa phân bổ trong 8 tuần. Chỉ xem xét khi phép đo hiện tại cho thấy vấn đề cụ thể và có yêu cầu mở rộng. Ước lượng, phụ thuộc và nghiệm thu của từng ID được quản lý ở [TASKS](TASKS.md).

| Task | Điều kiện đáng đầu tư | Đánh đổi |
|---|---|---|
| DP-031 · E05 | Lỗi tập trung trong một miền đã đủ nhãn | Nhiều adapter tăng quản lý phiên bản và chi phí route |
| DP-032 · E06 | Có cặp ưu tiên đáng tin và SFT vẫn chọn câu dài vô ích | Cần kiểm preference bias và reference policy |
| DP-033 · Domain routing | Người dùng khó chọn miền | Phải có lựa chọn unknown và fallback |
| DP-034 · Hybrid retrieval | Dense bỏ sót định danh và mã tiêu chuẩn | Tăng số index và tham số hợp nhất |
| DP-035 · Reranking | Top-k có đoạn đúng nhưng thứ tự kém | Tăng bộ nhớ và latency |
| DP-036 · Continuous feedback | Có quy trình đồng ý và xóa dữ liệu | Rủi ro PII, drift và leakage |
| DP-037 · Distillation | Có teacher hợp lệ và khoảng cách có thể thu hẹp | Tốn nhãn và có thể truyền lỗi |
| DP-038 · Production | Có người sử dụng, SLA và ngân sách | Cần quản trị bảo mật, giám sát, hạ tầng và rollback |

Khi đưa một việc vào kế hoạch, giữ ID, ghi quyết định phạm vi và thay đổi lịch. Không dùng marketing để phát triển bất kỳ biến thể nào vẫn đánh giá trên holdout đó.
