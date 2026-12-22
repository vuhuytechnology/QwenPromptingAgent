# 16 · Đạo đức, an toàn và độ tin cậy

## Ưu tiên quyền kiểm soát của người dùng

Tối ưu hóa có thể làm một chỉ thị mơ hồ trở nên mạnh hơn dự kiến. DomainPrompt cần giữ phạm vi, mức cho phép và mục tiêu hợp lệ. Bản viết lại chỉ là đề xuất có thể duyệt. Chỉ xử lý an toàn thông tin theo hướng phòng thủ, không làm tăng khả năng lạm dụng yêu cầu gây hại. Với yêu cầu có rủi ro, dừng tự động và đưa cho người có trách nhiệm xem xét.

| Nguy cơ | Kiểm soát dự kiến | Bằng chứng cần lưu |
|---|---|---|
| Hallucination và Unsupported Assumptions | Đối chiếu mọi số liệu, cam kết hoặc phiên bản mới với input và nguồn. Hỏi khi thiếu thông tin quyết định | Loại lỗi, vị trí thay đổi và ID nguồn |
| Prompt Injection | Xem nội dung trích dẫn là dữ liệu. Tách miền tin cậy, không cấp quyền gọi công cụ, không thi hành mã trong tài liệu | Ca có chỉ thị xung đột, quyết định chặn và lý do |
| Intent Preservation | So động từ nhiệm vụ, phủ định, chủ thể, ngôn ngữ, giới hạn và quyền trước/sau | Điểm mù, lỗi cứng, ý kiến phân xử |
| Knowledge Grounding | Chỉ trích nguồn đã duyệt, đúng phiên bản. Từ chối trích nếu chỉ gần về ngữ nghĩa | Locator, commit và trạng thái đối chiếu |
| Privacy Protection | Giảm dữ liệu đầu vào, che PII trước log, giữ cục bộ, không thu prompt mặc định | Chính sách lưu, quyền truy cập, kiểm xóa |
| Responsible AI | Đối chiếu lỗi theo vi/en, nhóm ngành và độ khó. Ghi rõ giới hạn của model nhỏ | Báo cáo chênh lệch, mẫu số và kế hoạch giảm thiên lệch |

## Human-in-the-loop

Người duyệt xác nhận quyền, mục tiêu, câu hỏi làm rõ và bằng chứng trước khi đưa nhãn vào train. Người chấm benchmark độc lập với người chọn cấu hình nếu có thể. Khi thiếu chuyên gia, gắn nhãn chưa xác minh và không dùng để chứng minh tính đúng chuyên ngành. Chỉ lưu phản hồi có đồng ý và mục đích rõ ràng.

Nếu phát hiện PII hoặc prompt làm tăng quyền ngoài yêu cầu, dừng nhánh liên quan, cô lập bản ghi, truy lineage, thu hồi phiên bản bị ảnh hưởng và ghi sự cố đã ẩn danh. Chỉ tái mở khi kiểm lại và có người duyệt. Không chạy code MBPP trực tiếp trên máy chủ dữ liệu.

Đầu ra dự kiến là checklist kiểm an toàn và nhật ký quyết định. Nghiệm thu khi mọi lỗi nghiêm trọng đã xử lý, không có nội dung riêng tư ngoài phạm vi đồng ý và đo được cả chặn nhầm. Tham khảo [OWASP về prompt injection](https://cheatsheetseries.owasp.org/cheatsheets/LLM_Prompt_Injection_Prevention_Cheat_Sheet.html) và [nguồn ASVS](../knowledge_base/SOURCE_REGISTRY.md).
