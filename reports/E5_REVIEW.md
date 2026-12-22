# Rà trùng E5 và phân công đối chiếu song ngữ

**DP-010–012 · 21/12/2026 · Đã tổng hợp hai phần A và B. Chờ con người duyệt nhãn và quyền sử dụng.**

## Kết quả tổng hợp dp25-e5-both-v1

[Excel đối chiếu](../data/processed/dp25-e5-both-v1/review.xlsx) · [ZIP nội bộ](../data/processed/dp25-e5-both-v1.zip) · [Dữ liệu đại diện](../data/processed/dp25-e5-both-v1/candidate.jsonl) · [Manifest](../data/metadata/dp25-e5-both-v1/manifest.json).

Mở trang **Cần rà** trong Excel. Mỗi hàng ghi ID, bên thực hiện, đánh giá lúc bàn giao, kết quả kiểm chéo, nhận xét và đề xuất sửa nếu có. Cột I để người duyệt ghi chú. Hai trang DP25 và Partner dùng để đối chiếu các cặp gần nghĩa. Các ID cách ly không có văn bản đầu vào.

Đã nhận 5.050 ID từ mỗi bên. Đối chiếu SHA-256 của bảng phân công, dữ liệu giao, kết quả và mã kiểm tra với [báo cáo Gemini Neon](../data/interim/e5_review/v1/gemini_neon/summary.md). Chỉ đọc tệp dữ liệu, không chạy script bên nhận bàn giao. Không thiếu hay giao ID. Kết quả Codex được tái dựng và khớp. Cả hai bên đều giữ human_verified=false. Có 9.958 cặp kiểm bằng quy tắc, 137 cặp được hai bên ghi nhận đã đọc bằng AI và 5 ID cách ly. Đây là kiểm tra nội bộ.

| Kỳ kiểm | Chưa phát hiện lỗi nội dung | Cần rà | Cách ly |
|---|---:|---:|---:|
| A · Codex bàn giao | 5.011 | 37 | 2 |
| B · Gemini Neon bàn giao | 4.994 | 53 | 3 |
| Cộng hai tệp gốc | 10.005 | 90 | 5 |
| Sau kiểm chéo | 9.987 | 108 | 5 |

Kết quả gốc được giữ ở qa_received, còn qa ghi kết quả sau kiểm chéo. Quy tắc mạo từ tiếng Anh ban đầu của A chỉ kiểm thời lượng. Mở rộng cho số từ bắt đầu bằng âm nguyên âm trong khoảng 80–89 đã phát hiện thêm 17 cặp ở A. Kiểm giới hạn đích Qwen bổ sung một cảnh báo cho EXT-M-00025 ở B. Không sửa các tệp bàn giao. Trong 108 cặp cần rà có 76 cặp dp25-v1 và 32 cặp partner. Tệp [article_fixes.jsonl](../data/processed/dp25-e5-both-v1/article_fixes.jsonl) đề xuất sửa đích tiếng Anh của 76 cặp và cả đầu vào của 27 cặp trong số đó. Chưa áp dụng đề xuất. Khi thay đầu vào cần quét E5 lại trên bản dẫn xuất mới.

### Phiếu duyệt nhãn của tập đại diện

Mở [phiếu chấm nội dung](../evaluation/human_evaluation/Phieu_duyet_nhan_dp25-e5-both-v1.xlsx). Phiếu chỉ gồm 5.828 cặp đại diện. Đã đối chiếu danh sách ID với 108 cặp cần rà và 5 ID cách ly, không có ID chung. Cả 76 đề xuất sửa ngữ pháp nằm trong 108 cặp đã tách.

Chọn trang Chấm thử. Mỗi hàng thuộc một tổ hợp miền, hành động và độ khó. Đợt thử 24 cặp gồm 23 khung câu, chọn với seed 42. Một số tổ hợp dùng chung khung nên cho phép lặp khung khi không có lựa chọn khác. Mở trang Còn lại để chấm tiếp 5.804 cặp. Không suy rộng kết quả 24 cặp cho toàn bộ. Cột F và I ghi quyết định riêng từng ngôn ngữ. Cột J ghi mức tương đương hai bản. Cột K–N dành cho lý do, mã người chấm và đề xuất sửa. Phiếu để trống khi tạo, không thay đổi human_verified hoặc quyền huấn luyện.

[Script tạo phiếu](../scripts/data/label_review.py) kiểm hash manifest, đối chiếu lại ID, yêu cầu và đích sau khi ghi. Đã xác minh 24 tổ hợp, 11.656 mẫu, sáu danh sách chọn, CRC và các ô quyết định trống. Mã SHA-256 bản trắng là `63024ba76cd5aea0654c602ecffef3e888286688ce34409c736a4207eba75bbe`. Không ghi đè phiếu đã chấm.

