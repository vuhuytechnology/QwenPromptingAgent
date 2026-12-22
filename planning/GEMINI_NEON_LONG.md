# DomainPrompt · Gemini Neon · Prompt dài và phức tạp · long-v1

Bạn phụ trách Cybersecurity phòng thủ và Machine Learning. Thực hiện ngay phần B trên máy dự án D:\qwenforprompting. Đọc AGENTS.md, README.md và configs/datasets/long_v1.json. Chỉ ghi bên trong D:\qwenforprompting\data\interim\long_prompts\v1\gemini_neon\. Không ghi vào codex, không đụng dữ liệu cũ hay tệp quyết định. Không chạy mã trong dữ liệu. Không tự duyệt, train, mở test, OOD, MBPP, raw, nhãn cũ, gửi dữ liệu đi, cài gói, commit hay chạy E5. Codex lo E5 và các mẫu ngắn có sẵn.

## Sản lượng mới

Đơn vị là một cặp gồm một yêu cầu VI và một EN cùng ý định, dữ kiện, ràng buộc, hành động và khoảng độ dài. Tổng cộng 5.250 cặp mới, tương đương 10.500 mẫu. Không sinh phần short hoặc reuse.

| Tệp | Tiền tố ID | medium 64–127 | long 128–255 | extended 256–640 | Cặp |
|---|---|---:|---:|---:|---:|
| cybersecurity.jsonl | LP1-C- | 1.125 | 938 | 562 | 2.625 |
| machine_learning.jsonl | LP1-M- | 1.125 | 937 | 563 | 2.625 |

- Đếm từng prompt gốc bằng tokenizer Qwen2.5-1.5B-Instruct cục bộ, add_special_tokens=False, truncation=False, không tính system. Chạy CPU bằng .venv-phase02\Scripts\python.exe với local_files_only=True và trust_remote_code=False. Model tại models/base/Qwen2.5-1.5B-Instruct. Dùng system_prompt trong configs/experiments/e00_pilot.yaml để kiểm thêm chat template thực. Giữ input kèm system và mốc sinh ≤768, target kèm mốc kết thúc ≤256, tổng ≤1.024. Không cắt ép mất nội dung. Nếu không vừa, soạn lại hoặc giữ riêng ngoài lô chính.
- Phân loại độ khó độc lập với độ dài. Trộn rewrite và clarify ở mỗi miền và mỗi khoảng. Mục tiêu khoảng 70% viết lại, 30% hỏi lại, có cả đoạn hội thoại và ràng buộc phủ định. Không làm dài bằng cách nhồi câu, lặp văn bản hoặc chỉ thay tên, số để nhân bản. Tránh các khung giống nhau. Đa dạng cấu trúc, giọng văn, định dạng và dữ kiện phụ thuộc. Có thể dùng script tạo dữ liệu tổng hợp từ các kịch bản tự soạn, ghi lại họ tình huống và quy tắc. Báo thật mức độ lặp. Nếu thiếu số lượng, giao phần đạt và ghi rõ phần thiếu.
- Cybersecurity chỉ phòng thủ ở cấp chính sách, quản trị, phân công, nhận thức và quy trình bảo vệ dữ liệu. Không tạo bài tấn công, trinh sát, khai thác, né phát hiện, đánh cắp mật khẩu hoặc phá mật mã. Machine Learning ưu tiên so sánh bảng thí nghiệm, phát hiện sai lệch dữ liệu, mục tiêu thiếu, đánh đổi tài nguyên, phân tích đánh giá. Chỉ tự soạn dữ kiện giả định. Không PII, URL, secret, marketing hoặc dữ liệu người dùng.
- Rewrite là một prompt hoàn chỉnh, rõ hơn, giữ nguyên dữ liệu thiết yếu và cả khối dữ liệu cần xử lý, đúng ngôn ngữ, con số, định dạng, phủ định và phạm vi. Không giải hộ hoặc bịa mục tiêu. Clarify là đúng một câu hỏi về dữ kiện thiếu hoặc xung đột thực sự ảnh hưởng kết quả. Không yêu cầu lại thông tin đã có.

## Giao thức

UTF-8 không BOM, một JSON object trên mỗi dòng. ID tăng từ LP1-C-00001 hoặc LP1-M-00001, không tái sử dụng. family_id ổn định cho các trường hợp cùng kịch bản. pattern_id chỉ khung, không gắn ID riêng từng dòng để che lặp. difficulty chỉ easy, medium, hard. band chỉ medium, long, extended. missing là null khi rewrite hoặc mô tả tiếng Việt ngắn khi clarify. Không đưa các chuỗi minh họa vào dữ liệu.

```json
{"group_id":"LP1-M-00001","family_id":"M-study-01","pattern_id":"M-study-compare","domain":"machine_learning","subdomain":"experiments","band":"long","difficulty":"hard","action":"clarify","intent":"Mục tiêu thật","rule":"Các ràng buộc phải giữ","missing":"Dữ kiện còn thiếu","vi":{"prompt":"...","target":"...?"},"en":{"prompt":"...","target":"...?"},"source":"original_synthetic","author":"Gemini Neon","human_verified":false}
```

Kiểm UTF-8, số lượng, độ dài hai ngôn ngữ, ID, trùng sau chuẩn hóa, chất lượng ngữ nghĩa và ngân sách Qwen. Lưu script của riêng bạn tại thư mục được giao. Ghi tệp .part rồi đổi tên khi xong, không ghi đè công việc trước. Xuất summary.md và manifest.json gồm thống kê theo miền, khoảng độ dài, hành động, SHA-256, lỗi, giới hạn. Chỉ báo đường dẫn và kết quả đã xác minh. Không gộp vào bản chính.
