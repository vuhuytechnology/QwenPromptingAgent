# DP-024 · Thử nghiệm bổ sung về câu hỏi làm rõ

22/12/2026 UTC+7. Sau lượt 48 câu, thử riêng nhận diện thiếu đầu vào nêu trực tiếp và chặn nội dung có dấu hiệu xin thông tin cá nhân. Không kết hợp với bước gạch đầu dòng. Dùng lại E02-v1 cùng mã runtime, thông số, ngân sách, seed 42, batch 1, warmup và giới hạn của [pilot trước](../RUN.md). Không đổi model, không đo downstream.

AI tự soạn 12 cặp mới sau khi thiết kế quy tắc. 6 cặp nêu rõ phần còn thiếu, 4 cặp đủ dữ kiện có từ dễ gây nhầm, 2 cặp phải suy ra dữ liệu còn thiếu. Bộ này chủ đích thử đúng và sai phạm vi quy tắc, không đại diện lưu lượng thật. Không gộp với 48 câu trước. Đánh giá ẩn nhánh với cùng quy tắc đạt, chuyển kiểm tra thủ công tính trượt. Ghi rõ nếu chặn nhầm. Tách hồi quy D02-vi và D18-en trên văn bản đã sinh trước khi thiết kế. Không tính hai ca này vào số liệu mới.
