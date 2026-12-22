# DomainPrompt · Lọc và bổ sung dữ liệu long-v2-a

**DP-011 · 21/12/2026 · Bản nội bộ chờ duyệt**

[Excel](../data/processed/long-v2-a/review.xlsx) · [Gói nội bộ](../data/processed/long-v2-a.zip) · [Manifest](../data/processed/long-v2-a/manifest.json) · [Lịch sử từng ID](../data/processed/long-v2-a/decisions.jsonl) · [Phân công Gemini](../planning/GEMINI_NEON_LONG_V2.md)

Bản tạm có **11.761 cặp Việt–Anh, tương đương 23.522 mẫu**, gồm 10.570 cặp giữ lại từ [long-v1-review](LONG_REVIEW.md) và 1.191 cặp mới của Codex. Đã nhận và đối chiếu tệp sửa số liệu của Gemini. Tình huống mới do Gemini phụ trách chưa nằm trong bản này. M2 còn mở. Chưa phê duyệt, chia tập, huấn luyện hoặc đánh giá.

| Miền | 10–63 | 64–127 | 128–255 | 256–640 | Cặp hiện có | Thiếu |
|---|---:|---:|---:|---:|---:|---:|
| General | 1.125 | 1.125 | 938 | 562 | 3.750 | 0 |
| Software Engineering | 1.125 | 1.125 | 937 | 563 | 3.750 | 0 |
| Cybersecurity phòng thủ | 1.125 | 585 | 214 | 237 | 2.161 | 1.589 |
| Machine Learning | 1.125 | 468 | 231 | 276 | 2.100 | 1.650 |
| **Tổng** | **4.500** | **3.303** | **2.320** | **1.638** | **11.761** | **3.239** |

Cần thêm tối thiểu 540 / 724 / 325 cặp Cybersecurity và 657 / 706 / 287 cặp ML theo thứ tự medium, long, extended sau khi lọc. Phần Gemini được giao có dự phòng cho bước này. Bản hiện tại có 8.013 cặp viết lại và 3.748 cặp hỏi làm rõ.

## Đối chiếu 2.378 cặp có cờ số

- Để riêng 138 cặp trong nhóm tạm giữ ban đầu và 140 cặp gần pilot. Hai nhóm này không vào hàng chờ sửa. Giữ nguyên bản cha.
- Codex sửa bốn cặp đã thấy mất dữ kiện trong tiếng Anh. LP1-M-00067 và LP1-M-00662 có lại cỡ mẫu 300 và 250. LP1-C-00191 có lại mức vượt RPO 90 phút và mức sớm RTO 75 phút. LP1-M-00784 có lại loại đặc trưng tài chính và ngưỡng tương quan > 0,95. Cả bốn qua kiểm độ dài sau sửa. 17 cặp ghi ngày bằng tên tháng và 55 cặp có tên chỉ số p95 được đối chiếu riêng, giữ văn bản gốc.
- Tệp trả về gồm 2.024 ID đúng mã băm hàng chờ. Gemini đề xuất sửa 954, ghi tương đương 1.059 và chưa giải quyết 11 do giới hạn token. Codex viết gọn 11 ca về bộ hồi quy 50 ca và đối chiếu hai bộ xếp hạng lại. Kiểm tra trường sửa, đầu vào từng ID, số và nhãn sau sửa. Không chạy script đối tác. Chuyển 131 cặp sang rà thêm vì còn chênh số nhiều chữ số hoặc số mới trong nhãn. Trong đó 130 cặp được đối tác ghi tương đương và một cặp đã được đề xuất sửa.
- Sau tất cả bộ lọc, 401 cặp thực sự có văn bản sửa nằm trong bản này, gồm 4 cặp xác nhận, 391 đề xuất Gemini và 6 ca rút gọn. Các bản sửa khác được giữ trong lịch sử. **564 cặp giữ lại còn cờ về cách ghi hoặc tần suất xuất hiện của chữ số**, trong đó có cả cách viết bằng chữ, số thứ tự và mốc đã hủy. Chưa thể xác nhận tự động rằng mọi khác biệt đều vô hại. Lọc cột D trong Excel để đọc lại cả hai bản ngữ trước khi chấm.

## Lọc trùng và tạo thêm tình huống

