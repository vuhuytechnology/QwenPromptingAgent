# E03 · Thử nghiệm truy xuất Việt–Anh trên Qwen gốc

22/12/2026 UTC+7 · RQ3 và RQ7 · DP-019–021 · [Bảng đối chiếu](E03_review.xlsx) · [Phiếu đo](../experiments/E03_rag/validation_faiss_v1/RUN.md) · [Điểm từng ca](../experiments/E03_rag/validation_faiss_v1/20261222T145522+0700/summary.json)

**Giữ E02-v1 làm mặc định.** Trên 24 yêu cầu tự soạn, E03 đạt 5 ca, Qwen gốc đạt 6 ca. Chưa có bằng chứng RAG cải thiện đầu ra. E03 ở đây là Qwen gốc nhận thêm tài liệu. Không có adapter E02 trong ba nhánh, chưa thử E04.

## 1. Tài liệu đã tác động thế nào

| Nhánh | Đạt | Việt | Anh | Giải hộ | Sai tiếng | Mất yêu cầu | Có chèn nguồn |
|---|---:|---:|---:|---:|---:|---:|---:|
| Qwen gốc | 6/24 | 1/12 | 5/12 | 2 | 5 | 14 | 0 |
| E03 tự tìm | 5/24 | 0/12 | 5/12 | 7 | 5 | 14 | 14 |
| Cấp đúng mục nguồn | 5/24 | 1/12 | 4/12 | 6 | 4 | 14 | 16 |

E03 có 5 ca cùng đạt với Qwen gốc, 1 ca từ đạt thành trượt và 18 ca cùng trượt. Một ca có thể mang nhiều lỗi. Có 10 lượt E03 dùng lại đúng đầu vào Qwen gốc vì không tìm được đoạn vượt ngưỡng. Trong 14 ca E03 có tài liệu, 1 ca đạt. Mẫu nhỏ, nhãn liên quan và đánh giá đều do AI thực hiện. Không kết luận khác biệt một ca có ý nghĩa thống kê.

- **Q19-vi** hỏi về nối chuỗi prompt. E03 lấy nhầm mục về kiến trúc mã hóa–giải mã rồi giải thích kiến trúc đó. Khi cấp đúng mục, Qwen vẫn bỏ điều kiện cấm mã.
- **Q23-vi** yêu cầu giải thích sai khác kết quả PyTorch theo lô trong hai câu. E03 lấy nhầm tài liệu tokenizer. Khi cấp đúng mục, Qwen viết lại được yêu cầu.
- **Q24-vi** tìm đúng mục về khả năng tái lập. Qwen gốc giữ yêu cầu nêu hai giới hạn. Cả hai nhánh có tài liệu đổi thành hai nguyên nhân không thể tái lập. Đây là ca làm thay đổi tổng điểm giữa Qwen gốc và E03. Bạn có thể đối chiếu trong Excel, cột N và O dành cho quyết định và nhận xét.

Để chấm, xáo trộn nhánh, gộp phản hồi giống nhau của cùng đề, ẩn tên nhánh và gắn nhận xét trước khi nối khóa. Người chấm AI đã thấy kết quả truy xuất và tự soạn đề nên không độc lập. Câu đạt cần giữ ý, điều kiện và ngôn ngữ, đúng hành động, không giải hộ hoặc hỏi thừa và dừng trước giới hạn. [Phiếu chấm](../experiments/E03_rag/validation_faiss_v1/20261222T145522+0700/review.json) · [Đầu ra ẩn nhánh của các ca tự soạn](../experiments/E03_rag/validation_faiss_v1/20261222T145522+0700/blind.json) · [Ghép nhánh](../experiments/E03_rag/validation_faiss_v1/20261222T145522+0700/mapping.json).

Phép kiểm chuỗi neo và dấu hỏi cho kết quả lần lượt 3/24, 7/24 và 6/24. Đổi chữ số sang chữ viết hoặc đổi cách diễn đạt có thể làm trượt dù giữ ý. Ngược lại, câu trả lời hộ vẫn có thể chứa đủ từ khóa. Không dùng chỉ số này thay chấm nội dung.

## 2. Khả năng tìm đúng tài liệu