### Phân bố tập đại diện

| Miền | Cặp viết lại | Cặp hỏi lại | Tổng cặp | Số dòng VI + EN |
|---|---:|---:|---:|---:|
| General | 1.419 | 650 | 2.069 | 4.138 |
| Cybersecurity | 877 | 551 | 1.428 | 2.856 |
| Software Engineering | 717 | 337 | 1.054 | 2.108 |
| Machine Learning | 908 | 369 | 1.277 | 2.554 |
| **Tổng** | **3.921** | **1.907** | **5.828** | **11.656** |

Trong 10.000 cặp gốc có 5.828 đại diện, 2.818 gần đại diện, 1.275 gần pilot, 4 khác hành động và 75 cần sửa. Còn một cặp cần sửa mạo từ đã nằm trong nhóm gần pilot. Phân loại nội dung và sàng lọc trùng là hai phép kiểm riêng. Giữ riêng toàn bộ 100 cặp partner. So với bản sơ bộ, 55 cặp rời danh sách đại diện và 8 cặp khác được chọn thay khi tính lại các quan hệ gần nhau. Không xóa dòng nguồn nào.

Đầu vào E5 và hash đồ thị không đổi, dùng lại kết quả quét chung 20.190 đầu vào. Không còn ID chờ bàn giao. Chưa đủ điều kiện nghiệm thu M2. Phân bố miền vẫn lệch và các khung cùng chủ đề liên kết thành một thành phần. Cần tập đánh giá độc lập để tránh rò rỉ. Không chia train và validation, không chạy huấn luyện hoặc mở test, OOD, MBPP.

### Kiểm chứng bản tổng hợp

- Đọc lại toàn bộ Excel, đối chiếu 10.100 ID và 113 dòng cần chú ý. Không có công thức trong phiếu. Các chuỗi do bên khác cung cấp được ghi dưới dạng văn bản.
- Đã kiểm schema, hai ngôn ngữ, nội dung khớp cha, trạng thái chưa duyệt và không có liên kết vượt ngưỡng sàng lọc giữa các đại diện. Đối chiếu CRC của ZIP và SHA-256 của từng tệp theo manifest. ZIP ban đầu có SHA-256 `158afbb76ea22dbd28c1a882b4776591b2cf637e7b1338d2abfb69aa78a983e1`.
- Ruff và 60 kiểm thử đạt trong tests/unit và tests/integration/test_e01.py. Bản tổng hợp do scripts.data.assemble_e5 --combined tạo ra, từ chối ghi đè khi chạy lại tại cùng đích.

## Lịch sử bản sơ bộ dp25-e5-preview-v1

Các số liệu bên dưới ghi trạng thái trước khi Gemini Neon bàn giao. Dùng phần tổng hợp ở đầu báo cáo cho đợt rà hiện tại.

Mở [Excel đối chiếu](../data/processed/dp25-e5-preview-v1/review.xlsx), [ZIP nội bộ](../data/processed/dp25-e5-preview-v1.zip), [manifest](../data/metadata/dp25-e5-preview-v1/manifest.json) hoặc [phần việc cho Gemini Neon](../planning/GEMINI_NEON_E5.md). Tệp dữ liệu và phiếu Excel nằm cục bộ, Git chỉ giữ bằng chứng và công cụ.

## Phân công

