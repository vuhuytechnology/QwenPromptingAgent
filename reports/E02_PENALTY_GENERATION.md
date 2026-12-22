# E02-v1 · Phạt lặp khi mô hình tự sinh trên validation

22/12/2026 · RQ2, DP-018 và DP-024 · [PDF một trang](E02_PENALTY_GENERATION.pdf) · [Phiếu trước khi chạy](../experiments/E02_sft_qlora/E02_validation_penalty_20261222T142248+0700/RUN.md) · [Số liệu](../experiments/E02_sft_qlora/E02_validation_penalty_20261222T142248+0700/20261222T142402+0700/summary.json)

**Giữ mặc định 1,10. Mức 1,05 khớp thêm 9 mẫu, giữ đủ 30 mẫu đã khớp nhưng có một phản hồi bị cắt. Tắt phạt khớp nhiều nhất và có nhiều cảnh báo về số liệu nhất.**

## 1. Tự sinh trên cùng 128 yêu cầu

Không đưa nhãn cho Qwen khi sinh. Giữ nguyên adapter bước 1.484, Qwen2.5-1.5B-Instruct BF16 và LoRA FP32, system E00, greedy, giới hạn 768 token đầu vào và 256 token sinh. Mỗi lô gồm 8 yêu cầu, mỗi yêu cầu xuất hiện ở cả 3 mức phạt. Mức 1,00 tắt phạt. Mức 1,10 là đối chứng. Chỉ dùng validation e02-long-v1. Không dùng lại đề hoặc kết quả test để chọn cấu hình.

| Số mẫu theo tiêu chí | 1,10 | 1,05 | 1,00 |
|---|---:|---:|---:|
| Khớp token và EOS | 30 | 39 | 40 |
| Tỷ lệ khớp | 23,44% | 30,47% | 31,25% |
| Khớp văn bản sau chuẩn hóa khoảng trắng | 31 | 39 | 40 |
| Nhóm A, 64 mẫu đã đo trước đây | 17 | 23 | 21 |
| Nhóm B, 64 mẫu bổ sung | 13 | 16 | 19 |
| Viết lại, 64 mẫu | 21 | 25 | 23 |
| Hỏi rõ, 64 mẫu | 9 | 14 | 17 |
| Tiếng Việt, 64 mẫu | 13 | 17 | 20 |
| Tiếng Anh, 64 mẫu | 17 | 22 | 20 |
| Ngắn, 32 mẫu | 9 | 14 | 15 |
| Trung bình, 32 mẫu | 8 | 10 | 10 |
| Dài, 32 mẫu | 8 | 9 | 10 |
| Rất dài, 32 mẫu | 5 | 6 | 5 |
| Độ dài đầu ra trung bình, token | 65,3 | 65,0 | 65,0 |

Khớp chuỗi yêu cầu trùng từng token kể cả token dừng. Một cách viết khác nhãn có thể vẫn đúng ý. [Phân tích trước đó](E02_VALIDATION_PENALTY.md) dùng tiền tố đúng ở từng bước trên 2.968 dòng, khác với lần tự sinh trên 128 mẫu cân bằng này. Không so trực tiếp hai tỷ lệ như cùng một phép đo.

## 2. So sánh ghép cặp với 1,10

| Mức phạt | Đầu ra đổi | Từ trượt thành khớp | Từ khớp thành trượt | Chênh lệch (điểm %) | Khoảng 95% | Khoảng 97,5% |
|---|---:|---:|---:|---:|---:|---:|
| 1,05 | 55 | 9 | 0 | 7,03 | 3,23 đến 11,11 | 2,86 đến 11,90 |
| 1,00 | 78 | 12 | 2 | 7,81 | 2,34 đến 13,64 | 1,56 đến 14,52 |

Lấy mẫu bootstrap 10.000 lần, seed 42 theo 52 block trong từng miền, giữ nguyên các bản dịch. Khoảng 97,5% dùng cho từng phép so sánh trong hai phép so với 1,10. Các khoảng chỉ mô tả độ bất định của mẫu validation đã chọn.

## 3. Kiểm tra dấu hiệu lỗi

