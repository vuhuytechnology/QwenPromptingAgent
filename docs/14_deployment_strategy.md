# 14 · Triển khai thử nghiệm

## Mục đích và ranh giới

Demo phục vụ một người trên localhost. Streamlit dự kiến hiển thị prompt gốc, câu hỏi hoặc bản tối ưu, nguồn đã dùng và chi phí. Plotly vẽ so sánh có đơn vị và số mẫu. Không hiển thị câu trả lời downstream như sản phẩm của optimizer. Không mở cổng công khai hoặc gửi prompt ra ngoài theo mặc định.

## Điều kiện phát hành cục bộ

- Chọn bundle có ID bất biến gồm base revision, adapter tùy chọn, tokenizer, template, corpus, index, cấu hình, dependency lock và rubric. Nếu index lỗi, tắt RAG với cảnh báo và ghi chế độ thực tế.
- Xác minh hash và quyền trước khi nạp. Giới hạn token, xử lý tuần tự trên GPU. Không ghi input gốc vào log. Cho người dùng xem và duyệt trước khi sao chép. Khi thiếu tài nguyên, báo lỗi rõ thay vì lặng lẽ đổi model.
- Chạy smoke test vi/en, ca hỏi lại, thiếu corpus và lỗi giới hạn bộ nhớ trên môi trường tái tạo được. So sánh output và chi phí với bản đã đánh giá. Rollback bằng manifest bản trước, tách cache theo revision.
- Tách FastAPI và Uvicorn nếu cần tích hợp client khác. Chỉ xem xét Docker khi có yêu cầu môi trường và đã xác nhận GPU runtime. Production đòi hỏi kiểm soát truy cập, thời hạn lưu, giám sát và đánh giá riêng.

Lợi thế của cục bộ là kiểm soát dữ liệu và chi phí. Một GPU giới hạn đồng thời và quản lý phiên bản thủ công có thể gây lệch. Bàn giao runbook cài lại, rollback, thông báo giới hạn và [kịch bản demo](20_demo_plan.md) khi [Phase 9](../planning/phases/phase_09_deployment.md) được phép. Không có dịch vụ Phase 0.