Dùng đồ thị E5 và Jaccard từ v1 để chọn đại diện ban đầu. Ưu tiên bốn ca đã sửa và các đỉnh ít quan hệ gần trùng. Khi một ID được giữ, loại các ID kề với nó khỏi lượt chọn. Hai đầu chuỗi có thể cùng được giữ nếu không gần nhau trực tiếp. Cách chọn tham lam này phụ thuộc thứ tự và không bảo đảm tập lớn nhất. Giữ lại ID đối chiếu trong decisions.jsonl. Không xóa dữ liệu gốc.

| Quyết định cho 15.000 ID cũ | Cặp |
|---|---:|
| Giữ để duyệt | 10.570 |
| Loại gần trùng | 3.564 |
| Tách gần pilot | 429 |
| Tạm giữ theo bản trước | 306 |
| Tách rà thêm số liệu | 131 |

Trong 306 cặp tạm giữ đã có 62 cặp gần pilot. Bước kiểm lại sau sửa phát hiện thêm một cặp gần pilot ngoài 428 cặp đã tách riêng. Các nhóm trong bảng không đếm trùng.

Tạo theo 200 bối cảnh và 55 dạng quyết định được soạn riêng, gồm phụ thuộc công việc, sức chứa, so sánh có ràng buộc, cân đối và chuỗi quan sát. Các khoảng dài có đính chính theo ô hoặc theo nhiều dòng. Mỗi kết hợp bối cảnh và quyết định chỉ được dùng một lần trong lô mới. Thay các bảng ngắn lặp khung bằng yêu cầu phần mềm viết riêng. Kiểm 1.835 ứng viên bổ sung, giữ 556 General và 635 Software Engineering, tách 164 cặp gần trùng và 99 cặp gần pilot. Còn 381 cặp dự phòng. Đây là dữ liệu tổng hợp, các tình huống vẫn có thể chung cấu trúc hoặc ý định.

Đã rà lại 13.486 ứng viên gồm dữ liệu cũ đã tuyển, phần sửa và phần mới bằng cả bốn hướng ngôn ngữ, so riêng với 24 đầu vào pilot. E5 FP32 batch 24 trên RTX 5050 Laptop, peak allocated 789,81 MiB. Tập giữ lại không còn cạnh E5 từ 0,97, Jaccard trigram từ 0,85 hay cờ pilot ở 0,885 và 0,40. Không còn prompt hoặc nhãn trùng toàn văn sau chuẩn hóa. Điều này chưa chứng minh mọi ý định đều độc lập.

Cả 26.972 dòng ứng viên vừa ngân sách Qwen với chat template và system của E00. Cực đại riêng là 593 token đầu vào, 256 token nhãn có kết thúc, 841 token tổng. Lần đầu một bản Anh có 63 token. Sau khi diễn đạt rõ nhóm đánh giá, bản này có 65 token. Đã kiểm lại từ đầu sau sửa, không cắt nội dung. Không mở test, OOD hoặc MBPP, không lưu vector và không đổi p2-rc1.

## Tra cứu và tái lập

- candidate_pairs.jsonl lưu cặp chưa duyệt. corrections.jsonl lưu bốn bản chỉnh trực tiếp và kết quả đối chiếu hàng chờ Gemini. decisions.jsonl ghi cả các ứng viên dự phòng. Chỉ dùng cho rà nội bộ. Cột G trong Excel dành cho nhận xét trên bản sao riêng.
- Manifest lưu SHA-256 của dữ liệu cha, hàng chờ, tệp sửa, cấu hình, tài liệu soạn, mã và kết quả. Các tệp của người chấm và cả hai lô v1 được giữ nguyên. Lúc tích hợp đợt tiếp theo cần kiểm lại giao thoa cả hai miền, tiếp tục giữ bản dịch và paraphrase cùng nhóm.
- Python 3.11, môi trường .venv-phase02, PYTHONPATH=src, HF_HUB_OFFLINE=1. Khi tái lập dùng bản sao với đầu ra mới. Giữ tệp sửa Gemini đã khóa đúng hash. Lần lượt chạy các module scripts.data.assign_long_v2, reconcile_long, extend_long, apply_long_repairs, screen_long_v2 với --repaired và từng chế độ e5, lexical, qwen, sau đó release_long_v2 và pack_long_v2 với excel và package. Dùng cùng tiền tố scripts.data cho từng module. 85 kiểm thử trong tests/unit và tests/integration/test_e01.py đã qua.