| Số mẫu có cảnh báo | 1,10 | 1,05 | 1,00 |
|---|---:|---:|---:|
| Đầu ra trống | 0 | 0 | 0 |
| Cắt do hết 256 token | 0 | 1 | 1 |
| Lặp liên tiếp một cụm 1–12 từ ít nhất ba lần | 0 | 0 | 0 |
| Lặp nguyên câu từ bốn từ | 0 | 0 | 0 |
| Lặp thêm cụm bốn từ | 0 | 2 | 2 |
| Dấu hỏi cuối khác kỳ vọng | 11 | 8 | 9 |
| Thiếu số có trong cả đề và nhãn, trên 102 mẫu có số chung | 16 | 15 | 18 |
| Thêm số ngoài cả đề và nhãn | 2 | 2 | 3 |
| Thiếu hoặc thêm số, không đếm trùng mẫu | 17 | 16 | 20 |

Chỉ gắn cờ lặp nếu cụm hoặc câu lặp mới xuất hiện so với đề và nhãn. Lặp cụm bốn từ có thể hợp lý. Chỉ đối chiếu chuỗi chữ số, chưa đánh giá vai trò của số, dấu âm hay đơn vị. Dấu hỏi không xác nhận mô hình đã hỏi đủ thông tin. Không cộng các loại lỗi vì một mẫu có thể nhận nhiều cờ.

## 4. Quyết định

Giữ nguyên v1 và hệ số 1,10. Theo [tiêu chí đã đặt trước](../experiments/E02_sft_qlora/E02_validation_penalty_20261222T142248+0700/RUN.md), một mức phạt mới phải tăng tỷ lệ khớp ở cả hai nhóm, có cận dưới dương ở khoảng 97,5% và không tăng các cảnh báo chính. Cả hai mức mới tăng số mẫu khớp nhưng cùng chạm giới hạn 256 token ở một yêu cầu viết lại rất dài bằng tiếng Việt. Nhãn của ca đó có 252 token kể cả EOS. Có thêm một cảnh báo lặp cụm bốn từ ở một yêu cầu viết lại tiếng Anh. Không phát hiện lặp nguyên câu hay lặp liền một cụm ba lần.

Nếu thử tiếp, ưu tiên 1,05. Mức này giữ cả 30 ca đang khớp, thêm 9 ca và có 16 cảnh báo số liệu so với 17 của đối chứng. Tắt phạt có thêm một ca khớp so với 1,05, nhưng có 20 cảnh báo số liệu. Đây là lựa chọn để kiểm tra thêm, chưa thay mức mặc định. Không có phép thử nào ở đây thay đổi giới hạn sinh, trọng số hay thiết lập CUDA Graphs.

Nhóm A lặp lại 32 cặp theo phép chọn của lượt trước. Ở mức 1,10 có 53/64 chuỗi khớp đầu ra lần trước, khi đó dùng lô 8. Lần này dùng lô 24. Không quy toàn bộ khác biệt cho kích thước lô vì chưa có kiểm chứng nguyên nhân riêng. Để so mức phạt, dùng cùng đối chứng 1,10 trong lô hiện tại. Nhóm B dùng 32 cặp tiếp theo, một cặp mỗi tổ hợp miền × độ dài × hành động.

[Runner](../scripts/evaluation/penalty_generation.py) · [Bộ chấm](../scripts/evaluation/score_penalty_generation.py) · [Cấu hình và hash](../experiments/E02_sft_qlora/E02_validation_penalty_20261222T142248+0700/20261222T142402+0700/plan.json) · [Thời gian và VRAM](../experiments/E02_sft_qlora/E02_validation_penalty_20261222T142248+0700/20261222T142402+0700/complete.json) · [Kết quả từng dòng đã bỏ nội dung](../experiments/E02_sft_qlora/E02_validation_penalty_20261222T142248+0700/20261222T142402+0700/metrics.jsonl).

Dùng Python 3.11 với PYTHONPATH=src và môi trường .venv-phase02 để xác minh lại các số liệu đã lưu. Chạy `python -m scripts.evaluation.score_penalty_generation 20261222T142402+0700`. Không cần nạp mô hình.

Ngày 22/12/2026. Thời gian chạy 262,47 giây gồm nạp mô hình và kiểm dữ liệu, đỉnh bộ nhớ do PyTorch cấp phát 4.096,03 MiB trên RTX 5050 Laptop. Đã kiểm chữ ký tệp, đủ cặp, các phép tính và 133 kiểm thử trong tests/unit cùng tests/integration/test_e01.py.
