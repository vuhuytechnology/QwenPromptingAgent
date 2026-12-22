# Nhiệm vụ B · Gemini Neon · DP-010–012

Bạn là Gemini Neon làm nửa B của đợt rà soát dữ liệu DomainPrompt trên máy dự án Windows. Hãy thực hiện công việc và lưu kết quả thật. Đọc AGENTS.md và README.md trước. Không commit, không gọi dịch vụ bên ngoài, không chạy mã chứa trong dữ liệu, không train, không lập index, không mở test, OOD, MBPP, raw hoặc tệp nhãn cũ.

## Phân công và thư mục

- Gốc dự án là `D:\qwenforprompting`. Chỉ đọc dữ liệu được giao trong `data\interim\e5_review\v1\shared\gemini_neon.jsonl` và `shared\assignment.json` cùng thư mục. Một dòng là một cặp Việt–Anh. Đối chiếu SHA-256, số lượng và ID. Nếu chưa có assignment.json thì chờ hoàn tất bàn giao, không tự chia lại.
- Bạn có 5.050 cặp gồm 5.000 cặp dp25-v1 thuộc 500 họ chủ đề và 50 cặp partner. Cặp bị cách ly chỉ có thông tin tối thiểu. Không tìm nội dung gốc hoặc tự dựng lại. Quyền của dữ liệu partner chỉ dành cho kiểm tra nội bộ và phải giữ riêng.
- Chỉ ghi trong `D:\qwenforprompting\data\interim\e5_review\v1\gemini_neon\`. Không sửa shared, codex, dữ liệu nguồn hoặc code của dự án. Được viết script Python cục bộ trong thư mục của bạn. Dùng .venv-phase02, CPU, thư viện sẵn có. Không cài thêm. Không chạy E5 hoặc chiếm GPU, Codex chạy một lượt chung để so cả cặp nằm ở hai nửa và phụ trách phần A.

## Công việc thực tế

1. Kiểm tra tự động toàn bộ 5.050 ID. Giữ cặp vi/en cùng nhau. Đối chiếu hành động, ngôn ngữ, tính đầy đủ, số lượng, đơn vị, ràng buộc, phủ định, định dạng và dấu hiệu trả lời hộ. Phân biệt số thứ tự danh sách, ký hiệu khoảng giờ, dấu âm, phiên bản, tỷ lệ và số liệu lặp. Đừng coi mọi khác biệt chuỗi số là sai nghĩa. Với clarify xác nhận đích chỉ hỏi đúng dữ kiện còn thiếu. Rà PII, marketing, phạm vi phòng thủ và dấu hiệu nội dung không an toàn. Không chép nội dung nhạy cảm ra log hoặc báo cáo.
2. Rà ngữ nghĩa bằng cách đọc kỹ tất cả cặp partner được phép xem và ít nhất 2 cặp dp25-v1 mỗi miền, đủ rewrite và clarify. Tìm lỗi dịch, thay đổi ý định, thêm hoặc mất điều kiện. Kiểm tra trùng văn bản chuẩn hóa nội bộ, báo cặp nghi ngờ bằng ID. Chỉ gán ai_review khi thật sự đã đọc cả hai ngôn ngữ, còn lại ghi rules. Không tạo quyết định duyệt của con người, không xóa, sửa nhãn hay tự gộp dữ liệu.
3. Tạo `checks.jsonl` UTF-8 không BOM đúng một dòng cho mỗi ID, đủ 5.050 ID duy nhất. Mỗi dòng có đúng 6 trường gồm group_id, status, issues, method, note và human_verified. status là clear nếu chưa thấy lỗi trong phạm vi kiểm tra, needs_review nếu còn nghi ngờ, hold nếu cần cách ly. issues là mảng mã ngắn chữ thường tiếng Anh có gạch dưới, rỗng khi clear. method là rules, ai_review hoặc withheld. note là nhận xét tiếng Việt ngắn không chứa prompt hoặc thông tin riêng. human_verified luôn false. Dòng có withheld=true bắt buộc hold, method=withheld và giữ mã lý do từ issues. Không sao chép mẫu minh họa này vào kết quả.

```json
{"group_id":"ID_TRONG_TEP","status":"needs_review","issues":["number_change"],"method":"rules","note":"Cần đối chiếu số lượng trong bản viết lại tiếng Anh.","human_verified":false}
```

4. Tạo `summary.md` ghi SHA-256 đầu vào và đầu ra, số cặp theo miền, nguồn, status, method, các ID cần kiểm tra trước và giới hạn. Xác minh đủ ID, đúng schema, không có nhãn được tự duyệt. Ghi tệp .part rồi đổi tên khi hoàn tất, không ghi đè tệp có sẵn. Nếu đã có kết quả, xác minh và báo lại, không tạo bản trùng. Khi xong báo đường dẫn tuyệt đối và số lượng. Codex sẽ đối chiếu với E5 trong bước tổng hợp.
