# ADR 0001 · Giữ kiểm soát cục bộ và tách đo lường

Ngày 2026-12-18, trạng thái đề xuất cho MVP. Máy có khoảng 8 GB VRAM và một người phát triển bán thời gian. Mục tiêu là so sánh E00–E04 trên cùng điều kiện và không gửi prompt cá nhân ra ngoài.

Chọn một tiến trình tối ưu tại máy, cấu hình tắt/mở adapter chung và retrieval, tách downstream benchmark. Encoder có thể chạy CPU. Ưu điểm là dễ lặp lại và kiểm soát dữ liệu. Hạn chế là xử lý tuần tự, không bảo đảm thông lượng đồng thời. Hoãn nhiều adapter, API công khai và Docker đến khi có số đo cần chúng.

Xem xét lại nếu latency không đạt ngân sách đã chốt, thiếu VRAM khi chạy tuần tự hoặc cần phục vụ nhiều người. Lưu quyết định mới kèm bằng chứng và ảnh hưởng lên [ma trận](../../planning/EXPERIMENT_MATRIX.md).
