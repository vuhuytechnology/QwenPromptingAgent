# Phase 2 · Dữ liệu song ngữ chờ duyệt

20/12/2026 · UTC+7 · DP-010–012 · [PDF, trang 16–18](DomainPrompt_Bao_cao_cac_giai_doan.pdf) · [Manifest](../data/metadata/p2-rc1/manifest.json) · [Sổ quyền](../data/DATA_LICENSES.md)

**Bản p2-rc1 có 88 mẫu do AI soạn, thuộc 44 nhóm ý định.** Đã kiểm schema, lineage và checksum, chạy lại phép dò trùng trên CPU. Chưa có người xác nhận nhãn, quyền, PII và các cặp nghi trùng. M2 đang chờ duyệt. Chưa tạo SFT, huấn luyện, lập index, dùng test đánh giá Qwen hay triển khai Phase 3.

## Cách review

Mở `reports/Phase02_Review_p2-rc1.xlsx` trên máy. Phiếu có 6 trang, lưu riêng ngoài Git. Dùng ô màu vàng để ghi quyết định, lý do và mã người duyệt. Giữ một bản riêng của người chấm, không điền thông tin cá nhân. Đối chiếu mã tại B8 với [SHA-256](../data/metadata/p2-rc1/SHA256SUMS).

1. **So cặp** có 12 ca Việt–Anh trên train, trộn bằng seed 42. So mục đích và ràng buộc trước khi xem nhãn hay điểm. Kết quả dùng để hiệu chuẩn sau này. Cần thêm ca độc lập để đánh giá độ tin cậy.
2. **Nhãn** có 64 dòng train và 8 validation. Đọc theo cặp. Đánh dấu mất số, phủ định, đổi ngôn ngữ, thêm yêu cầu, trả lời hộ, hỏi thừa và PII. Ví dụ, khi người dùng muốn đổi giờ khởi hành nhưng chưa nêu ngày và hai thành phố, cần hỏi thông tin thiếu trước khi quy đổi. Mã nhóm P2G02 cho phép tìm cả hai ngôn ngữ.
3. **Nguồn** ghi quyết định về phạm vi nội bộ cho nguồn dự án và phương án cách ly năm kho ngoài.
4. **Gần nhau** có 55 cặp sau khi hợp nhất hàng chờ theo ngưỡng và hàng xóm gần nhất ở split khác của mỗi nhóm. Tra cả hai ngôn ngữ ở trang Nhãn. Dòng chỉ có mã cần chuyển người chấm độc lập trong vùng kín. Không đưa nội dung test, OOD hoặc MBPP vào phiên phát triển.
5. **Nghiệm thu** ghi quyết định DP-010, DP-011 và DP-012 sau khi có kết quả phần kín. Không có cơ chế tự cấp quyền từ phiếu. Mọi thay đổi tạo bản mới và ghi lý do. Nếu phát hiện trùng, ưu tiên bảo toàn phần kín và loại cả họ liên quan khỏi tập phát triển.

## DP-010 · Nguồn và lý do loại

So khớp 17/17 SHA-256 trước và sau khi dựng bản ứng viên. [Hồ sơ upstream](../data/DATASET_REGISTRY.md) và [manifest gốc](../data/metadata/SHA256SUMS) giữ revision, card, đường dẫn và byte. Năm nguồn đóng góp **0** nhãn. Số hàng dưới đây tính theo split gốc.

| Nguồn | Hàng | Xử lý |
|---|---:|---|
| Prompt Refinement | 1.561 | Card có số 4.349 khác số dòng CSV logic. Đầu vào chưa rõ nguồn gốc. Đánh dấu 71 trường hợp nghi PII hoặc URL và 30 trường hợp nghi marketing theo thứ tự lọc. Chỉ đối chiếu 1.460 đầu vào còn lại. Không dùng output. |
| Vietnamese Alpaca | 50.006 | Thiếu license. Chỉ kiểm toàn vẹn và metadata. |
| Python Code Instructions | 18.612 | Thiếu license. Chỉ kiểm toàn vẹn và metadata. |
| OpenOrca-Viet | 121.178 | Chờ quyền vi-FLAN và điều kiện teacher. Không dùng instruction hay response. |
| MBPP | 974 full, 427 sanitized | 974 task_id phân biệt. Chỉ đọc cột task_id và text hoặc prompt để dò trùng. Giữ nguyên split, không chạy mã hoặc đọc lời giải để tạo nhãn. |

