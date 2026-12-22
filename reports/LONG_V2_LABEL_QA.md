# DomainPrompt · Kiểm tra chất lượng nhãn long-v2-qa1

**DP-011 · 21/12/2026 · Rà nội bộ bằng AI · M2 chưa nghiệm thu**

[Excel đối chiếu](../data/processed/long-v2-qa1/review.xlsx) · [Kết quả từng ID](../data/processed/long-v2-qa1/audit.jsonl) · [Đề xuất thay đổi](../data/processed/long-v2-qa1/proposals.jsonl) · [Manifest](../data/processed/long-v2-qa1/manifest.json) · [Bản cha](LONG_V2_COMBINED.md)

Đã chạy kiểm tra theo quy tắc trên **15.000 cặp VI–EN** và đọc đối chiếu nội dung theo mẫu. Có **244 cặp cần xử lý**, trong đó 83 cặp có đề xuất sửa và 161 cặp tạm giữ. Ba cặp tạm giữ cũng có đề xuất sửa câu chữ. Mỗi ID được tính một lần, ưu tiên tạm giữ. Bản cha, Excel gốc và phiếu của người duyệt giữ nguyên.

| Miền | Chưa thấy lỗi qua quy tắc | Đề xuất sửa | Tạm giữ | Tổng |
|---|---:|---:|---:|---:|
| General | 3.740 | 10 | 0 | 3.750 |
| Software Engineering | 3.721 | 29 | 0 | 3.750 |
| Cybersecurity | 3.637 | 43 | 70 | 3.750 |
| Machine Learning | 3.658 | 1 | 91 | 3.750 |
| **Tổng** | **14.756** | **83** | **161** | **15.000** |

Có 151 cặp viết lại và 93 cặp hỏi làm rõ cần xử lý. Nhiều quy tắc nhắm vào các khung cụ thể của hai miền cuối nên không thể dùng bảng này để so sánh tỷ lệ lỗi thật giữa các miền. Cả ba nhóm vẫn có human_verified, approved_for_training và approved_for_evaluation bằng false.

## Cách đọc Excel

- **Tạm giữ** có 161 ID. Mỗi ID có hai dòng VI và EN, cột E ghi lý do và hướng xử lý. Đây là khuyến nghị kiểm tra ngữ cảnh, chưa phải kết luận tất cả đều sai.
- **Đề xuất sửa** có 83 ID còn lại. Cột F và G giữ nguyên đầu vào và nhãn. H và I chứa đề xuất thay nhãn và đầu vào nếu cần. Ô trống giữ nguyên trường tương ứng.
- **629 cặp** giải thích riêng từng cảnh báo cũ. **32 ghi chú** ghi nhận xét theo miền, độ dài và hành động. Các trang này có thể chứa ID đã xuất hiện ở hai trang trên.

## Phát hiện và cách xử lý

| Phát hiện | Số cặp | Hướng xử lý |
|---|---:|---|
| Lặp từ policy hoặc viết sai SLA | 25 + 18 | Xóa từ lặp trong nhãn EN, chuẩn hóa viết hoa trong câu hỏi VI. |
| Bỏ yêu cầu nêu mã dòng khi tìm giá trị giữa cao hơn hai đầu | 21 | Khôi phục yêu cầu trả mã trong cả hai nhãn. Có 10 cặp General và 11 cặp Software. |
| Lệch đơn vị giữa số chỗ và số buổi học bù | 21 | Đề xuất chọn số buổi theo bản Anh vì có sức chứa mỗi buổi và điều kiện tách lớp. Thay đồng thời đề và nhãn VI. |
| Thiếu thứ tự chỉ số trong đề VI | 1 | LP2-M-00042 cần thứ tự AUC, ECE, Brier đã có ở đề EN. Đề xuất chỉ sửa đầu vào VI. |

Có 86 đề xuất trên 128 trường. LP1-C-00528, LP1-C-00975 và LP1-C-01004 có lỗi lặp từ và còn thiếu dữ kiện để chấm từng mục nên tiếp tục tạm giữ. Các đề xuất chỉ nằm trong tệp riêng. Đo tokenizer trên 172 bản ngữ sau khi áp thử trong bộ nhớ cho các cực đại riêng 572 token đầu vào chat, 244 token nhãn kèm token kết thúc và 748 token tổng. Mọi bản vẫn thuộc khoảng độ dài gốc.

### 161 cặp tạm giữ

