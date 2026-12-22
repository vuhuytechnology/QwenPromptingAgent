# DomainPrompt · Áp dụng kết quả rà nhãn long-v2-qa1

**DP-011 · 21/12/2026 · long-v2-qa1-applied · Nội bộ**

[Excel](../data/processed/long-v2-qa1-applied/review.xlsx) · [Dữ liệu JSONL](../data/processed/long-v2-qa1-applied/candidate_pairs.jsonl) · [Quyết định từng ID](../data/processed/long-v2-qa1-applied/decisions.jsonl) · [Manifest](../data/processed/long-v2-qa1-applied/manifest.json) · [Báo cáo rà nhãn](LONG_V2_LABEL_QA.md)

Theo quyết định của chủ dự án, áp dụng sửa đúng 83 cặp có trạng thái edit, giữ nguyên 14.756 cặp screened và loại 161 cặp hold khỏi bản dẫn xuất. Trong số loại có 3 ID có đề xuất sửa một phần. Giữ nguyên dữ liệu cha, nhãn gốc và mọi phiếu Excel trước đó. Không bù mẫu mới.

| Miền | Cặp đã sửa | Cặp loại | Cặp còn lại | Mẫu VI và EN |
|---|---:|---:|---:|---:|
| General | 10 | 0 | 3.750 | 7.500 |
| Software Engineering | 29 | 0 | 3.750 | 7.500 |
| Cybersecurity | 43 | 70 | 3.680 | 7.360 |
| Machine Learning | 1 | 91 | 3.659 | 7.318 |
| **Tổng** | **83** | **161** | **14.839** | **29.678** |

Có 10.408 cặp viết lại và 4.431 cặp hỏi làm rõ. Số cặp theo độ dài prompt gốc là 4.500 ở 10–63 token, 4.388 ở 64–127, 3.721 ở 128–255 và 2.230 ở 256–640. Một dòng JSONL chứa cả hai bản ngữ. Excel có hai dòng cho mỗi ID, các cặp đã sửa đứng đầu mỗi trang và cột C ghi trường đã đổi.

## Thay đổi và truy vết

- Sửa 18 nhãn viết hoa SLA và 22 nhãn tiếng Anh lặp từ policy. Khôi phục yêu cầu trả mã bản ghi ở 21 cặp. Thống nhất 21 đề và nhãn tiếng Việt dùng đơn vị buổi học bù. Thêm thứ tự AUC, ECE, Brier trong đề Việt LP2-M-00042 theo bản Anh.
- Tổng cộng sửa 125 trường nội dung gồm 22 đầu vào VI, 60 nhãn VI và 43 nhãn EN. Đồng bộ 18 trường missing chép lại câu hỏi và 21 trường intent chép lại đơn vị cũ. Cập nhật độ dài từ tokenizer sau sửa. Giữ liên kết về nguồn ban đầu và lưu mã băm bản cha của từng ID trong decisions.jsonl.
- Dữ liệu thuộc phạm vi rà nội bộ, chưa được duyệt để huấn luyện, đánh giá chính thức hoặc công bố. Không thay đổi quyền sử dụng p2-rc1, không chia tập, không train.

## Kiểm chứng

- Đối chiếu SHA-256 đầu vào với manifest. Xác nhận 14.756 bản ghi giữ nguyên từng trường, thay đổi khớp với 83 đề xuất, 161 ID bị loại vắng ở cả hai bản ngữ. Đọc lại Excel và đối chiếu nội dung cùng số token với JSONL. Không có prompt hoặc nhãn trùng toàn văn sau chuẩn hóa.
- Đo lại 166 mẫu của 83 cặp đã sửa bằng tokenizer Qwen2.5-1.5B-Instruct. Các cực đại riêng là 572 token đầu vào chat, 244 token nhãn kèm token kết thúc, 748 token toàn chuỗi. Không vượt khoảng đã gán.
- Đối chiếu hai bản ngữ của 22 cặp đổi đầu vào với mọi ID khác và 24 prompt pilot. Cosine E5 lớn nhất lần lượt là 0,968970 và 0,878157, dưới ngưỡng 0,97 và 0,885. Không chạm ngưỡng Jaccard 0,85 và 0,40. Các cặp có đầu vào nguyên vẹn kế thừa kết quả lọc của bản cha. Lọc theo ngưỡng có thể bỏ sót ý định diễn đạt khác nhau.
- Dùng multilingual-e5-small, seed 42, batch 24, FP32 trên RTX 5050 Laptop GPU, driver 621.47. Đỉnh cấp phát PyTorch 741,06 MiB. Không lưu vector. Manifest ghi revision và SHA-256 của tokenizer, encoder, nguồn đầu vào, mã và tệp xuất.
- [Công cụ](../scripts/data/apply_label_qa.py) chạy bằng `python -m scripts.data.apply_label_qa` trong môi trường Python 3.11 ngoại tuyến. Dùng bản sao chưa có thư mục đầu ra để tái tạo. Ruff đạt và 99 kiểm thử đạt với `python -m pytest -q tests/unit tests/integration/test_e01.py`.