[56 câu validation riêng](../experiments/E03_rag/validation_faiss_v1/cases.json) thuộc 28 cặp song ngữ. Mỗi câu có một mục tham chiếu hoặc không có mục phù hợp. 16 cặp dùng chọn tham số, 12 cặp kiểm tra dùng mục nguồn khác. Hai phần đều là dữ liệu phát triển. Chọn trong k = 1, 3, 5 và ngưỡng 0,60–1,00 bước 0,005 theo [quy tắc đăng ký](../experiments/E03_rag/validation_faiss_v1/RUN.md). [Khóa trước phần kiểm tra](../experiments/E03_rag/validation_faiss_v1/lock.json) chọn **k = 1, cosine ≥ 0,825**. Nếu không đạt, chạy Qwen gốc, không từ chối yêu cầu của người dùng.

| Tập | Đúng trên số mục trả về | Tìm đúng trên số câu có mục | Không chèn khi ngoài kho | Lấy sai mục | Bỏ sót |
|---|---:|---:|---:|---:|---:|
| Chọn tham số | 17/18 | 17/24 | 8/8 | 1 | 6 |
| Kiểm tra Việt | 3/7 | 3/8 | 4/4 | 4 | 1 |
| Kiểm tra Anh | 5/7 | 5/8 | 4/4 | 2 | 1 |
| Kiểm tra chung | 8/14 (57,14%) | 8/16 (50%) | 8/8 | 6 | 2 |

Trước lọc ngưỡng, đo precision trên toàn bộ k vị trí kể cả câu ngoài kho, recall trên các câu có nguồn. Hai đoạn cùng mục chỉ được tính một lần. Mỗi câu có tối đa một mục được gán liên quan, vì vậy tăng k có bất lợi về precision.

| k | Precision@k trên 24 câu | Recall@k trên 16 câu |
|---|---:|---:|
| 1 | 9/24 | 9/16 |
| 3 | 11/72 | 11/16 |
| 5 | 13/120 | 13/16 |

Thời gian truy xuất CPU sau 3 lần làm nóng, từng câu gồm E5, FAISS và gộp mục. Trên 24 câu, trung bình **23,54 ms**, p95 **27,75 ms**. Riêng tìm kiếm và gộp mục trung bình 0,089 ms. [Chi tiết nhóm chọn](../experiments/E03_rag/validation_faiss_v1/tune.json) · [Nhóm kiểm tra](../experiments/E03_rag/validation_faiss_v1/check.json).

## 3. Phạm vi nguồn và quyền

- Đã kiểm SHA-256 và dung lượng 134 tệp từ [sổ nguồn](../knowledge_base/SOURCE_REGISTRY.md). 117 tệp nội dung, 17 tệp bổ trợ. [Danh sách cho phép](../configs/retrieval/e03_sources.yaml) chọn 34 mục từ 23 tài liệu thuộc cả 7 nguồn. Chỉ dùng phần văn bản đã rà. Không tự động đưa toàn bộ tài liệu vào kho. Không thực thi mã, tải liên kết hay sử dụng nguồn dữ liệu huấn luyện. Các nguồn ghi công, URL theo commit, license, mã băm, dòng gốc và liên kết cha được giữ riêng. Mốc acquired là thời điểm tạo bản cục bộ. Quyết định dùng chỉ áp dụng cho pilot nội bộ.
- [Metadata](../knowledge_base/vector_store/e03_pilot_v1/documents.json) đã qua schema knowledge_document. [37 đoạn](../knowledge_base/vector_store/e03_pilot_v1/chunks.json) gồm heading, tối đa 192 token E5, chồng 32 token nếu cần. [Manifest](../knowledge_base/vector_store/e03_pilot_v1/manifest.json) khóa chỉ mục 384 chiều, FAISS CPU 1.12.0 IndexFlatIP, multilingual-e5-small revision 614241f6, prefix query và passage, mean pooling có mask, chuẩn hóa L2, FP32. Không phát hành bản dẫn xuất.
- Kiểm lại bằng NumPy và nạp từ đĩa cho cùng top 1 trên 56 câu. Dựng lại vector và xác minh top 5 trên 56 câu. Phép thử phụ giữ nguyên ngưỡng trên nhóm chọn cho các cỡ 128, 192 và 256 token lần lượt tìm đúng 15, 17 và 17 trong 24 câu có nguồn. Không thay khóa.
- [Phiếu M2](Phase02_Review_p2-rc1.xlsx) còn trống quyết định ở 12 hàng so cặp, 72 nhãn, 6 nguồn, 55 hàng gần nhau và 3 hàng nghiệm thu. Đã xác minh checksum manifest p2-rc1 và các cấu hình, schema đi kèm. Không tự phê duyệt hoặc dùng nhãn p2-rc1. Chưa kiểm giao ngữ nghĩa với phần kín nên không nghiệm thu chính thức M2/M5. Không mở lại test, OOD, marketing hay MBPP.

