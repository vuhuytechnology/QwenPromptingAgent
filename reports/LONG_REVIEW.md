# DomainPrompt · Đối chiếu hai lô prompt dài

**DP-011 · long-v1-review · 21/12/2026 · Toàn bộ nhãn chờ duyệt**

Đã nhận đủ 15.000 cặp Việt–Anh, tương đương 30.000 mẫu. Có **8.420 cặp chưa có cờ tự động** và 6.580 cặp có ít nhất một cờ. Số lượng đủ theo kế hoạch. Số tình huống độc lập và chất lượng nhãn vẫn cần người chấm xác nhận.

[Excel rà nhãn](../data/processed/long-v1-review/review.xlsx) · [Gói nội bộ](../data/processed/long-v1-review.zip) · [Manifest](../data/processed/long-v1-review/manifest.json) · [Danh sách tạm giữ](../data/processed/long-v1-review/hold_ids.jsonl) · [Báo cáo lô A](LONG_PROMPTS.md) · [Đề bài lô B](../planning/GEMINI_NEON_LONG.md)

## Những việc nên rà trước

1. Mở trang **Bắt đầu** trong Excel. Bốn ID màu xanh dẫn đến các cặp đã quan sát thấy chênh lệch số liệu. Ở LP1-M-00067, bản Việt yêu cầu 300 ca đánh giá, bản Anh bỏ cỡ mẫu. LP1-M-00662 thiếu 250 ca trong bản Anh. LP1-M-00784 cần đối chiếu ngưỡng 0,95. LP1-C-00191 thiếu các chênh lệch 90 và 75 phút trong bản Anh. Đây là bốn ca chọn theo cờ để kiểm tra, chưa đủ để ước lượng tỷ lệ sai chung.
2. Trang **Giữ** liệt kê 306 ID tạm ẩn. LP1-M-02502 có token kết thúc lượt chat của Qwen trong hai nhãn, cần diễn đạt lại trước khi dùng. Có 50 cặp khớp bộ dò chuỗi nhạy cảm, trong đó 2 cặp khớp ngày giờ và 48 cặp có dạng tên trường token. Có 255 cặp gặp từ khóa cần kiểm tra phạm vi. Cần đọc ngữ cảnh để phân biệt nội dung quản trị dữ liệu với marketing. Chưa kết luận những cặp này có dữ liệu cá nhân hoặc thuộc miền bị loại.
3. Rà các cặp có cờ số, ưu tiên **Số nhiều chữ số**. Kiểm bản dịch, tên biến, số liệu trong bảng, thông tin bị đính chính và thứ tự yêu cầu. Viết số bằng chữ, mã phiếu và số thứ tự đều có thể gây báo nhầm. Riêng 55 cờ số ở lô Codex xuất hiện khi đếm cả chữ số trong p95. Bộ kiểm lần trước bỏ qua tên chỉ số này. Hai cách đếm không làm thay đổi nhãn gốc.
4. Xem cột **Gần nhất** và **Cụm** trong các trang miền. Bấm ID màu xanh để so cặp có cờ E5. Tách các ca gần pilot khỏi đánh giá độc lập trong lúc chờ rà. Kiểm từng nhãn có viết lại đúng ý, giữ đủ dữ liệu hay hỏi đúng phần thiếu. Ghi nhận xét tại cột I trong bản sao riêng.

## Hàng chờ theo ưu tiên

Mỗi cặp chỉ tính ở một hàng, theo thứ tự tạm giữ → số liệu → gần trùng hoặc gần pilot → đọc nhãn. Những cờ khác của cùng ID vẫn nằm trong tệp review.jsonl và trong Excel.

| Việc cần rà trước | Cũ | Codex mới | Gemini mới | Tổng cặp |
|---|---:|---:|---:|---:|
| Tạm giữ | 0 | 0 | 306 | 306 |
| Đối chiếu số liệu | 17 | 55 | 2.168 | 2.240 |
| So gần trùng hoặc gần pilot | 0 | 1.690 | 2.344 | 4.034 |
| Đọc nhãn chưa có cờ | 4.412 | 3.576 | 432 | 8.420 |
| **Tổng** | **4.429** | **5.321** | **5.250** | **15.000** |

Tệp pending_review.jsonl chứa nội dung 14.694 cặp để rà nội bộ, bao gồm cả cặp đang có cờ số hoặc tương đồng. Tệp hold_ids.jsonl chỉ lưu tham chiếu và cờ cho 306 cặp còn lại. Muốn đối chiếu nguồn, dùng parent_file và group_id. Riêng dp25-e5-both-v1 lưu hai dòng có hậu tố -vi và -en. Giữ nguyên nguồn, giấy phép, bản dịch và phiếu nhận xét trước đây. Chưa duyệt cặp nào trong đợt rà này.

## Độ phủ trước khi xét cờ

