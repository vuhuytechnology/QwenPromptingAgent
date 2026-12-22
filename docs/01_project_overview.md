# 01 · Tổng quan DomainPrompt

**Domain-Aware Prompt Optimization using Fine-tuned Small Language Models and Retrieval-Augmented Generation**

Một người muốn nhờ AI đánh giá thiết kế dịch vụ có thể quên mô tả tải dự kiến. Tự thêm con số sẽ biến yêu cầu ban đầu thành một bài toán khác. DomainPrompt nghiên cứu cách viết lại yêu cầu để mô hình tiếp theo hiểu chính xác nhiệm vụ và biết khi nào cần hỏi thêm.

## Phạm vi

MVP dùng Qwen2.5-1.5B-Instruct, tiếng Việt và tiếng Anh, một adapter chung và retrieval đơn giản. Kiểm tra tác vụ chung, an toàn thông tin phòng thủ, kỹ thuật phần mềm và học máy. Marketing được giữ kín cho đánh giá ngoài miền (OOD). Mô hình nhỏ giúp giảm chi phí thử nghiệm tại máy cá nhân. Khả năng theo chỉ dẫn, hiểu tiếng Việt chuyên ngành và tận dụng bằng chứng đều cần đo.

Đầu vào gồm yêu cầu, ngôn ngữ, miền do người dùng chọn nếu có, ràng buộc và ngữ cảnh đã cho phép. Đầu ra là prompt có thể sao chép hoặc câu hỏi làm rõ. Người dùng quyết định có chuyển prompt cho công cụ thực hiện hay không. Bộ thực hiện chỉ xuất hiện trong benchmark tách biệt.

## Cách quyết định đầu tư

Bắt đầu bằng E00, thử cải tiến chỉ dẫn E01 rồi đo riêng đóng góp của SFT và RAG trước khi kết hợp. So sánh với yêu cầu nguyên văn gửi thẳng đến cùng một downstream model. Dùng workload vừa với 8 GB VRAM, ghi chi phí lẫn lỗi thay đổi ý định.

Đầu ra kỳ vọng gồm benchmark đã kiểm nguồn, ablation, báo cáo có khoảng tin cậy và demo Streamlit cục bộ. Chỉ khuyến nghị một biến thể nếu cải thiện tác vụ cuối, qua cổng bảo toàn ý định và có thể tái lập. Nếu kết quả chưa rõ, công bố giới hạn. Xem [mục tiêu](03_research_objectives.md), [kiến trúc](05_system_architecture.md) và [kế hoạch](../planning/MASTER_PLAN.md).
