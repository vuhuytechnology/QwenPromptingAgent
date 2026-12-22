# DomainPrompt · Tổng hợp dữ liệu long-v2-combined

**DP-011 · 21/12/2026 · 15.000 cặp Việt–Anh · 30.000 mẫu chờ duyệt**

[Excel rà nhãn](../data/processed/long-v2-combined/review.xlsx) · [Thứ tự rà số liệu](../data/processed/long-v2-combined/number_review.csv) · [Gói nội bộ](../data/processed/long-v2-combined.zip) · [Cặp JSONL](../data/processed/long-v2-combined/candidate_pairs.jsonl) · [Manifest](../data/processed/long-v2-combined/manifest.json) · [Quyết định từng ID](../data/processed/long-v2-combined/decisions.jsonl)

Đã bù 3.239 cặp còn thiếu trong [long-v2-a](LONG_V2.md). Giữ 179 cặp mới của Gemini và bổ sung 3.060 cặp tổng hợp bằng quy tắc. Mỗi ID có hai bản ngữ, mỗi bản có yêu cầu gốc và nhãn AI đề xuất. Có 10.494 cặp viết lại và 4.506 cặp hỏi làm rõ.

**Cả 15.000 cặp đều chờ duyệt.** M2 còn mở. Chưa chia tập, huấn luyện hoặc đánh giá model. Giữ nguyên p2-rc1, các bản cha và quyết định đã ghi trong Excel. Không mở tập kín, không lưu vector hay lập index.

## Cách rà số liệu

Trong Excel, đọc hai dòng cùng ID. Cột D có cờ, E và F là yêu cầu gốc và nhãn, G dành cho nhận xét. Các cặp có cờ nằm đầu trang Cybersecurity và ML. CSV chỉ dẫn tới dòng VI và EN của bản Excel gốc. Nếu đổi thứ tự dòng, tìm bằng ID.

| Thứ tự | Cặp | Điểm cần kiểm tra |
|---|---:|---|
| 1 | 251 | Có chuỗi từ hai chữ số chỉ xuất hiện trong đầu vào của ít nhất một bản ngữ. Xem đó là dữ kiện cần giữ, giờ gửi, mã tham chiếu hay thông tin đã hủy. |
| 2 | 62 | Tập chữ số đơn lẻ thay đổi giữa đầu vào và nhãn. Kiểm tra số thứ tự, đơn vị và phạm vi. |
| 3 | 98 | Giữ tập giá trị nhưng thay đổi số lần nhắc. Đối chiếu xem cùng một số có chỉ nhiều đối tượng hay không. |
| 4 | 218 | Kiểm tra cách viết giữa hai bản ngữ, kể cả câu hỏi làm rõ. |
| **Tổng** | **629** | **292 Cybersecurity và 337 ML** |

Có 564 cặp từ A và 65 cặp mới từ Gemini. Một cặp chỉ tính ở nhóm ưu tiên cao nhất. Phép kiểm dùng chuỗi chữ số liên tiếp, có thể tách ngày, số thập phân hay mã. Cờ là tín hiệu để đọc lại. Vẫn phải rà nội dung, đơn vị, dấu so sánh và phủ định ở các dòng không có cờ.

## Phân bổ sau lọc

Đơn vị là cặp VI–EN. Khoảng token áp dụng cho từng prompt gốc, đo bằng tokenizer Qwen. Mỗi miền có 3.750 mẫu tiếng Việt và 3.750 mẫu tiếng Anh.

| Miền | 10–63 | 64–127 | 128–255 | 256–640 | Giữ từ A | Gemini mới | Codex bổ sung | Tổng |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| General | 1.125 | 1.125 | 938 | 562 | 3.750 | 0 | 0 | 3.750 |
| Software Engineering | 1.125 | 1.125 | 937 | 563 | 3.750 | 0 | 0 | 3.750 |
| Cybersecurity phòng thủ | 1.125 | 1.125 | 938 | 562 | 2.161 | 88 | 1.501 | 3.750 |
| Machine Learning | 1.125 | 1.125 | 937 | 563 | 2.100 | 91 | 1.559 | 3.750 |
| **Tổng** | **4.500** | **4.500** | **3.750** | **2.250** | **11.761** | **179** | **3.060** | **15.000** |

## Kiểm tra bàn giao và lý do loại

[Gemini Neon](../data/interim/long_prompts/v2/gemini_neon/summary.md) giao 100 cặp mỗi miền so với [mục tiêu có dự phòng](../planning/GEMINI_NEON_LONG_V2.md) là 2.250 mỗi miền. Đã kiểm kích thước và SHA-256 của cả 16 tệp khai báo. Tệp 2.024 quyết định sửa giữ nguyên mã băm, đã xử lý ở bản A nên không cộng lại. Không chạy mã đối tác.