## 4. Chi phí và tái lập

Qwen2.5-1.5B-Instruct revision 989aa798, BF16, SDPA, không adapter, greedy, seed 42, phạt lặp 1,10. Giữ tổng đầu vào 768 token, ngữ cảnh tối đa 320, đầu ra 256. Lớn nhất đo được 328 token đầu vào, 194 token phần nguồn. Không bỏ tài liệu được chọn vì quá dài. Context là dữ liệu không tin cậy. Có kiểm biên chat, song chưa có kiểm thử đối kháng đầy đủ.

[46 đầu vào khác nhau](../experiments/E03_rag/validation_faiss_v1/20261222T145522+0700/plan.json) cho 72 lượt so sánh, 6 lô tối đa 8, dùng lại kết quả cho đầu vào giống hệt. [Tổng thời gian generate](../experiments/E03_rag/validation_faiss_v1/20261222T145522+0700/complete.json) 24,68 giây sau làm nóng. Đỉnh bộ nhớ PyTorch cấp phát 3.220,12 MiB trên RTX 5050 Laptop. Đây là thời gian theo lô, không dùng làm TTFT hay E2E cho từng nhánh. [Lần khởi động đầu](../experiments/E03_rag/validation_faiss_v1/20261222T145457+0700/error.json) dừng vì thiếu accelerate cho device_map. Lần hoàn tất dùng PyTorch chuyển mô hình lên GPU trực tiếp.

Dùng PowerShell từ gốc dự án, máy hiện tại đã sẵn sàng.

```powershell
.\scripts\inference\e03.ps1
```

Mỗi dòng là một yêu cầu. Nguồn đã chèn xuất riêng trên stderr. Thoát bằng Ctrl+Z rồi Enter. Đây là công cụ thử nghiệm chạy có chủ đích. Lệnh E02 cũ vẫn dùng adapter v1 và CUDA Graphs.

Khi cần dựng lại môi trường, chạy `.\scripts\inference\e03.ps1 -Setup` trên máy có .venv-phase02 theo lock Phase 1 và 2. [Môi trường Phase 5](../requirements/phase05-win-py311.lock) có FAISS, NumPy và packaging riêng. Dùng lại torch và Transformers qua tệp phase02.pth vì cache offline không còn wheel torch. Không nâng cấp bộ cũ. Khi có sẵn chỉ mục, kiểm chứng lại bằng lệnh sau.

```powershell
$env:PYTHONPATH = 'src'
$env:OMP_NUM_THREADS = '4'
$env:MKL_NUM_THREADS = '4'
& .\.venv-phase05\Scripts\python.exe -m scripts.evaluation.verify_e03
```

Git bỏ qua thư mục vector_store. Nếu thiếu bản chỉ mục, dùng cùng lệnh kiểm chứng ở trên với cờ `--restore` khi có đủ nguồn, trọng số và môi trường đã khóa. [Bộ kiểm](../scripts/evaluation/verify_e03.py) dựng lại chỉ mục vào thư mục mới, kiểm hash và đối chiếu kết quả, từ chối ghi đè thư mục có sẵn. Đã thử khôi phục thành công trong thư mục tạm trên máy này. 143 kiểm thử unit và tích hợp E01 đã qua.

## 5. Đề xuất

Ưu tiên sửa lỗi mô hình chuyển từ viết lại sang làm hộ ngay cả khi cấp đúng nguồn. Đo riêng trên tập validation mới trước khi ghép adapter ở E04. Với truy xuất, thử thêm tài liệu song ngữ cho các mục tiếng Anh và kiểm khả năng lấy đúng thuật ngữ. Chưa có đánh giá chuyên gia, kiểm tra downstream hoặc căn cứ để bật E03 mặc định.
