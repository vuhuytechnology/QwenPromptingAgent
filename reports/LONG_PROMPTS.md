# DomainPrompt · Prompt dài và phức tạp

**DP-011 · long-v1-codex · 21/12/2026 · Nhãn AI chờ duyệt**

**Cập nhật ngày 21/12.** Đã nhận phần B. Xem [kết quả đối chiếu 15.000 cặp](LONG_REVIEW.md) để rà cả hai lô. Các số liệu dưới đây ghi nhận thời điểm bàn giao phần A.

Mục tiêu là bổ sung yêu cầu có nhiều dữ kiện, điều kiện phụ thuộc, nội dung cần giữ nguyên và quyết định còn thiếu. Mỗi cặp gồm một mẫu Việt và một mẫu Anh cùng tình huống. Một mẫu chứa prompt gốc và nhãn AI tương ứng.

[Excel rà nhãn](../data/interim/long_prompts/v1/codex/review.xlsx) · [Tệp nén nội bộ](../data/processed/long-v1-codex.zip) · [Manifest](../data/interim/long_prompts/v1/codex/manifest.json) · [Đề bài Gemini Neon](../planning/GEMINI_NEON_LONG.md)

## Kế hoạch 15.000 cặp

| Miền | Giữ từ bản trước | 10–63 mới | 64–127 mới | 128–255 mới | 256–640 mới | Cặp mới | Bên soạn |
|---|---:|---:|---:|---:|---:|---:|---|
| General | 1.125 | 0 | 1.125 | 938 | 562 | 2.625 | Codex |
| Software Engineering | 1.054 | 71 | 1.125 | 937 | 563 | 2.696 | Codex |
| Cybersecurity phòng thủ | 1.125 | 0 | 1.125 | 938 | 562 | 2.625 | Gemini Neon |
| Machine Learning | 1.125 | 0 | 1.125 | 937 | 563 | 2.625 | Gemini Neon |
| Tổng | 4.429 | 71 | 4.500 | 3.750 | 2.250 | 10.571 | |

Mục tiêu cuối là 30.000 mẫu, mỗi miền 3.750 VI và 3.750 EN. Bốn khoảng chiếm lần lượt 30%, 30%, 25% và 15% theo số token của prompt gốc. Đo riêng từng ngôn ngữ, cả hai phải cùng khoảng. Độ khó là nhãn soạn theo tác vụ, còn cần hiệu chỉnh bằng người chấm. Một câu hỏi thiếu đúng một dữ kiện có thể dễ dù đi kèm bảng lớn.

## Phần đã thực hiện

- Tạo riêng hai tệp General và Software Engineering gồm 5.321 cặp mới. Trong đó 5.250 cặp có từ 64 token trở lên ở cả hai bản. Phần còn lại bổ sung chỗ thiếu ở Software Engineering.
- Chọn 4.429 ID từ 5.828 cặp đại diện của dp25-e5-both-v1. Chỉ nhận trạng thái representative và QA clear, không lấy 108 cặp cần rà hoặc 5 cặp cách ly. Lấy xen kẽ theo khung trong từng miền và hành động với seed 42. Giữ nguyên nhãn, giấy phép, ID và revision ở nguồn. Tệp short_selection.jsonl chỉ tham chiếu, tra bản gốc bằng group_id kèm hậu tố -vi hoặc -en. Không thay đổi phiếu duyệt cũ.
- Tổng đã kiểm ở bước này là 9.750 cặp, tương đương 19.500 mẫu. Trong đó hai miền Codex đã có đủ 7.500 cặp tính cả phần giữ lại. Cần kiểm độc lập lô Gemini cùng các va chạm giữa hai bên trước khi kết luận về toàn bộ 30.000 mẫu.

## Kết quả kiểm cục bộ

| Chỉ số | Kết quả |
|---|---|
| Nhãn mới | 3.726 cặp rewrite và 1.595 cặp clarify |
| Tác vụ tự soạn | 180 nhóm tình huống, 286 mã khung, 4.167 cặp dùng dữ liệu có cấu trúc và 1.154 cặp về bàn giao hoặc Python |
| Độ khó dự kiến | 600 dễ, 2.640 vừa, 2.081 khó |
| Độ dài đã đo trên 19.500 mẫu | VI 14–531 token, EN 10–442 token. Không có mẫu vượt khoảng được giao |
| Qwen sau khi áp dụng chat template | Cao nhất theo từng chỉ số là 593 token đầu vào, 254 token nhãn có mốc kết thúc, 820 token tổng. Giới hạn tương ứng 768, 256, 1.024 |
| Trùng sau chuẩn hóa | 0 prompt lặp, 0 nhãn lặp toàn văn trong 19.500 mẫu |
| E5 | 1.733 trên 5.321 cặp mới có một cặp khác đạt cosine từ 0,97. General có 796, Software Engineering có 937 |
| So khớp ký tự | 1.232 quan hệ giữa 470 ID, toàn bộ đã có cờ E5 |
| Đối chiếu pilot | Không có ID vượt hai ngưỡng sàng lọc với 24 đầu vào E00 và E01 |
| Bộ nhớ E5 | Batch 24, FP32, peak allocated 789,81 MiB trên RTX 5050 Laptop. Đây là số liệu của encoder khi dò trùng |
| Kiểm thử | Ruff đạt trên các tệp thay đổi. 74 kiểm thử đạt với tests/unit và tests/integration/test_e01.py |

