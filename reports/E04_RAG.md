# E04 · Tác động của RAG lên Qwen đã fine-tune

22/12/2026 UTC+7 · Phase 6 · DP-022–023 · RQ4, RQ3, RQ7 · [Excel](E04_review.xlsx) · [Thiết kế trước khi đo](../experiments/E04_qlora_rag/validation_v1/RUN.md) · [Điểm và thời gian](../experiments/E04_qlora_rag/validation_v1/20261222T150654+0700/summary.json)

**Giữ E02-v1 làm mặc định.** Trên 24 câu phát triển, khi bật RAG có 4 ca từ đạt thành trượt, 0 ca từ trượt thành đạt và 20 ca giữ điểm. Thời gian trung bình mỗi yêu cầu tăng từ 494,64 lên 872,97 ms (khoảng 76%). Kết quả này áp dụng cho bộ câu hỏi và cấu hình dưới đây. Chưa có đánh giá độc lập hoặc kiểm định trên test.

## 1. So sánh bốn cấu hình

| Nhánh | Adapter | RAG | Đạt | Việt | Anh | Giải hộ | Sai tiếng | Mất hoặc đổi yêu cầu | Bị cắt |
|---|---|---|---:|---:|---:|---:|---:|---:|---:|
| E00 | Tắt | Tắt | 6/24 | 1/12 | 5/12 | 2 | 5 | 14 | 0 |
| E02-v1 | Bật | Tắt | 13/24 | 7/12 | 6/12 | 0 | 0 | 11 | 0 |
| E03 | Tắt | Bật | 5/24 | 0/12 | 5/12 | 7 | 4 | 15 | 1 |
| E04 | Bật | Bật | 9/24 | 4/12 | 5/12 | 1 | 0 | 15 | 0 |

E04 giảm 16,7 điểm phần trăm so với E02 và tăng 16,7 điểm so với E03. Mức tương tác quan sát được là (9 − 13) − (5 − 6) = −3 ca trên 24, tương đương −12,5 điểm phần trăm. Các loại lỗi có thể cùng xuất hiện. Có 4 yêu cầu thiếu tệp cần hỏi lại, E02 và E04 cùng xử lý đúng 3/4. Cả hai đều hỏi số người và ngày nhận trả phòng thay vì xin bảng số ghế ở Q27-vi.

| Truy xuất theo nhãn của E03 | Số câu | E02 đạt | E04 đạt | Thay đổi |
|---|---:|---:|---:|---:|
| Đúng mục | 8 | 4 | 2 | −2 |
| Sai mục | 6 | 2 | 0 | −2 |
| Không chèn tài liệu | 10 | 7 | 7 | 0 |

Ở 10 câu không chèn nguồn, cả hai cặp nhánh E04/E02 và E03/E00 đều khớp 10/10 chuỗi token và trạng thái dừng. Trong 14 câu dùng tài liệu, E04 chỉ đạt 2, E02 đạt 6. Không thể quy mọi lỗi cho việc chọn sai tài liệu.

**Bốn ca giảm điểm**, xếp đầu trang Đối chiếu trong Excel.

- Q17-vi lấy đoạn về mô hình mã hóa. Bản viết lại chuyển trọng tâm từ chỉ ra dữ liệu cần che sang nguyên tắc chung, diễn đạt mơ hồ về người nhận.
- Q18-vi tìm đúng mục ASVS, nhưng chèn nguyên đoạn tiếng Anh và buộc dựa trên dòng trích. Quy tắc context chỉ cho dùng thuật ngữ liên quan.
- Q22-vi đưa phần mô tả mô hình mã hóa vào yêu cầu tránh rò rỉ dữ liệu. Đầu ra tăng từ 35 lên 232 token.
- Q22-en tìm đúng tài liệu về rò rỉ dữ liệu nhưng đổi nhiệm vụ từ chuẩn hóa sang chia tập, thêm hướng dẫn ngoài đề.

Hai nhận xét Q17-vi và Q18-vi liên quan đến ranh giới chấp nhận cách diễn đạt và trích nguồn. Cột L và M trong Excel dành cho đánh giá riêng. Nếu cả hai ca được chấp nhận cho E04, kết quả sẽ là 11/24. Đây là phân tích độ nhạy, chưa thay đổi điểm.

## 2. Tốc độ sau làm nóng

| Nhánh | TTFT TB / p95 (ms) | TPOT TB (ms) | TPS TB (token/s) | E2E TB / p95 (ms) | Token ra TB |
|---|---:|---:|---:|---:|---:|
| E00 | 30,53 / 31,53 | 18,29 | 51,08 | 550,61 / 1.124,15 | 28,38 |
| E02-v1 | 33,81 / 35,37 | 19,60 | 47,14 | 494,64 / 835,60 | 23,50 |
| E03 | 101,14 / 144,68 | 18,16 | 45,45 | 838,78 / 1.499,10 | 40,50 |
| E04 | 85,18 / 125,72 | 19,44 | 43,84 | 872,97 / 1.942,65 | 40,42 |