Thư mục chung là `D:\qwenforprompting\data\interim\e5_review\v1\`. [Bảng chia và checksum](../data/metadata/dp25-e5-preview-v1/assignment.json) chốt 10.100 ID, mỗi ID có hai ngôn ngữ.

| Phần | Đầu vào chỉ đọc trong shared | Nơi ghi | dp25-v1 | Bổ sung | Viết lại | Hỏi lại |
|---|---|---|---:|---:|---:|---:|
| A · Codex | codex.jsonl | codex/ | 5.000 | 50 | 3.534 | 1.516 |
| B · Gemini Neon | gemini_neon.jsonl | gemini_neon/ | 5.000 | 50 | 3.534 | 1.516 |

A nhận họ chủ đề số lẻ, B nhận họ số chẵn. Mỗi bên có đủ 10 ý định của từng họ và 1.250 cặp mỗi miền từ dp25-v1. Với partner, A nhận ID lẻ của cybersecurity và software_engineering, ID chẵn của hai miền còn lại. B nhận phần còn lại. Đây là phân công kiểm tra. Các nhóm không đại diện cho cách chia train và validation.

Mỗi bên xuất checks.jsonl và summary.md. Tổng hợp chỉ đọc tệp dữ liệu đã kiểm tra, không chạy script do bên kia tạo. Nửa A đã kiểm đủ 5.050 ID. Có 4.982 cặp kiểm bằng quy tắc, 66 cặp được Codex đọc đối chiếu cả hai ngôn ngữ và 2 ID cách ly. [Ghi chú](../configs/datasets/e5_codex_notes.tsv) bao gồm 48 cặp partner được phép xem và 18 cặp dp25-v1. Trong phần A, 5.011 cặp chưa thấy lỗi theo phạm vi kiểm, 37 cặp cần rà lại và 2 ID giữ riêng. Chưa có dấu xác nhận của con người. Trong bản này, B có 5.050 ID pending, gồm 2.931 cặp có mặt trong danh sách đại diện.

## Nguồn và dấu hiệu cần kiểm tra

Giữ nguyên [dp25-v1](DATA_EXPANSION.md), p2-rc1, toàn bộ raw và các phiếu trước. Dữ liệu bổ sung là 4 tệp *-01.jsonl từ agent tự khai Antigravity trong `data/interim/partner_inbox/v1/`, mỗi miền 25 cặp. Không có revision model được xác nhận. Dùng hash tệp và ID dòng để truy vết. Chỉ rà nội bộ. Không gộp nhãn partner vào bản đại diện.

Lệnh check_partner cũ dừng ở dòng 2 của cybersecurity. Quét riêng từng ID phát hiện 25 cặp khác chuỗi số, 1 cặp chứa dấu ngoặc của JSON và 5 cặp bị cờ thông tin riêng hoặc phạm vi marketing. Các cờ này có thể là dương tính giả. Chẳng hạn thay dấu gạch trong khoảng thời gian, viết số bằng chữ hoặc thêm số thứ tự có thể làm sai lệch phép đếm. Cách ly 5 cặp trước khi cấp nội dung hoặc mã hóa. Quét 95 cặp còn lại ở cấp đầu vào. Theo chat template Qwen đã khóa, 11/190 đích vượt 256 token, thuộc 8 cặp. Không cắt văn bản. Cần giải quyết cờ trước khi xem xét tiếp nhận.

## Phép đo

Lượt chuẩn bị dữ liệu cho RQ2, không đo hiệu quả model. [Bằng chứng chạy](../data/metadata/dp25-e5-preview-v1/scan.json) ghi hash mã, dữ liệu, lock, phần cứng, model, phiên bản thư viện và thời điểm. Từ 14 giờ 27 phút 29 giây đến 14 giờ 28 phút 09 giây UTC+7, mất 39,44 giây cho lượt cuối. Windows, Python 3.11.15, RTX 5050 Laptop GPU, driver 621.47, torch 2.8.0+cu128, Transformers 4.57.6, FP32, seed 42, batch 128. Không adapter, corpus RAG, index, huấn luyện, executor hoặc đánh giá downstream.

1. Đối chiếu SHA-256. Dùng multilingual-e5-small revision 614241f622f53c4eeff9890bdc4f31cfecc418b3 cục bộ với tiền tố query cho cả hai phía, trung bình token có mask, chuẩn hóa L2. Dài nhất 355 token E5, không cắt. Chỉ mã hóa đầu vào. Không lưu vector.
2. So 20.190 đầu vào trong 10.095 cặp, cộng 8 câu development E00 và 16 câu pilot E01 chỉ làm tham chiếu. Không thấy hai đầu vào giống hệt sau chuẩn hóa. Không mở test, OOD hoặc MBPP. Không có kết luận về các tập kín.
3. So tất cả 4 tổ hợp VI–VI, VI–EN, EN–VI, EN–EN giữa hai ID, kể cả cùng chủ đề. Không coi chính bản dịch cùng ID là trùng. Ghi cosine lớn nhất và 4 điểm trong edges.jsonl. Kiểm thêm Jaccard trên tập bộ ba ký tự chuẩn hóa bằng phép lọc tiền tố rồi tính giao chính xác. Mỗi liên kết chỉ tính một lần.
4. Ngưỡng thử nghiệm sàng lọc nội bộ là cosine từ 0,97 **hoặc** Jaccard từ 0,85. Với pilot, dùng mốc rà rộng 0,885 và Jaccard 0,40 theo quy tắc Phase 2. Mốc 0,885 bao gồm biên 0,015 dưới 0,90. Đây là điểm ưu tiên kiểm tra, chưa được hiệu chuẩn bởi người chấm độc lập. Mốc 0,90 cũ vẫn có 122 cặp dp25-v1. Phạm vi và đơn vị đếm khác số 8.254 dòng trước đây.
5. Tìm thấy 39.605 liên kết vượt ngưỡng E5, 7.410 vượt ngưỡng từ vựng, tổng hợp nhất 40.717, trong đó 20.480 nối A với B. Có 40.715 liên kết dùng cùng khung. Hai liên kết còn lại có cùng chủ đề nhưng khác hành động, giữ riêng cả 4 ID. Không có liên kết vượt hai tiêu chí sàng lọc theo quy tắc hợp giữa partner và dp25-v1. Điểm thấp không chứng minh khác ý định.
6. Có 1.287 ID cần rà gần pilot, gồm 1.278 từ dp25-v1 và 9 từ partner. Trong nhóm dp25-v1 có 3 ID đồng thời thuộc nhóm khác hành động. Mỗi ID chỉ xuất hiện một lần trong bảng dưới theo thứ tự ưu tiên khác hành động, gần pilot, cảnh báo nội dung, đại diện hoặc gần đại diện.
7. Chọn tạm các ID ít liên kết trước, sau đó ưu tiên cosine của bản dịch cao hơn và sắp ID. Khi chọn một ID, đưa các hàng xóm trực tiếp ra danh sách đối chiếu với ID được chọn. Kiểm không có hai đại diện nào thỏa điều kiện gắn cờ lẫn nhau. Không tự xem cả cụm liên thông là một ý định, không xóa bất kỳ dòng gốc nào.

## Bản đại diện từ dp25-v1

| Miền | Cặp ưu tiên | Gần đại diện | Gần pilot | Khác hành động | Cần sửa |
|---|---:|---:|---:|---:|---:|
| General | 2.082 | 329 | 87 | 0 | 2 |
| Cybersecurity | 1.437 | 739 | 317 | 4 | 3 |
| Software Engineering | 1.062 | 987 | 448 | 0 | 3 |
| Machine Learning | 1.294 | 778 | 423 | 0 | 5 |
| **Tổng** | **5.875** | **2.833** | **1.275** | **4** | **13** |

Trong [thư mục kết quả](../data/processed/dp25-e5-preview-v1/), candidate.jsonl giữ 11.750 dòng optimized_prompt nguyên vẹn, mỗi ID có VI và EN. Có 986 chủ đề và 107 khung. review.jsonl lưu trạng thái toàn bộ 10.100 ID. Cột QA tách khỏi trạng thái gần nghĩa. Không dùng tự động để SFT, làm ví dụ, đánh giá hoặc công bố. Số lượng các miền đã lệch sau sàng lọc, đặc biệt Software Engineering. Cần bổ sung ý định mới thay vì lặp lại các khung để đạt số lượng.

Đồ thị gần nhau có 5.115 thành phần trên bộ 10.000 cặp, lớn nhất 222 cặp. Khi nối thêm tất cả quan hệ cùng họ chủ đề hoặc cùng khung, toàn bộ nối thành **một thành phần**. Chia ngẫu nhiên hoặc dùng nửa B làm validation sẽ để lọt khung giữa hai tập. Cần thiết kế tập đối chứng độc lập và xác minh lại trước khi chia. Chưa phát hành benchmark hay chuyển sang Phase 4.

## Lỗi và xác minh

Lần đầu thiếu 24 chuỗi tham chiếu trong bước so sánh, kiểm kích thước dừng trước xuất kết quả. Lần tiếp theo đã tính được điểm nhưng bộ đếm nhầm 24 tham chiếu thành bản trùng. Đã sửa bộ đếm, kiểm độc lập 20.190 chuỗi khác nhau và chạy lại. Hai tệp scores.jsonl và edges.jsonl trùng SHA-256 giữa hai lượt hoàn thành. Dùng kết quả codex/global, bỏ qua precheck_superseded. Ruff đạt, 57 kiểm thử đạt trong tests/unit và tests/integration/test_e01.py. Đã đọc lại Excel, so ID và đầu vào, kiểm 11.750 dòng theo schema, truy vết và kiểm hash cùng CRC của ZIP.

Để tái lập trên bản sao có đủ hai phần và thư mục đích trống, chạy tại gốc bằng PowerShell. Lệnh tổng hợp chỉ tạo bản mới nếu đủ hai tệp hợp lệ. Quyết định người duyệt ở các bản Excel trước phải được bảo toàn riêng.

```powershell
$env:PYTHONPATH='src'
$env:PYTHONUTF8='1'
$env:HF_HUB_OFFLINE='1'
$python='.venv-phase02/Scripts/python.exe'
& $python -m scripts.data.qa_e5 gemini_neon
if ($LASTEXITCODE -eq 0) { & $python -m scripts.data.assemble_e5 --combined }
```

Khi tái dựng trong bản sao làm việc có thư mục đích trống, dùng lần lượt scripts.data.assign_e5, scripts.data.screen_e5, scripts.data.qa_e5 write_a, scripts.data.assemble_e5. Không chạy đè bộ đã lưu. ZIP nội bộ ban đầu có SHA-256 `4793bdcb044e6e6de4eab66aa86994da3081b7a651890ba1fc11ae8c10e4068a`.
