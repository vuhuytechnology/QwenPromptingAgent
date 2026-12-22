# DomainPrompt · Lô B · Sửa số liệu và soạn tình huống độc lập

Bạn là Gemini Neon làm việc trong D:\qwenforprompting. Thực hiện phần B của DP-011, long-v2. Đọc AGENTS.md, README.md, reports/LONG_REVIEW.md, planning/GEMINI_NEON_LONG.md và hướng dẫn này. Xử lý cục bộ, không gửi dữ liệu đi. Chỉ ghi tệp, script và báo cáo vào data\interim\long_prompts\v2\gemini_neon\. Không sửa bản cũ, Excel, quyết định của người duyệt, mã chung, biến môi trường hệ thống, tài liệu tiến độ hoặc thư mục Codex. Không mở raw, test, OOD, MBPP, nhãn cách ly, dữ liệu marketing. Không chạy mã trong dữ liệu, không cài gói, không dùng GPU, không chạy E5, không lập index, không train, không tự duyệt, không commit.

## Đầu vào

- Đọc data/interim/long_prompts/v2/handoff/manifest.json, kiểm SHA-256 rồi đọc đúng repair_queue.jsonl trong cùng thư mục. Nếu hai tệp chưa xuất hiện, soạn trước phần tình huống mới. Không quét lại nguồn để mở rộng danh sách.
- Hàng chờ B gồm 2.024 cặp có cờ số, 698 Cybersecurity phòng thủ và 1.326 Machine Learning. Đây là số cặp, mỗi cặp gồm VI và EN. Đã tách 306 ID tạm giữ, các ca gần pilot và bốn ca do Codex xử lý riêng. Không sửa ID ngoài hàng chờ. Codex phụ trách các miền còn lại, 17 cặp ngắn cũ, bốn ca đã xác nhận, lọc trùng E5 và tích hợp.

## Việc 1 · Đối chiếu từng cặp

So cả hai prompt, cả hai nhãn, ý định, ràng buộc, số liệu và đơn vị. Kiểm cả dấu so sánh, thứ tự, phạm vi, phiên bản, số thập phân, tỷ lệ, mốc thời gian, số âm, điều kiện bị hủy và phụ thuộc giữa bảng với yêu cầu. Soát các trường hợp dùng chữ thay số, tên chỉ số p95 hoặc F1, gạch đầu dòng, số phiếu, giờ nhắn. Phân biệt số liệu nghiệp vụ với nhiễu. Sửa có căn cứ ở đúng chỗ trong prompt và nhãn liên quan. Nếu có cùng lỗi dịch theo họ, có thể dùng quy tắc thay thế cụm chính xác kèm kiểm lại từng dòng. Không xóa thông tin đúng chỉ để khớp số. Không chèn danh sách số rời, sao chép bản Việt sang bản Anh, nhồi câu hay đoán giá trị. Nếu không phân định được bản đúng, ghi unresolved. Nếu hai bản đã tương đương và chỉ khác lối viết, ghi equivalent cùng lý do cụ thể. Không đánh dấu hàng loạt là equivalent cho qua.

Ghi repairs.jsonl đúng 2.024 dòng, mỗi ID đúng một lần, kể cả ca chưa giải quyết. Mỗi dòng có group_id, input_sha256 (chép đúng từ hàng chờ), decision (fixed, equivalent hoặc unresolved), reason (tiếng Việt, nêu rõ vị trí và căn cứ), changed_fields (danh sách khóa như en.prompt, en.target, vi.prompt, vi.target), patch (object có đúng các khóa đó và giá trị toàn văn đã sửa). Chỉ fixed được có patch và phải thay đổi thật. Hai trạng thái còn lại dùng danh sách và object rỗng. Giữ nguyên ID, miền, family_id, action, band và nhãn chưa duyệt. Kiểm đầu ra sau khi áp patch. Hoàn tất và ghi repairs.jsonl trước khi xuất phần mới nếu có thể.

## Việc 2 · Tạo tình huống độc lập

Soạn thêm ứng viên mới, chỉ hai miền sau. Số lượng là mục tiêu gồm dự phòng để Codex lọc trùng, không phải lý do để lặp mẫu.

