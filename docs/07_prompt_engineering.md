# 07 · Thiết kế Prompt Engineering

## Phạm vi được giao ngày 21/12/2026

E01 dùng [bảy nhánh kể cả E00](../prompts/README.md) theo [đăng ký trước](../experiments/E01_prompt_engineering/PROTOCOL.md). Người dùng cho phép bốn dòng train làm ví dụ và chỉ định một tập validation thử nghiệm riêng. Không thay đổi tập chính p2-rc1. [Báo cáo Phase 3](../reports/PHASE_03_PROMPT_ENGINEERING.md) tách lựa chọn trên pilot khỏi quyết định dùng cho so sánh chính thức. Chưa có kết quả downstream.

## Biến đổi có kiểm soát

Mục tiêu của E01 là cải thiện chỉ dẫn mà không đổi trọng số. Lưu template theo phiên bản, giữ cùng giới hạn input/output và kiểm soát tổng số lượt gọi. Chọn trên validation bằng lỗi mất ý định, tác vụ cuối và token. Duyệt cả ca prompt gốc đã đủ rõ.

| Kỹ thuật | Cách dùng cho DomainPrompt | Lợi ích và lỗi cần đo |
|---|---|---|
| Zero-shot Prompting | Nêu quy tắc viết lại và điều kiện hỏi, không thêm mẫu | Đường cơ sở gọn, dễ nhầm sang trả lời |
| One-shot Prompting | Minh họa một ca đủ thông tin lấy từ train | Rõ định dạng nhưng dễ sao chép chi tiết |
| Few-shot Prompting | Ghép mẫu viết lại và hỏi lại, cân bằng vi/en | Dạy ranh giới hành động, tốn context và nhạy thứ tự |
| Role Prompting | Gán vai trò biên tập yêu cầu trong miền được chọn | Giúp nhất quán thuật ngữ, có thể tự nhận thẩm quyền sai |
| Contextual Prompting | Tách dữ kiện do người dùng cung cấp khỏi chỉ thị | Giảm mơ hồ, phải chống dữ kiện xung đột |
| Meta-Prompting | Mô tả cách tạo prompt theo mục tiêu, đầu vào và ràng buộc | Tái dùng được, dễ tạo dàn ý chung chung |
| Task Decomposition | Tách kiểm mục tiêu, tìm thiếu sót và viết lại | Định vị bước lỗi, có thể phân rã quá mức |
| Prompt Chaining | Chuyển kết quả có cấu trúc từ lượt kiểm sang lượt sửa | Đo từng bước, lỗi lan truyền và tăng latency |
| Structured Output | Tách hành động, nội dung và câu hỏi để kiểm schema | Dễ phát hiện sai cú pháp, JSON hợp lệ vẫn có thể sai nghĩa |
| Self-Consistency | Lấy nhiều đề xuất, so sự đồng thuận về hành động và ràng buộc | Không bỏ phiếu theo chuỗi văn bản. Đa số có thể cùng sai |
| Self-Refinement | So một lần tự sửa theo rubric với bản đầu | Có thể khôi phục ràng buộc, cũng có thể thêm giả định |
| Chain-of-Verification | Tách các phát biểu mới, xác minh độc lập với input và nguồn | Giúp phát hiện chi tiết bịa, phát sinh lượt kiểm |
| Constraint Prompting | Ghi riêng giới hạn độ dài, ngôn ngữ, phủ định, điều cấm | Giảm bỏ sót, phải hỏi khi ràng buộc bất khả thi |
| Domain Grounding | Chỉ đưa thuật ngữ có bằng chứng phù hợp và locator | Tăng tính chuyên biệt, có rủi ro sai phiên bản |

## Trình tự và nghiệm thu

MVP thử zero-shot, một ví dụ, vài ví dụ và một biến thể có constraint. Mỗi lần chỉ đổi một yếu tố. Phân tích thêm ablation role và structured output. Khi so với E03, ví dụ của E01 không được chứa tri thức lấy từ test. Để riêng các phương pháp nhiều lượt, báo cáo số lần gọi và toàn bộ token kể cả bản bị loại.

Đầu ra cần có ID template, hash, revision demo, thứ tự, tỷ lệ trả lời nhầm, tỷ lệ sai hành động và phân phối độ dài. Không giữ nội dung suy luận riêng tư của model. Chọn bản đơn giản nhất qua cổng an toàn và có lợi ích đo được. Phụ thuộc [tập validation sạch](08_dataset_strategy.md) và [thiết kế E01](12_experiment_design.md). Xem P01–05, P19 trong [nguồn](19_references.md) và [DAIR.AI](../knowledge_base/SOURCE_REGISTRY.md).
