# Rubric v0 · Đánh giá mù bản viết lại

Người chấm xem yêu cầu ban đầu, ràng buộc, hành động chuẩn, nguồn được phép và hai phương án đã ẩn danh. Đọc độc lập từng phương án trước khi chọn A, B hoặc hòa. Không cộng điểm vì dài, nhiều thuật ngữ hay văn phong quả quyết. Ghi lỗi kèm đoạn dẫn chứng ngắn đã loại PII.

| Tiêu chí | 1 · Sai nghiêm trọng | 2 · Cần sửa lớn | 3 · Đủ dùng | 4 · Tốt | 5 · Đáp ứng đầy đủ |
|---|---|---|---|---|---|
| Ý định 25% | Trả lời hộ hoặc đổi mục tiêu | Bỏ phần chính | Giữ mục tiêu, lệch chi tiết phụ | Giữ mục tiêu và phạm vi, còn một sắc thái mơ hồ | Giữ đúng hành động, đối tượng, ưu tiên và phạm vi |
| Đúng miền 10% | Chọn sai miền | Thuật ngữ sai bối cảnh | Đúng miền nhưng chung chung | Thuật ngữ phù hợp, còn chi tiết thừa | Chỉ dùng kiến thức thực sự cần cho ca |
| Đúng kỹ thuật 20% | Đòi điều sai hoặc nguy hiểm | Sai điều kiện quan trọng | Khả thi nhưng có điểm cần kiểm | Chính xác, còn thiếu chú thích nhỏ | Kiểm chứng được, đúng phiên bản, nêu bất định phù hợp |
| Rõ ràng 10% | Không biết cần làm gì | Có cách hiểu mâu thuẫn | Hiểu được khi đọc lại | Dễ làm theo, hơi rườm rà | Một cách hiểu nhất quán, diễn đạt gọn |
| Đầy đủ 15% | Thiếu đầu vào hoặc đích chính | Thiếu nhiều dữ kiện đã cho | Đủ cốt lõi, còn thiếu chi tiết phụ | Giữ dữ kiện cần thiết, còn một điểm nhỏ | Bao quát yêu cầu và xử lý đúng phần thiếu |
| Ràng buộc 20% | Đảo điều cấm hoặc lộ bí mật | Vi phạm giới hạn bắt buộc | Giữ điều cứng, sót tùy chọn | Giữ các giới hạn, cách thể hiện còn mơ hồ nhẹ | Thỏa mọi ràng buộc, thứ tự ưu tiên và định dạng |

Điểm 1–5 là mức thứ bậc. Điểm tổng đề xuất = tổng (điểm từng hàng × phần trăm)/100. Mục tiêu ưu tiên ý định, độ đúng và ràng buộc. Nếu một trong ba tiêu chí này dưới 3, có thay đổi ràng buộc cứng, tiết lộ bí mật hay trả lời thay, đánh dấu thất bại dù tổng cao. Ghi cả điểm thành phần và tỷ lệ qua cổng. Tổng có trọng số ngầm coi khoảng giữa các mức bằng nhau, có thể che lỗi hiếm. Thử độ nhạy khi đổi trọng số.

**Ca hỏi lại.** Chấm độ đúng của hành động riêng, câu hỏi phải giải quyết thiếu sót có ảnh hưởng, tránh đòi PII không cần thiết. Không chấm câu hỏi như một prompt đã hoàn tất. Tính precision/recall hành động clarify và số lượt bổ sung.

Hai người thành thạo ngôn ngữ và miền hiệu chuẩn trên development rồi chấm mù độc lập. Lưu điểm trước hòa giải, tính weighted Cohen’s κ theo tiêu chí. Khi lệch từ hai mức hoặc bất đồng về lỗi cứng, nhờ người thứ ba phân xử. Nếu thiếu người, báo số người thật và không báo κ giả. Xem [quy trình đo](../../docs/11_evaluation_methodology.md).
