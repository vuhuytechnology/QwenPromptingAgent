# E00 · Đăng ký pilot trước khi chạy

Ngày 18/12/2026, Phase 1, DP-007–009. Dùng Qwen gốc với một chỉ dẫn chung, không ví dụ, adapter, retrieval hay downstream. Mục tiêu RQ1 là phát hiện nhầm hành động viết lại với trả lời, RQ7 là xác định chi phí máy. Quan sát ngôn ngữ hỗ trợ thiết kế RQ9. Chưa đánh giá giả thuyết chính hoặc điều chỉnh prompt.

## Phạm vi dữ liệu

Tám ca development tự soạn trong [dev-v1](development.json), gồm bốn ý định song ngữ tác vụ chung, phần mềm, bảo vệ log và chọn mô hình. Đã rà trước khi chạy về tính vô hại, tính tương đương, điều kiện cần hỏi lại và không có thông tin cá nhân. Chỉ đưa trường prompt và một system prompt cố định vào Qwen. Hai ca không có bảng nên phải hỏi lại. Không đọc raw, MBPP, marketing hay tập test. Giữ cả họ ý định ngoài benchmark tương lai.

## Phép đo

- Xác nhận kernel CUDA và phép nhân ma trận sau đồng bộ. Kiểm tra hash nguồn Hub, token và template trước khi nạp weights bằng Safetensors cục bộ. Kiểm phiên bản theo [cấu hình](../../configs/model/qwen.yaml).
- Khóa [pilot](../../configs/experiments/e00_pilot.yaml) và [decoding](../../configs/inference/baseline.yaml). Seed 42, BF16, batch 1, greedy. Giữ repetition penalty 1,1 như cấu hình model, bỏ tùy chọn sampling. Nếu vượt 768 token đầu vào, dừng và rà soát. Tối đa 256 token mới, kết thúc theo EOS của Qwen.
- Ghi riêng thời gian nạp và lượt sinh đầu tiên. Bỏ 3 lượt warm-up, chạy 5 vòng với thứ tự hoán vị theo seed đã khóa. Đo generate bằng đồng hồ đơn điệu giữa hai lần đồng bộ GPU. Đo thêm toàn lượt gồm render, tokenization, chuyển GPU và decode. Dùng percentile nội suy tuyến tính trên 40 lượt, báo p50/p95, số token, peak allocated và reserved. Tốc độ bằng tổng token sinh gồm EOS chia tổng thời gian generate.
- Sau pilot, đo riêng forward ở các độ dài cố định bằng token lặp để kiểm giới hạn bộ nhớ. Không dùng các lượt này để tính latency sinh hay chất lượng. Chạy lại cùng protocol trong tiến trình mới để đối chiếu output và biến thiên thời gian.
- Đọc từng output, phân loại viết lại, hỏi lại, trả lời hộ hoặc hỗn hợp. Kiểm ngôn ngữ, ràng buộc và giả định mới. Không dùng việc đúng hành động thay cho điểm chất lượng hoặc thành công downstream. Các vòng lặp không phải mẫu ngữ nghĩa độc lập.

Mỗi run có ID riêng. Không ghi đè khi thử lại. Nếu gặp lỗi phải lưu nguyên nhân, không loại lượt hỏng để làm đẹp số liệu. Máy chạy WDDM có thể chịu tải nền. Kết quả chỉ mô tả cấu hình và ca ngắn đã đo.