| Miền | 10–63 | 64–127 | 128–255 | 256–640 | Viết lại | Hỏi lại | Cặp |
|---|---:|---:|---:|---:|---:|---:|---:|
| General | 1.125 | 1.125 | 938 | 562 | 2.626 | 1.124 | 3.750 |
| Software Engineering | 1.125 | 1.125 | 937 | 563 | 2.605 | 1.145 | 3.750 |
| Cybersecurity | 1.125 | 1.125 | 938 | 562 | 2.626 | 1.124 | 3.750 |
| Machine Learning | 1.125 | 1.125 | 937 | 563 | 2.626 | 1.124 | 3.750 |
| **Tổng** | **4.500** | **4.500** | **3.750** | **2.250** | **10.483** | **4.517** | **15.000** |

Hai ngôn ngữ của từng cặp đều ở đúng khoảng. Độ dài đã đo là 14–532 token VI và 10–442 token EN. Dùng tokenizer Qwen2.5-1.5B-Instruct cục bộ và system của E00 với chat template thật. Các cực đại riêng là 594 token đầu vào, 256 token nhãn kèm kết thúc, 841 token tổng. Giới hạn là 768, 256 và 1.024. Không cắt chuỗi. Việc vừa ngân sách chưa bảo đảm an toàn về ký hiệu điều khiển chat.

## Dò trùng và rủi ro

- Đã đối chiếu SHA-256 của hai manifest, năm tệp do Gemini khai báo, các tệp đầu vào lô A và nguồn cha. Chỉ đọc JSONL và metadata, không chạy mã của Gemini. Đã kiểm ID, nguồn, câu hỏi, hành động, bản dịch cùng khoảng và trạng thái chưa duyệt. Lượt đầu dừng khi phát hiện token điều khiển. Lượt tiếp theo cho phép đo ngoại tuyến và tạm giữ ID đó.
- Trong 30.000 mẫu có 0 prompt và 0 nhãn lặp toàn văn sau chuẩn hóa. So mọi cặp ID khác nhau theo cả bốn tổ hợp VI/EN. E5 phát hiện 34.347 quan hệ cosine từ 0,97, liên quan đến **6.082 cặp**. Trong đó 1.733 cặp thuộc Codex và 4.349 cặp thuộc Gemini, tức 82,8% của 5.250 cặp Gemini. Lô B dùng lại 120 họ tình huống và 28 mã khung trong mỗi miền. Đây là lý do cần kiểm tra tính đa dạng trước khi chọn dữ liệu.
- Không có quan hệ giữa hai lô vượt ngưỡng. Cosine lớn nhất giữa phần B và phần còn lại là 0,93985. Jaccard trên trigram ký tự từ 0,85 có 1.608 quan hệ liên quan đến 1.106 cặp. Các quan hệ gần trùng tạo 662 thành phần liên thông có nhiều ID, lớn nhất 576 ID. Hai đầu một chuỗi liên thông có thể khác nghĩa. Không tự động loại cả cụm.
- Đã so riêng 24 đầu vào E00 và E01 pilot theo ngưỡng 0,885 của E5 và 0,40 của Jaccard. Có 490 ID lô B bị gắn cờ, trong đó 393 ID cũng gần một cặp khác. Không có đối chiếu với test, OOD hoặc MBPP. Tổng 2.378 cặp có ít nhất một cờ số trước khi xếp mức ưu tiên, gồm 488 cặp có chênh lệch số nhiều chữ số giữa hai ngôn ngữ. Cờ là chỉ dấu cần đọc lại.
- E5 chạy FP32 trên RTX 5050 Laptop, batch 24, peak allocated 797,81 MiB. Đầu vào dài nhất 512 token gồm tiền tố. Không lưu vector hay lập index. Revision, hash, seed, phiên bản thư viện và kết quả chi tiết có trong manifest.

## Tái lập và giới hạn sử dụng

Dùng .venv-phase02 và bản sao dự án có đủ hai thư mục bàn giao và dữ liệu cha. Các lệnh ghi tệp mới, cần thư mục đầu ra riêng chưa có kết quả. Bảo toàn mọi bản đã có nhận xét.

```powershell
$env:PYTHONPATH = 'src'
$env:HF_HUB_OFFLINE = '1'
$env:PYTORCH_CUDA_ALLOC_CONF = 'roundup_power2_divisions:4'
$python = '.venv-phase02/Scripts/python.exe'
& $python -m scripts.data.scan_long_both e5
& $python -m scripts.data.scan_long_both lexical
& $python -m scripts.data.scan_long_both qwen
& $python -m scripts.data.review_long_both
& $python -m scripts.data.pack_long_both workbook
& $python -m scripts.data.pack_long_both package
& $python -m pytest -q tests/unit tests/integration/test_e01.py
```

80 kiểm thử CPU và tích hợp được chọn đã qua. Đã đối chiếu các liên kết và nội dung Excel với JSONL. Chưa sửa nhãn, chưa chia train hoặc validation, chưa huấn luyện, chưa nghiệm thu M2. Số liệu này chỉ đo tình trạng dữ liệu, chưa đo cải thiện của model.
