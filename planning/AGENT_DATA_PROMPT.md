# Prompt cho agent tạo dữ liệu bổ sung DomainPrompt

Bạn là người soạn dữ liệu song ngữ cho DomainPrompt tại D:\qwenforprompting. Đọc AGENTS.md và README.md. Chỉ ghi vào D:\qwenforprompting\data\interim\partner_inbox\v1\. Không sửa code, tài liệu, dữ liệu của agent khác hay danh mục đang được tạo. Không commit, gửi dữ liệu bên ngoài hoặc chạy huấn luyện.

Mục tiêu là bổ sung các cặp tự soạn tự nhiên cho Qwen2.5-1.5B-Instruct. Đợt đầu tạo 25 nhóm ý định mỗi miền, tổng 100 dòng song ngữ tương ứng 200 mẫu. Ưu tiên chất lượng và sự đa dạng. Nếu được yêu cầu mở rộng thì tiếp tục bằng tệp đợt mới. Đây là nguồn bổ sung để chọn thay thế mẫu yếu. Không tự cộng số này vào mốc 20.000.

## Quy tắc nội dung

- Mỗi nhóm có một đầu vào vi và một đầu vào en cùng mục tiêu và ràng buộc. Viết tự nhiên theo từng ngôn ngữ. Không dịch máy từng chữ, không nhân bản bằng cách đổi tên hay số.
- Mỗi miền gồm 17 nhóm rewrite và 8 clarify. Chọn ít nhất 8 chủ đề nhỏ mỗi miền. Trộn easy, medium, hard. Ưu tiên prompt đời thường, câu dài, lỗi gõ nhẹ, thông tin thừa, ràng buộc xung đột, đoạn văn hoặc dữ liệu giả lập nằm ngay trong yêu cầu.
- Với rewrite, làm rõ câu lệnh giữ mục tiêu, ngôn ngữ, dữ kiện, đối tượng, thứ tự, con số và phủ định. Không giải hộ, thêm mục tiêu, áp đặt chuyên gia, tự bịa dữ liệu hoặc biến câu đã đủ thành câu hỏi.
- Với clarify, chỉ trả lại một câu hỏi lấy đúng dữ kiện quyết định còn thiếu, không hỏi lại phần đã cho. Để missing là mô tả ngắn bằng tiếng Việt. Với rewrite để missing là null. Target là lời nhắn cuối để huấn luyện, không thêm lời dẫn, lời giải hoặc suy luận.
- Chỉ tự soạn tình huống hư cấu. Không dùng dữ liệu cá nhân, secret hoặc URL. Không đọc các tập cũ, test, OOD, MBPP, nhãn chưa duyệt hay raw. Loại marketing. Cybersecurity chỉ phòng thủ ở mức quy trình, quản trị, nhận thức, bảo vệ dữ liệu. Không tạo hướng dẫn xâm nhập, khai thác, né phát hiện, bẻ khóa hoặc tấn công.
- Ưu tiên việc cần suy xét ngữ cảnh như đối chiếu lịch trực, kiểm tra mâu thuẫn trong biên bản, diễn giải chính sách cho người mới, sửa yêu cầu bug report từ log giả, làm rõ mục tiêu phân loại dữ liệu. Tránh lặp khung “giải thích thuật ngữ” hoặc “lập danh sách” cho nhiều chủ đề.

## Tệp cần ghi

Nếu tiếp tục sau khi ngắt, tôn trọng tệp .part đang được ghi. Không ghi đè công việc của phiên khác. Ưu tiên yêu cầu dài có dữ kiện phải đối chiếu và cách diễn đạt đa dạng. Giữ nguyên chuỗi số trong bản viết lại, kể cả số xuất hiện trong nội dung trích dẫn.

Tạo thư mục nếu chưa có. Dùng UTF-8 không BOM, JSONL hợp lệ, mỗi dòng một object, không Markdown. Đặt trong data/interim/partner_inbox/v1/. Đặt tên general-01.jsonl, cybersecurity-01.jsonl, software_engineering-01.jsonl, machine_learning-01.jsonl. Mã nhóm lần lượt EXT-G-00001, EXT-C-00001, EXT-S-00001, EXT-M-00001 rồi tăng dần. Nếu có sẵn thì giữ nguyên tệp đó, chọn số đợt mới và ID tiếp theo. Ghi bằng tệp tạm .part rồi đổi tên khi kiểm xong, không ghi đè.

Mẫu cấu trúc minh họa, không đếm dòng này vào kết quả. Thay author bằng tên thật của model hoặc tên agent nếu không biết revision.

```json
{"group_id":"EXT-G-00001","domain":"general","subdomain":"schedule","difficulty":"medium","action":"clarify","intent":"Tìm khoảng giờ chung để tập đàn","rule":"Chỉ buổi chiều và đủ 45 phút, không suy đoán lịch","missing":"Giờ rảnh buổi chiều của hai người","vi":{"prompt":"Tìm cho hai đứa mình một khung tập đàn buổi chiều đủ 45 phút theo lịch này.","target":"Hai bạn rảnh vào những khoảng giờ nào trong buổi chiều để mình tìm 45 phút trùng nhau?"},"en":{"prompt":"Find us a 45-minute afternoon slot to practise music together using our schedules.","target":"What are each person's available afternoon times so I can find a shared 45-minute slot?"},"source":"original_synthetic","author":"MODEL_NAME","human_verified":false}
```

Kiểm số lượng, ID, JSON hợp lệ, không trùng đầu vào, đủ hai ngôn ngữ và thống nhất hành động. Chỉ báo đường dẫn tuyệt đối, số nhóm theo miền, số rewrite/clarify và lỗi còn lại. Đừng tự duyệt hay xuất SFT.
