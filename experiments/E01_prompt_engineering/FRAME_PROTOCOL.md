# E01 · Kiểm tra bổ sung e01-frame-v2

21/12/2026 · Chốt trước khi chạy bổ sung. Sau khi rà 112 đầu ra v1, cả sáu nhánh E01 đều trả lời hộ nhiều hơn E00. Thử đúng một thay đổi về trình bày đầu vào. Giữ toàn bộ v1 và kết luận của v1.

- Giả thuyết thăm dò là đặt văn bản gốc trong ngoặc và nhắc nhiệm vụ biên tập ngay sau đó giúp giảm trả lời hộ. Dùng [một khung chung theo ngôn ngữ](../../prompts/system/e01_frame_v2.yaml) trên mọi lượt user, kể cả ví dụ. Không trích nhãn validation, không rẽ nhánh theo ca, miền hay đáp án.
- Chạy ba nhánh trong cùng tiến trình. E00 không đổi. Framed dùng system của zero. Framed_few dùng cùng system và hai ví dụ của few theo [phạm vi](demo_review.json). So trực tiếp với E00. So khác tiến trình với zero và few của v1 để mô tả thay đổi, không ghép các lần đo latency.
- Giữ [giao thức v1](PROTOCOL.md), cùng 16 ca validation thử nghiệm, tiêu chí chấm, budget, seed, thứ tự ngẫu nhiên, cold start, ba lượt làm nóng, hai ca lặp đủ năm vòng và quy tắc chọn. Chỉ khác khung user và số nhánh. Đánh giá ẩn nhánh một lần. Kiểm tra hash 16 đầu ra E00 với lần chính v1.
- Dừng sau lượt này. Nếu vẫn không đủ điều kiện, giữ E00 làm mốc, không đưa ứng viên mới vào sử dụng. Kết quả thăm dò chịu thiên lệch do đã quan sát tập pilot. Không dùng làm bằng chứng tổng quát hóa. Không thử trên tập kín.