| Nguồn | Đầu vào | Tạm giữ | Gần pilot | Gần cặp đã giữ | Dự phòng | Giữ |
|---|---:|---:|---:|---:|---:|---:|
| long-v2-a | 11.761 | 0 | 0 | 0 | 0 | 11.761 |
| Gemini mới | 200 | 14 | 7 | 0 | 0 | 179 |
| Codex bổ sung | 5.863 | 0 | 392 | 300 | 2.111 | 3.060 |
| **Tổng** | **17.824** | **14** | **399** | **300** | **2.111** | **15.000** |

Mỗi ID ngoài lô có một lý do chính. Trong 14 cặp tạm giữ, 12 khớp quy tắc phát hiện nội dung ngoài miền và 2 khớp mẫu thông tin cá nhân. Cần xem ngữ cảnh để xác nhận. Hai trong 14 cũng gần pilot, nên toàn bộ đầu vào có 401 ID gần pilot. 2.111 cặp dự phòng thuộc các nhóm đã đủ số lượng. Trang “Ngoài lô” liệt kê 2.824 ID cùng lý do.

## Kiểm tra độ đa dạng và giới hạn

- Dùng 80 bối cảnh mỗi miền, 16 chủ đề và 160 khung yêu cầu để sinh tình huống có bảng dữ liệu giả định, điều kiện và đính chính. Phần bổ sung được giữ có 1.278 họ, tối đa 4 cặp mỗi họ. Mỗi khung xuất hiện 5–37 lần. Mỗi tổ hợp họ và khung xuất hiện một lần. Cần rà các khung dùng chung và nhóm các biến thể cùng ý định trước khi chia tập. Không thể suy ra 3.060 ý định độc lập từ 3.060 ID.
- So bốn tổ hợp ngôn ngữ giữa các ID, lấy cosine E5 lớn nhất. Có 1.282 quan hệ đạt ngưỡng 0,97 trong đầu vào và 0 quan hệ đạt Jaccard trigram ký tự 0,85. Đối chiếu riêng 24 prompt pilot E00/E01 ở ngưỡng 0,885 và 0,40. Giữ A, ưu tiên Gemini đủ điều kiện, rồi ưu tiên các họ ít đại diện và ứng viên ít cạnh. Lọc tham lam phụ thuộc thứ tự.
- Sau chọn, không còn hai ID cùng giữ đạt ngưỡng gần trùng hay ID đạt ngưỡng pilot. Không trùng toàn văn prompt hoặc nhãn sau chuẩn hóa. Khi thay mỗi chuỗi số bằng một ký hiệu, số prompt trùng toàn văn trong từng ngôn ngữ vẫn là 0. Các phép đo này có thể bỏ sót diễn đạt lại cùng ý định, đặc biệt với bảng dài.
- Đo lại 30.000 mẫu bằng tokenizer Qwen2.5-1.5B-Instruct. Prompt gốc VI dài 14–556 token, EN dài 10–442 token. Các cực đại riêng của đầu vào chat, nhãn kèm token kết thúc và tổng lần lượt là 618/768, 256/256 và 871/1.024 token. Độ dài đã khớp từng ID, không cắt chuỗi. Chưa có kết quả về mức cải thiện của model.

## Bằng chứng và tái lập

- Manifest cha A `b786bcd5b04eb81a3fc0981ff1d839522568f564150211ea2156a93b60124ee9`. Manifest Gemini `31e76cd82e6675baae0ffb665f11c0bcc0c3c2f3eea786c057337cb92597e1f4`. SHA-256 của tệp cặp `f82bb827dd177129ad3937111f70f86496b4bbc9d051f96c0b175dfb5f3bc971`.
- Seed sinh dữ liệu 2242. E5 multilingual-e5-small revision `614241f622f53c4eeff9890bdc4f31cfecc418b3`, seed 42, batch 24, FP32, tối đa 512 token. RTX 5050 Laptop GPU, driver 621.47, đỉnh cấp phát PyTorch 805,81 MiB. Qwen tokenizer revision `989aa7980e4cf806f80c7fef2b1adb7bc71aa306`. Python 3.11.15, PyTorch 2.8.0+cu128, Transformers 4.57.6. Mã băm đầu vào, cấu hình và mã nguồn có trong manifest.
- Trong môi trường cục bộ ngoại tuyến, các module chạy theo thứ tự `scripts.data.complete_long`, `scripts.data.scan_complete` với từng đối số `e5`, `lexical`, `qwen`, rồi `scripts.data.release_complete` và `scripts.data.pack_complete` với `excel`, `numbers`, `package`. Dùng thư mục đầu ra mới nếu tái tạo. Gói ZIP dành cho rà nội bộ, cần bản nguồn và model cục bộ để chạy lại.
- Đã đối chiếu 30.000 dòng Excel với JSONL, 2.824 ID ngoài lô với sổ quyết định và 629 vị trí cờ số với CSV. Ruff kiểm tra bốn script và tệp test mới. 89 kiểm thử đạt với `python -m pytest -q tests/unit tests/integration/test_e01.py`. Chỉ kiểm tra mã và dữ liệu phát triển được phép.