Codex soạn trực tiếp các tình huống giả lập theo [quy tắc phiên bản 1](../docs/08_dataset_strategy.md), không gọi dịch vụ teacher bổ sung. Không có chi phí phiên đo riêng. Chỉ dẫn và bốn tệp nguồn nội bộ đã có hash. Tên riêng trong ví dụ phân ca là giả lập. Không có mẫu nội bộ nào bị bộ lọc định danh phổ biến, URL, khóa và ký tự ẩn đánh dấu. Bộ lọc không xác nhận được mọi loại dữ liệu cá nhân. Cần người rà nội dung và phê duyệt phạm vi. `LicenseRef-InternalReviewOnly` là ký hiệu phạm vi nội bộ chờ duyệt.

## DP-011 · Gán nhãn và chia nhóm

Chọn cỡ pilot nhỏ để rà từng cặp. Tách OOD từ khâu soạn. Cố định phân công theo nhóm, không lấy ngẫu nhiên từng dòng. Miền chung, an ninh phòng thủ, kỹ thuật phần mềm và học máy đều có 8 nhóm train, 1 validation và 1 test. Cả hai bản dịch luôn cùng tập. Tỷ lệ trong miền là 80/10/10 theo 40 nhóm. Marketing chỉ có ở OOD.

| Tập | Nhóm | Mẫu | vi / en | Viết lại / hỏi rõ | Dễ / vừa / khó |
|---|---:|---:|---:|---:|---:|
| Train | 32 | 64 | 32 / 32 | 32 / 32 | 18 / 32 / 14 |
| Validation | 4 | 8 | 4 / 4 | 4 / 4 | 4 / 4 / 0 |
| Test | 4 | 8 | 4 / 4 | 4 / 4 | 2 / 6 / 0 |
| OOD | 4 | 8 | 4 / 4 | 4 / 4 | 2 / 4 / 2 |
| Tổng | 44 | 88 | 44 / 44 | 44 / 44 | 26 / 46 / 16 |

[Phân bố chi tiết](../data/metadata/p2-rc1/distribution.csv) ghi từng ô có n dương. Ô vắng có n bằng 0. Mỗi nhóm chỉ có một cặp dịch. Tác giả chung và đầu vào ngắn có thể làm kết quả quá lạc quan. Test và validation thiếu ca khó. Mỗi miền chỉ có một nhóm test. Chưa đủ cơ sở so hiệu quả theo miền, độ khó hoặc ngôn ngữ.

Nhãn viết lại giữ mục tiêu và ràng buộc. Nhãn hỏi có thông tin thiếu, câu hỏi và đích viết lại null. Tệp đánh giá lưu ý định, ràng buộc, hành động, tiêu chí và rubric v0. Tách ghi chú người chấm khỏi đầu vào. Các trường quality_score và reviewer chưa có giá trị, human_verified và cả hai cờ phê duyệt đều false. Không có adapter, corpus RAG, downstream hay điểm mô hình.

## DP-012 · Kiểm tra và khóa bản ứng viên