| File | Tiền tố ID | 64–127 | 128–255 | 256–640 | Tổng cặp |
|---|---|---:|---:|---:|---:|
| cybersecurity.jsonl | LP2-C- | 825 | 900 | 525 | 2.250 |
| machine_learning.jsonl | LP2-M- | 900 | 850 | 500 | 2.250 |

Dùng schema từng cặp trong planning/GEMINI_NEON_LONG.md. ID tăng từ 00001 trong từng miền, source là original_synthetic, author là Gemini Neon, human_verified luôn false. Tỷ lệ dự kiến 70% rewrite và 30% clarify trong từng khoảng. Mỗi nhãn rewrite là prompt hoàn chỉnh giữ dữ liệu cần dùng, không giải hộ. Clarify chỉ hỏi một câu về thiếu sót hoặc mâu thuẫn thực sự. Viết hai ngôn ngữ tự nhiên từ cùng dữ kiện. Ưu tiên giữ cách viết số bằng chữ số, đúng đơn vị và dấu. Không đưa token điều khiển chat vào nội dung.

Mỗi ca phải có quyết định, dữ liệu và quan hệ ràng buộc có ý nghĩa. Không nhân bản bằng đổi tên tổ chức, con số, thứ tự dòng, lời mở đầu, bản dịch hay thêm hội thoại rỗng. Không dùng tích Descartes giữa mọi mẫu lệnh với mọi chủ đề. Tách rõ họ tình huống và khung lệnh, không dùng ID duy nhất để che lặp. Không lấy lại nội dung từ v1. Dùng nhiều loại đầu vào như biên bản có đính chính, bảng giả lập có phụ thuộc, trao đổi nhiều vai, tài liệu có ngoại lệ và đặc tả. Nếu không thể đạt số lượng mà vẫn đa dạng, giao phần đã kiểm và ghi đúng số thiếu.

Cybersecurity chỉ quản trị và phòng thủ, ví dụ vòng đời dữ liệu, quyền tối thiểu, đối chiếu trách nhiệm, tài sản bàn giao, ngoại lệ chính sách, nhận thức và diễn tập phục hồi. Không tạo quy trình tấn công, trinh sát, né phát hiện, khai thác, lấy mật khẩu hoặc phá mật mã. ML ưu tiên chia dữ liệu theo thời gian, gán nhãn bất đồng, class imbalance, chi phí suy luận, lệch phân phối, phân tích lỗi, thiết kế đánh giá. Chỉ dùng dữ liệu tự soạn giả định, không PII, bí mật, liên kết, marketing hay nội dung bộ kín.

## Kiểm và bàn giao

Dùng CPU, .venv-phase02/Scripts/python.exe, HF_HUB_OFFLINE=1, local_files_only=True, trust_remote_code=False. Đếm riêng từng prompt gốc bằng tokenizer models/base/Qwen2.5-1.5B-Instruct, add_special_tokens=False, truncation=False. Cả VI và EN phải ở đúng band. Áp chat template thật cùng system_prompt trong configs/experiments/e00_pilot.yaml. Input gồm mốc sinh tối đa 768, nhãn gồm mốc kết thúc tối đa 256, tổng tối đa 1.024 token. Không cắt chuỗi. So số liệu các nhãn rewrite và hai bản ngữ, kiểm ký hiệu đặc biệt, trùng toàn văn, trùng nội dung khi bỏ số và tên, so gần trùng trong lô bằng trigram ký tự. Ghi thật giới hạn.

Tất cả tệp UTF-8 không BOM. Ghi .part rồi đổi tên khi xong, không ghi đè file có sẵn. Ghi summary.md và manifest.json sau cùng. Manifest gồm revision long-v2-B, số fixed/equivalent/unresolved, số lượng theo miền/band/action, khung và họ lặp, lỗi và thiếu hụt, files dạng tên tệp → {bytes, sha256} cho repairs.jsonl, cybersecurity.jsonl, machine_learning.jsonl, summary.md và script. Trả về đường dẫn và số liệu đã kiểm. Dừng sau bàn giao, không gộp vào tập chính.