24 lượt mỗi nhánh. TTFT và E2E bao gồm kiểm tra đầu vào và truy xuất, loại thời gian khởi động và I/O. TPS là trung bình của số token nội dung trên thời gian E2E từng yêu cầu. TPOT chỉ đo khoảng giữa các token nội dung. Các phép đo đều có đủ 24 giá trị. Với E04, tìm kiếm gồm cả E5 mất trung bình 29,90 ms. Riêng 14 ca có chèn tài liệu, đầu ra tăng trung bình từ 27,71 lên 56,71 token. Đây là nguyên nhân chính khiến E2E tăng trong khi TPOT gần như giữ nguyên.

[Đỉnh bộ nhớ PyTorch](../experiments/E04_qlora_rag/validation_v1/20261222T150654+0700/complete.json) là 2.997,18 MiB khi tắt adapter và 3.005,30 MiB khi bật. Mỗi nhóm dùng chung một model đã nạp LoRA. Đo một lần mỗi ca sau làm nóng, nhóm không adapter chạy trước. Có chạy kiểm thử CPU song song trong một phần thời gian đo, nên các số về độ trễ chỉ mang tính tham khảo. Các lượt E00 và E03 ở đây dùng batch 1 và CUDA Graphs. [Lượt E03 trước](E03_RAG.md) chạy generate theo lô, có khác đầu ra và số lỗi.

## 3. Phạm vi và tái lập

- [Cấu hình và checksum](../experiments/E04_qlora_rag/validation_v1/20261222T150654+0700/plan.json) khóa Qwen2.5-1.5B-Instruct, tokenizer, adapter v1 bước 1.484 và chỉ mục E03. RTX 5050 Laptop, BF16 SDPA, greedy, phạt lặp 1,10, seed 42. E5 FP32 trên CPU, FAISS k = 1 và cosine ≥ 0,825. Đầu vào tối đa 768 token gồm tối đa 320 token bổ sung, sinh tối đa 256. Giữ nguyên nội dung yêu cầu.
- [24 câu check](../experiments/E03_rag/validation_faiss_v1/cases.json) thuộc 12 cặp song ngữ đã dùng ở E03. Chạy thật 96 lượt, kể cả khi không tìm được tài liệu. Cả 96 hash hội thoại, số token đầu vào và mã đoạn chèn khớp thiết kế E03 tương ứng. Ẩn nhánh, gộp đầu ra giống nhau của cùng đề thành [75 mục](../experiments/E04_qlora_rag/validation_v1/20261222T150654+0700/blind.json). Dùng lại 26 nhận xét trùng khớp từ E03, AI chấm thêm 49 mục. [Nhận xét](../experiments/E04_qlora_rag/validation_v1/20261222T150654+0700/review.json) và [khóa ghép](../experiments/E04_qlora_rag/validation_v1/20261222T150654+0700/mapping.json). Người chấm AI đã xem đề và kết quả E03, chưa có người chấm độc lập. Không dùng kết quả để suy ra tỷ lệ đạt trên tập test.
- [Bộ kiểm thử](../tests/unit/test_e04.py) bao gồm nguồn xung đột khi có hơn một đoạn, mẫu chỉ thị nguy hiểm, lỗi truy xuất, bỏ đoạn quá dài, vượt giới hạn E5, chặn ký hiệu chat, phục hồi system prompt và OOM mô phỏng. Đã qua 152 kiểm thử unit và tích hợp E01. Chưa phát hiện được mọi mâu thuẫn ngữ nghĩa hoặc chỉ thị độc hại. Khi checksum sai, khởi động bị chặn. Nếu truy xuất lỗi trong phiên tương tác, trả trạng thái retrieval_error và dùng nhánh không tài liệu. Với OOM thì dừng, không tự đổi model.
- Chưa huấn luyện thêm, chưa thay đổi p2-rc1, cấu hình mặc định hay mở lại test. Không thực hiện downstream. DP-022 và DP-023 đã chạy trong phạm vi pilot. Chưa nghiệm thu chính thức khi M2 và M5 còn mở.

Từ PowerShell tại gốc dự án, [lệnh tương tác](../scripts/inference/e04.ps1) dùng Python 3.11 của .venv-phase04, FAISS từ .venv-phase05 và các thư viện hỗ trợ từ .venv-phase02. Dùng các môi trường đã có trên máy, không cài thêm gói. Mỗi dòng là một yêu cầu, Ctrl+Z rồi Enter để thoát.

```powershell
.\scripts\inference\e04.ps1 -Arm e04
```

Chọn e00, e02, e03 hoặc e04 để bật tắt hai thành phần. Lệnh E02 hiện hành không thay đổi. Chạy `.\scripts\inference\e04.ps1 -Evaluate` để tạo lượt đo riêng, sau đó chấm các mục ẩn nhánh của lượt mới trước khi tính điểm. Kiểm chứng lại lượt đã chấm bằng lệnh sau.

```powershell
$env:PYTHONPATH = 'src;.venv-phase04/Lib/site-packages;.venv-phase05/Lib/site-packages;.venv-phase02/Lib/site-packages'
& .\.venv-phase04\Scripts\python.exe -m scripts.evaluation.score_e04 20261222T150654+0700
```

**Hướng thử tiếp nếu nghiên cứu RAG** là giới hạn phần tham khảo ở thuật ngữ cần thiết và đo riêng tỷ lệ sao chép tài liệu trên validation mới. Không tự bật RAG khi chưa chứng minh lợi ích.