- 88/88 đầu vào chuẩn hóa đạt raw_prompt, 64/64 nhãn train đạt optimized_prompt và 24/24 ca đánh giá đạt evaluation_dataset. Dùng Draft 2020-12 có kiểm date-time. Từng ID nối với parent_id, group_id, dòng nguồn, split và SHA-256. Kiểm thêm số, phủ định, ngôn ngữ bằng quy tắc đơn giản. Những phép kiểm này không đánh giá đầy đủ ý nghĩa.
- Tokenizer Qwen revision `989aa798` cho tối đa 34 token đầu vào và 48 token bản đề xuất. Đếm riêng phần văn bản, chưa cộng chat template. Ngân sách E00 là 768 và 256. Không sinh câu trả lời.
- So chuỗi NFKC sau casefold và chuẩn hóa dấu câu, Jaccard trên bộ ba ký tự, cosine bằng [multilingual-e5-small](https://huggingface.co/intfloat/multilingual-e5-small/tree/614241f622f53c4eeff9890bdc4f31cfecc418b3) trên CPU FP32. Dùng tiền tố query hai phía, trung bình token có mask và chuẩn hóa L2. Vector chỉ nằm trong RAM. Không lập index.
- Không thấy ID nhóm giao nhau hoặc đầu vào trùng chính xác trong phạm vi so. Ngưỡng Jaccard 0,40, cosine 0,90 với biên dưới 0,015. Cặp từ 0,885 được xếp hàng xem lại. Đây là quy tắc sàng lọc ban đầu. Chỉ 7/32 cặp dịch train đạt cosine 0,90. Cần so thủ công cả cặp điểm thấp. Chưa thể kết luận đã loại hết trùng ngữ nghĩa.

| Đối chiếu | Cặp văn bản | Cosine cao nhất | Cặp nhóm cần rà |
|---|---:|---:|---:|
| Khác nhóm, cùng split | 2.056 | 0,903952 | 6 |
| Khác split nội bộ | 1.728 | 0,901692 | 2 |
| E00 development | 704 | 0,893779 | 2 |
| MBPP | 123.288 | 0,897300 | 8 |
| Prompt Refinement đã lọc | 128.480 | 0,879874 | 0 |

[Chi tiết dò trùng](../data/metadata/p2-rc1/leakage.json) gộp theo cặp nhóm, 18 trường hợp cần quyết định. Hai cặp khác split là P2M08–P2M09 và P2G01–P2G09. Tám cặp MBPP liên quan P2S07 hoặc P2S09. P2G01–E00-V1 và P2M08–E00-V4 cần đối chiếu mục tiêu, tránh dùng tương đồng chủ đề thay cho tương đồng ý định. Chưa tự loại hoặc xác nhận cặp nào chỉ bằng điểm.

Có 49 đầu vào Prompt Refinement vượt 512 token E5 trong lượt chính. [Quét bổ sung](tables/phase02_windows.json) dùng 187 cửa sổ dài tối đa 384 token nguồn, bước 320. Cả 16.456 phép so đều không bị cắt tiếp, cosine cao nhất 0,878923, không thêm cặp bị gắn cờ. Phạm vi dò không bao gồm ba kho đang cách ly, nội dung web hay mọi paraphrase có thể có.

## Tái kiểm cục bộ

Bản dựng `p2-rc1` lúc 10:44:28 UTC+7, dùng để chuẩn bị RQ1, RQ2, RQ5 và RQ9. Revision mã và cấu hình được ghim theo từng tệp trong manifest do kho chưa có commit. SHA-256 manifest là `b6b92c704e15682569408169d485edb9bb09ea8b5ae78b0aff9fb39af08b5ff8`.

Nguồn soạn nằm ở `data/interim/p2-rc1/`. Đầu ra trong `data/splits/{train,validation,test}/p2-rc1/` và `data/benchmarks/ood/p2-rc1/`. Mỗi tập có raw_prompt, lineage và một tệp nhãn JSONL. Thư mục riêng và checksum giúp phát hiện sửa đổi. Không có mã hóa hay ACL riêng. Giữ bản nội bộ ngoài Git và không chia sẻ thư mục kín. Máy khác cần bản sao được phép của nguồn và model đúng hash để tái tạo.

Môi trường riêng `.venv-phase02` dùng Python 3.11.15 trên Windows, [lock Phase 1](../requirements/phase01-win-py311.lock) và [lock bổ sung](../requirements/phase02-win-py311.lock). Lần cài offline thiếu URL torch trong cache. Đã dùng lại wheel cùng hash đã xác minh và giữ nguyên môi trường E00. Hai tệp E5 bổ sung lấy từ bản có sẵn tại máy, xác minh SHA-256 theo metadata Hub. 39 package tương thích. Từ gốc dự án chạy PowerShell như sau.

```powershell
$env:PYTHONPATH = "src"
$env:HF_HUB_OFFLINE = "1"
$env:TOKENIZERS_PARALLELISM = "false"
$env:PYTHONUTF8 = "1"
$python = ".\.venv-phase02\Scripts\python.exe"
& $python scripts/data/phase2.py verify
& $python scripts/data/phase2.py audit
& $python scripts/data/check_long_inputs.py
& $python -m pytest -q
uvx --offline ruff@0.17.0 check src/domainprompt/data scripts/data tests
```

[CLI](../scripts/data/phase2.py) chạy verify để kiểm hash, schema và tái dựng nội dung trong bộ nhớ. Audit tính lại E5 và đối chiếu báo cáo. Build và workbook chỉ tạo lần đầu, từ chối ghi đè. Lần chạy lại audit cho kết quả khớp. 16 kiểm thử đạt, gồm kiểm hồi quy E00, lỗi schema, PII, marketing, mất phủ định, trùng nhóm, bảo vệ phiếu và không lộ đề hay nhãn tập kín vào Excel.

**Điểm dừng.** Chờ quyết định độc lập cho quyền, chất lượng, ca sát ngưỡng và phần kín. Giữ ba task ở IN_PROGRESS đến khi có bằng chứng nghiệm thu tương ứng. Không tự mở Phase 3.
