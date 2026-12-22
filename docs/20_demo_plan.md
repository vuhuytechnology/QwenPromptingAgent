# 20 · Kế hoạch trình diễn DomainPrompt

## Pitch 30 giây

Một yêu cầu như “đánh giá API này” để lại nhiều cách hiểu. DomainPrompt nghiên cứu cách dùng một model nhỏ chạy trên laptop để làm rõ ý định, giữ ràng buộc và đề xuất prompt có thể dùng ngay. Nếu thiếu dữ kiện quan trọng, hệ thống sẽ hỏi lại. Chúng tôi sẽ kiểm tra giá trị bằng kết quả công việc thực tế, số token và thời gian chờ trên cả tiếng Việt lẫn tiếng Anh.

## Giới thiệu kỹ thuật khoảng hai phút

**0–30 giây.** Người viết prompt thường biết kết quả họ cần nhưng chưa chỉ rõ định dạng hoặc điều kiện thành công. Một trợ lý tự điền phiên bản công nghệ hay chính sách của công ty có thể khiến cả công việc đi sai hướng. Mục tiêu kinh doanh là giảm vòng trao đổi và công sửa, đồng thời giữ quyền kiểm soát dữ liệu cục bộ. Đây là lợi ích cần đo.

**30–60 giây.** Trong kiến trúc dự kiến, người dùng nhập yêu cầu và chọn miền. Hệ thống giữ riêng các điều kiện bắt buộc, phân biệt thông tin còn thiếu với kiến thức tra được. Nếu thiếu phiên bản API quyết định cách đánh giá, nó sẽ hỏi người dùng. Nếu cần một thuật ngữ chuẩn, bộ truy xuất tìm đoạn phù hợp từ nguồn có phiên bản.

**60–90 giây.** Qwen2.5-1.5B-Instruct nhận yêu cầu cùng bằng chứng giới hạn. Một adapter QLoRA chung có thể dạy cách viết lại và hỏi đúng lúc. RAG bổ sung kiến thức thay đổi theo tài liệu. Bộ kiểm tra đối chiếu lại ý định trước khi đưa prompt cho người dùng. Demo sẽ cho phép xem nguồn và cân nhắc có dùng bản sửa hay không.

**90–120 giây.** Để biết thay đổi có ích, chúng tôi dự kiến gửi cả bản gốc lẫn bản viết lại cho cùng một model thực hiện, chấm mù và đo chi phí. So từng thành phần riêng, thử hai ngôn ngữ và một miền mới. Nếu bản sửa rõ hơn nhưng không cải thiện tác vụ hoặc quá chậm, kết quả đó cũng giúp xác định lúc nào nên dùng bản gốc.

## Minh họa do người viết tài liệu soạn, chưa chạy model

| Tình huống | Trước | Sau hoặc câu hỏi dự kiến |
|---|---|---|
| Software Engineering | “Review API này, chỉ xem lỗi, viết tiếng Việt.” | “Đọc đặc tả API tôi cung cấp. Chỉ liệt kê lỗi phát hiện được bằng tiếng Việt, nêu vị trí và căn cứ cho từng lỗi. Nếu thiếu đặc tả, hãy yêu cầu tôi cung cấp.” |
| Machine Learning | “Compare these classifiers on my imbalanced dataset.” | “Which class matters most, and what are the relative costs of false positives and false negatives?” |
| Cybersecurity phòng thủ | “Rà log đăng nhập, đừng lộ thông tin người dùng.” | “Rà phần log đăng nhập đã ẩn danh để tìm dấu hiệu bất thường. Mô tả bằng chứng theo nhóm sự kiện, không trích thông tin nhận diện. Phân biệt quan sát với giả thuyết.” |

## Trình tự demo dự kiến

Mở [sơ đồ](05_system_architecture.md), nhập một ca được phép, bật/tắt RAG và adapter, xem diff, chỉ ra điều kiện được giữ, kiểm locator, chuyển sang ca hỏi lại. Kết thúc bằng bảng U, E00, E01, E02, E03, E04 với n, CI, tỷ lệ đạt, latency p95, token và VRAM. Chỉ điền số từ run đã xác minh. Nếu demo trực tiếp lỗi, dùng bản ghi thật có run ID hoặc nêu rõ đây là minh họa tĩnh.

## Câu hỏi phỏng vấn

- **Vì sao 1,5B?** Dễ thử trên GPU cá nhân. Giới hạn năng lực phải được kiểm qua ablation và lỗi theo miền.
- **Vì sao không chỉ RAG?** Đo E03 so E00 và E04 so E02 để phân biệt thiếu tri thức với hành vi viết lại.
- **Tránh leakage thế nào?** Tách cả nhóm ý định, giữ MBPP khỏi train và index, niêm phong marketing.
- **Nếu manager hỏi chi phí và ROI?** Đo thời gian sửa thủ công, chi phí mỗi tác vụ đạt và số lượt hỏi. Chưa có dữ liệu để cam kết tiết kiệm.
- **Khi nào nên dừng hoặc mở rộng?** Nếu tăng lỗi ý định hay không có lợi ích sau kiểm soát chi phí, chọn baseline. Chỉ mở rộng khi có nhu cầu, đủ quyền dữ liệu và qua kiểm thử bảo mật.

Nghiệm thu demo khi người xem phân biệt được prompt và câu trả lời, lần được nguồn và hiểu giới hạn. Phụ thuộc [Phase 8](../planning/phases/phase_08_application.md) và [benchmark](11_evaluation_methodology.md).