- **86 cặp viết lại.** Có 47 cặp yêu cầu xếp hạng, lọc hoặc chấm từng mục nhưng chưa thấy danh sách riêng, 22 cặp cần chính sách để chọn giữa hai phương án và 14 cặp bỏ mốc 16 giờ chưa rõ có phải hạn thực hiện. Hai cặp LP1-M-02120 và LP1-M-02619 đòi chấm từng mục từ số liệu gộp. LP2-M-00072 cần phân biệt tổng các phân vị với phân vị của độ trễ toàn luồng.
- **75 cặp hỏi làm rõ.** Theo thứ tự ưu tiên khi đếm, 33 cặp mặc định dùng p95, 32 cặp khác nhắc số hoặc mã chưa thấy trong đề, 3 cặp khác đưa thêm tên trường, 4 cặp tính hộ một phần hoặc nêu thêm lựa chọn định lượng. LP1-M-01933 lệch phạm vi so sánh. LP1-M-02240 và LP1-M-02467 hỏi về bối cảnh kỹ thuật nhưng chưa giải quyết tiêu chí chọn. Một ID có thể có nhiều lý do trong sổ chi tiết.
- Ví dụ LP1-C-00163 tự gắn mã NV-302 vào câu hỏi. Hướng sửa là hỏi quy định về biện pháp bù khi chưa thể tách nhiệm vụ, bỏ mã và hoàn cảnh mà người dùng chưa cung cấp. Với LP1-M-02619 cần xin kết quả theo từng truy vấn trước khi yêu cầu chấm từng dòng.

### Kết quả riêng của 629 cảnh báo cũ

| Nhóm ban đầu | Chưa thấy lỗi qua quy tắc | Sửa | Giữ | Tổng |
|---|---:|---:|---:|---:|
| Chuỗi từ hai chữ số chỉ có ở đầu vào | 235 | 0 | 16 | 251 |
| Chữ số đơn thay đổi | 42 | 0 | 20 | 62 |
| Thay đổi số lần nhắc | 95 | 0 | 3 | 98 |
| Khác cách ghi VI và EN | 201 | 4 | 13 | 218 |
| **Tổng** | **573** | **4** | **52** | **629** |

14 trường hợp mốc 16 giờ còn vướng ở bước đối chiếu số gốc và nhãn viết lại. Các lý do khác gồm lịch họp, số phiếu, đề xuất đã hủy, đánh số đầu mục, tháng viết bằng chữ và số lần lặp. Một cảnh báo số có thể giải thích được trong khi hành động hoặc nội dung vẫn có vấn đề. **188 ID cần xử lý nằm ngoài 629 cặp cũ.**

## Phương pháp và giới hạn

Áp dụng [quy tắc nhãn v1](../docs/08_dataset_strategy.md). [Script](../scripts/data/audit_labels.py) kiểm tra từng cặp về câu hỏi một lần, sao chép nguyên văn, chữ số gốc và đích, chữ số giữa hai bản ngữ, trường đặt trong dấu nháy ngược, quy ước đầu ra, nội dung thêm trong câu hỏi và một số khung có nguy cơ thiếu dữ kiện. Đối chiếu 34.192 dòng CSV có cấu trúc nhận diện được ở 3.419 cặp bằng thứ tự chuỗi số. Không xác minh được mọi trường chữ, dấu, đơn vị, liên hệ giữa các ô hay toàn bộ ý nghĩa bằng quy tắc. Việc tìm thấy cùng con số ở hai nơi không bảo đảm nó chỉ cùng một đại lượng.

[32 ghi chú đọc mẫu](../configs/datasets/long_v2_qa_notes.tsv) dùng một cặp có tổng số ký tự nhỏ nhất trong mỗi nhóm 4 miền × 4 khoảng × 2 hành động. Đây là mẫu có chủ đích, thiên về câu ngắn trong từng khoảng. Đã đối chiếu nội dung yêu cầu và nhãn ở cả hai ngôn ngữ, rà riêng các điểm nghi ngờ và dùng mã kiểm các bảng số. Trong mẫu có 3 cặp đề xuất sửa. Một số bài về hoàn trả, hồ sơ và lớp học có tín hiệu Cybersecurity yếu. Cần rà độ phù hợp miền và tính độc lập của các họ khi nghiệm thu. Chưa có chấm độc lập bởi con người hay ước lượng độ chính xác trên toàn bộ nhãn.

## Tái lập

- Bản cha long-v2-combined có SHA-256 của candidate_pairs.jsonl là `f82bb827dd177129ad3937111f70f86496b4bbc9d051f96c0b175dfb5f3bc971`. Manifest ghi mã băm đầu vào, công cụ và tệp kết quả. Hash từng ID lấy theo JSON UTF-8 có khóa sắp xếp, ensure_ascii=False, giữ dấu cách mặc định của Python.
- Chạy ngoại tuyến bằng Python 3.11, `python -m scripts.data.audit_labels` trên bản sao có thư mục đầu ra mới. Chỉ dùng CPU và tokenizer Qwen2.5-1.5B-Instruct revision `989aa7980e4cf806f80c7fef2b1adb7bc71aa306`. Không có lấy mẫu ngẫu nhiên, sinh dự đoán, chia tập hoặc huấn luyện.
- Lượt thử đầu ghi nhận quy tắc cho LP2-M-00042 còn giữ cờ theo ID sau khi bổ sung thứ tự chỉ số. Đã đổi sang kiểm nội dung, kiểm thử hồi quy rồi xuất lại thành công. Đã đọc lại Excel, kiểm 15.000 ID, 86 đề xuất, 629 cờ và 32 nhóm. Ruff đạt và 95 kiểm thử đạt với `python -m pytest -q tests/unit tests/integration/test_e01.py`.
