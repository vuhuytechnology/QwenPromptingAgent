# 02 · Phát biểu bài toán

## Hợp đồng hành vi

Gọi x là yêu cầu, c là dữ kiện người dùng, d là miền và R là bằng chứng được phép. Bộ tối ưu nhận (x,c,d,R) và chọn một hành động. **Viết lại** khi có thể bảo toàn ý định. **Hỏi lại** khi có nhiều cách hiểu dẫn tới yêu cầu khác nhau. Không thực hiện tác vụ trong x. Bản viết lại cần giữ ngôn ngữ, phủ định, đơn vị, đối tượng, định dạng và mọi giới hạn đã nêu.

Một chi tiết có thể thuộc ba nhóm. Dữ kiện được cung cấp cần giữ nguyên. Thuật ngữ bổ sung phải truy được nguồn và phù hợp phiên bản. Thông tin riêng của người dùng như ngân sách hay quyền truy cập chỉ do họ xác nhận. Tài liệu ngành không thể xác định các thông tin riêng này.

## Mục tiêu đo được

So sánh xác suất thành công của tác vụ cuối dưới cùng downstream model khi nhận x và khi nhận prompt đã tối ưu. Ràng buộc cứng là không thay mục tiêu, không tự mở rộng quyền và không lộ dữ liệu. Ghi chi phí token, độ trễ, VRAM và tỉ lệ phải hỏi. So sánh theo từng miền × ngôn ngữ để tránh nhóm đông chi phối.

Lợi ích là có thể đánh giá nhiều cách diễn đạt cùng đúng. Giới hạn là downstream model yếu hoặc đã biết đáp án có thể che khuất tác dụng của prompt. Một prompt gốc đầy đủ có thể giữ nguyên. Viết lại dài hơn không phải điều kiện thành công.

## Tiêu chí kiểm tra

Mỗi ca phải có ý định tham chiếu, ràng buộc cứng, hành động mong đợi và tiêu chí tác vụ độc lập. Tách ca thiếu dữ kiện khỏi ca có thể thực hiện ngay, ghi cả thất bại và trường hợp giữ nguyên. Loại ca chưa thống nhất nhãn khỏi phép so sánh chính và công bố số lượng. Xem [schema](../data/schemas/evaluation_dataset.schema.json) và [rubric](../evaluation/rubrics/human_v0.md).