**Đọc kết quả.** Có 3.588 cặp mới chưa bị hai bộ lọc gắn cờ. 1.733 cặp còn lại cần đối chiếu, gồm 1.148 trong số 1.154 cặp hội thoại hoặc mã, 526 cặp bảng thuộc khoảng 256–640 token, 4 cặp bảng thuộc khoảng 128–255 và 55 cặp bảng thuộc khoảng 10–63. Cùng cấu trúc hoặc câu chữ có thể tạo điểm cao dù từng giá trị và quy tắc khác nhau. Giữ nguyên cờ cho người chấm. Không dùng số lượng để kết luận đã đủ độ đa dạng.

Trong Excel, mỗi ID có hai dòng. Lọc cột **Khoảng** theo extended hoặc long và cột **Hành động** theo rewrite hoặc clarify. Bấm ID màu xanh ở **Gần nhất** để đối chiếu trong cùng trang. Đọc từng cặp trước khi ghi nhận xét. Giữ bản gốc, lưu nhận xét ở bản riêng.

## Quy trình và giới hạn

1. Soạn tình huống tổng hợp song ngữ từ cùng dữ kiện. Các bài về lịch, kho, đổi phòng, mượn đồ, đi lại, phiếu khảo sát, hàng đợi, hiệu năng, kiểm thử, schema, trace và phiếu lỗi có nhiều cách trình bày. Bảng có thể bị đính chính phạm vi, mã hoặc giá trị. Bổ sung hội thoại bàn giao sự kiện, đoạn mã Python và yêu cầu kiểm thử. Mã chỉ là văn bản. Tất cả nhãn mới do AI soạn bằng quy tắc.
2. Kiểm hai bản có cùng số liệu, câu hỏi có một dấu hỏi ở cuối, nhãn viết lại giữ các số và đoạn mã, kiểm mẫu PII và loại nội dung ngoài phạm vi. Các kiểm tra này chưa chứng minh đúng ngữ nghĩa, độ tự nhiên hay tính đầy đủ. Đặc biệt cần đọc lại câu hỏi có nhắc mã, các trường hợp xung đột và các đính chính khi thay tên mã.
3. Sàng lọc ứng viên trước và sau chọn. Từ 8.228 cặp nháp v2, loại khỏi lượt chọn 152 cặp vượt 512 token theo E5. Tính cosine với intfloat/multilingual-e5-small, FP32, tiền tố query, không cắt chuỗi. So cả bốn hướng ngôn ngữ giữa hai ID khác nhau. So riêng với E00 và E01 pilot. Chọn tham lam ứng viên xa các cặp đã chọn theo từng miền, độ dài, hành động và kiểu trình bày, ưu tiên tránh va chạm pilot. Lượt chọn vẫn giữ đủ số lượng để rà. Không lưu vector hoặc index.
4. Tính Jaccard trên tập trigram ký tự sau chuẩn hóa cho các cặp đã chọn và các pilot. Dùng ngưỡng E5 0,97 hoặc Jaccard 0,85 giữa các cặp, 0,885 hoặc 0,40 đối với pilot. Cờ dùng để xác định thứ tự rà. Nhiều tình huống có chung khung, đặc biệt khi thay dữ liệu trong bảng và mã. Không suy ra số ý định độc lập từ số dòng. Trước khi chia tập cần nhóm bản dịch, paraphrase và các biến thể gần nhau rồi kiểm lại toàn bộ.
5. Kiểm ngân sách Qwen bằng system của E00 và chat template thực, kiểm ranh giới phần assistant và token kết thúc. Nhãn đích là prompt viết lại hoặc câu hỏi làm rõ. Không đo chất lượng model hay mức cải thiện bằng số liệu sàng lọc này.

## Tái lập cục bộ

Dùng Python 3.11 trong .venv-phase02, PYTHONPATH trỏ đến src, chế độ ngoại tuyến. Dùng thư mục đầu ra mới trong bản sao riêng, giữ nguyên bản đã bàn giao và mọi nhận xét của người duyệt. Mã từ chối ghi đè tệp đã có. Manifest lưu SHA-256 của nguồn, mã kiểm, cấu hình, môi trường và kết quả chính. Đối chiếu checksum của bản cha khi tái dựng. Gói nén chỉ có ID cho dữ liệu cũ, cần thư mục dp25-e5-both-v1 tại máy dự án.

```powershell
$env:PYTHONPATH = 'src'
$env:HF_HUB_OFFLINE = '1'
$env:PYTORCH_CUDA_ALLOC_CONF = 'roundup_power2_divisions:4'
$python = '.venv-phase02/Scripts/python.exe'
& $python -m scripts.data.make_long table --tag v2
& $python -m scripts.data.make_long text --tag v2
& $python -m scripts.data.select_long
& $python -m scripts.data.lexical_long
& $python -m scripts.data.check_long
& $python -m scripts.data.pack_long
```

Lượt nháp v1 có ít hội thoại tiếng Anh đủ độ dài. V2 tăng tình huống có điều kiện và dùng hai bản ghi cho các bảng ngắn. Lượt E5 batch 128 đã dừng do áp lực bộ nhớ hệ thống. Chạy lại với batch 24, giữ nguyên model và ngưỡng. Tệp summary.md là mô tả cục bộ đi kèm gói nén.

**Giới hạn sử dụng.** Chưa có phê duyệt nhãn, quyền huấn luyện hoặc đánh giá. Đây là lô nội bộ cho DP-011. Không đưa vào ví dụ, không chia train hoặc validation tự động. Chưa đọc test, OOD hay MBPP, chưa đổi p2-rc1.
