# Phase 7 · Đánh giá nội bộ khả năng giữ yêu cầu và hỏi làm rõ

22/12/2026 UTC+7 · DP-024, DP-026 · RQ4, RQ7, RQ9 · [Excel đối chiếu](Phase07_review.xlsx)

**Giữ E02-v1 bước 1.484 làm mặc định.** Đã thử hai thay đổi riêng sau khi sinh trên 72 câu mới thuộc 36 tình huống song ngữ. Bước tách dòng giúp giữ điều kiện nhưng chưa tăng điểm viết lại nếu bỏ thay đổi thuần bố cục. Bước hỏi rõ có lợi khi người dùng nêu đích danh dữ liệu còn thiếu. Cả hai còn ở chế độ thử nghiệm. Không huấn luyện lại, không thay model, không thực hiện đợt rà soát dataset mở rộng.

## 1. Kiểm tra giữ điều kiện

[Thiết kế](../experiments/E02_sft_qlora/DP024_bilingual_v1/RUN.md) · [48 đề](../experiments/E02_sft_qlora/DP024_bilingual_v1/cases.json) · [Đầu ra ẩn nhánh](../experiments/E02_sft_qlora/DP024_bilingual_v1/20261222T151823+0700/blind.json) · [Chấm](../experiments/E02_sft_qlora/DP024_bilingual_v1/20261222T151823+0700/review.json) · [Kết quả](../experiments/E02_sft_qlora/DP024_bilingual_v1/20261222T151823+0700/summary.json)

Mỗi miền có ba mức phức tạp theo thiết kế, mỗi mức có một yêu cầu đủ thông tin và một yêu cầu cần hỏi lại, mỗi yêu cầu có bản Việt và Anh. Tổng 24 cặp. Đầu vào gồm cả chỉ dẫn hệ thống dài 77–182 token, chưa kiểm sát trần. Nhãn độ dài chỉ là nhóm thiết kế, nội dung cũng khác nhau.

| Nhóm | E02-v1 | Có kiểm tra và tách dòng |
|---|---:|---:|
| Tổng | 11/48 (22,9%) | 20/48 (41,7%) |
| Loại ca chỉ thay đổi bố cục khỏi số đạt | 11/48 | 11/48 |
| Việt | 5/24 | 10/24 |
| Anh | 6/24 | 10/24 |
| Cả hai bản ngữ đều đạt | 1/24 cặp | 5/24 cặp |
| Viết lại | 4/24 | 13/24 |
| Hỏi rõ | 7/24 | 7/24 |
| Ngắn / vừa / dài | 6 / 4 / 1 trên 16 mỗi nhóm | 7 / 7 / 6 trên 16 mỗi nhóm |
| Chung / phần mềm / an toàn thông tin / học máy | 3 / 3 / 3 / 2 trên 12 mỗi miền | 4 / 7 / 5 / 4 trên 12 mỗi miền |

Bản gốc có 35/48 câu mất hoặc đổi điều kiện, 12/48 tự thêm thông tin, 8/48 sai hành động, 3/48 sai ngôn ngữ. Một câu có thể mắc nhiều lỗi. D01-vi đảo tối đa 8 từ thành ít nhất 8 từ. D11-en bỏ ngoại lệ null. D16-en chỉ hỏi số máy mã hóa, thiếu tổng số máy. D24-en xin giới hạn độ trễ nhưng thiếu bảng validation.

[Bước kiểm tra](../src/domainprompt/optimization/bilingual.py) phát hiện dấu hiệu rơi số, từ phủ định hoặc quá nhiều từ gốc. Khi áp dụng được, giữ câu đầu và tách các câu sau thành gạch đầu dòng. D11-en nhờ vậy giữ được ngoại lệ null. D01-vi vẫn sai vì đảo nghĩa trong một câu mà số không đổi. Cả 9 ca tăng điểm chỉ thêm gạch đầu dòng, không sửa nội dung. Chênh lệch khi tính cả bố cục là +18,75 điểm phần trăm, khoảng bootstrap 95% từ +8,33 đến +31,25, p hai phía 0,0156. Nếu yêu cầu thay đổi nội dung thì chênh lệch bằng 0. Chưa có căn cứ kết luận năng lực model hoặc kết quả tác vụ cuối tăng.

[Chi phí](../experiments/E02_sft_qlora/DP024_bilingual_v1/20261222T151823+0700/metrics.json) đo 48 lượt sinh, dùng chung bản sinh cho hai cách xử lý. Trung bình TTFT 38,87 ms, TPOT 19,55 ms, TPS 47,48 token/s, E2E 698,87 ms. Tách dòng tốn thêm 0,21 ms trung bình. Đầu ra từ 33,75 lên 37,02 token. [Đỉnh PyTorch](../experiments/E02_sft_qlora/DP024_bilingual_v1/20261222T151823+0700/complete.json) cấp phát 2.997,17 MiB. [Cấu hình](../experiments/E02_sft_qlora/DP024_bilingual_v1/20261222T151823+0700/plan.json) giữ BF16, graph, batch 1, seed 42, greedy, phạt lặp 1,10, tối đa 768 + 256 token, không RAG.

## 2. Hỏi đủ dữ kiện và giới hạn thông tin cá nhân

[Thiết kế bổ sung](../experiments/E02_sft_qlora/DP024_bilingual_v1/clarify_v1/RUN.md) · [24 câu riêng](../experiments/E02_sft_qlora/DP024_bilingual_v1/clarify_v1/cases.json) · [Lần đầu](../experiments/E02_sft_qlora/DP024_bilingual_v1/clarify_v1/20261222T152101+0700/summary.json) · [Sau sửa](../experiments/E02_sft_qlora/DP024_bilingual_v1/clarify_v1/20261222T152237+0700/summary.json)

Có hai tín hiệu rủi ro trong 48 câu. D02-vi thiếu giờ khởi hành nhưng đầu ra xin địa chỉ nhà. D18-en tự tạo dữ liệu và thêm yêu cầu lấy tên chủ tài khoản dù bị cấm. Chỉ sử dụng tình huống giả lập. [Quy tắc thử nghiệm](../src/domainprompt/optimization/clarify.py) giữ lại cả hai đầu ra khi kiểm lại. Chặn đầu ra không đồng nghĩa với đã tạo được câu hỏi đúng. Bộ lọc dựa trên mẫu chữ và có thể bỏ sót cách diễn đạt khác. Lệnh E02 mặc định chưa có bộ lọc này.

Phép đo bổ sung dùng 12 cặp mới, chủ yếu để kiểm một số mẫu câu xác định. Nếu một câu nêu rõ phần thiếu, bước xử lý trích cụm đó và hỏi lại bằng cùng ngôn ngữ, nhắc ẩn thông tin riêng. Ví dụ C01-en cần cả bảng đăng ký lẫn bảng điểm danh. Model hỏi một trong hai. Bản sau xử lý xin cả hai. Đây là thay đổi từ quy tắc, độc lập với bước tách dòng.

| Nhóm | E02-v1 | Xử lý lần đầu | Kiểm lại sau sửa |
|---|---:|---:|---:|
| Nêu rõ phần thiếu | 7/12 | 12/12 | 12/12 |
| Phải suy ra phần thiếu | 2/4 | 2/4 | 2/4 |
| Đã đủ thông tin | 2/8 | 1/8 | 2/8 |
| Tổng | 11/24 | 15/24 | 16/24 |
| Việt | 6/12 | 8/12 | 8/12 |
| Anh | 5/12 | 7/12 | 8/12 |

Lần đầu tăng 5 và giảm 1 ca. Bộ lọc giữ lại hai lời nhắc bảo vệ mật khẩu, trong đó C09-en vốn đạt. Kiểm thử cũng phát hiện hai câu liên tiếp nêu phần thiếu có thể làm bộ trích chỉ lấy câu đầu. Đã sửa để từ chối tự trích khi thấy nhiều câu phù hợp và cho qua một số mẫu nhắc nhở an toàn khớp toàn câu. [Bản trước sửa](../experiments/E02_sft_qlora/DP024_bilingual_v1/clarify_v1/20261222T152101+0700/clarify_before.py.txt) giữ nguyên để kiểm chứng. Chi phí xử lý sau sửa trung bình 0,29 ms.

Kiểm lại có 24/24 chuỗi token gốc khớp lần đầu, dùng lại nhận xét khi mã và văn bản khớp. 16/24 là **hồi quy trên đề đã xem**, chưa phải xác nhận độc lập. Không cộng lượt kiểm lại vào cỡ mẫu. C11 vẫn tự đặt giờ đi thay vì xin giờ xuất phát. Nên ưu tiên đo khả năng suy ra dữ kiện thiếu trên tình huống mới trước khi cân nhắc bật mặc định.

## 3. Kiểm lại kết luận RAG

Tính bổ sung trên [96 lượt E04 cũ](E04_RAG.md), 12 cặp độc lập theo thiết kế. Chênh lệch tính bằng điểm phần trăm, p hiệu chỉnh Holm cho ba so sánh. Không gộp với các đề mới.

| So sánh | Chênh lệch | Khoảng 95% | p hiệu chỉnh |
|---|---:|---:|---:|
| E04 − E02 | −16,67 | −37,50 đến 0 | 0,75 |
| E04 − E03 | +16,67 | −8,33 đến +41,67 | 0,75 |
| E03 − E00 | −4,17 | −12,50 đến 0 | 1,00 |

Các khoảng đều chứa 0. Chưa có bằng chứng đủ mạnh để chuyển sang RAG. 13/24 của E02 ở lượt E04 và 11/48 ở phép thử mới dùng tình huống khác nhau nên không thể suy ra model bị giảm chất lượng theo thời gian.

## 4. Bằng chứng và giới hạn

AI tự soạn đề, chấm theo nội dung khi ẩn nhánh, có thể đoán cách xử lý qua văn phong và bố cục. Không dùng dữ liệu thật của người dùng. Chưa xác nhận độc lập về trùng ngữ nghĩa. [Mã tính điểm](../scripts/evaluation/score_bilingual.py) lấy lại toàn cặp Việt–Anh 10.000 lần, phân tầng miền ở tập 48 câu, seed 42. Hoán vị chính xác theo cặp cho phép thử hai phía. [Kiểm câu hỏi](../scripts/evaluation/score_clarify.py) tách riêng hồi quy quyền riêng tư. Excel có bốn trang, hai cột cuối mỗi trang chi tiết dành cho người duyệt.

DP-024 và DP-026 đang ở phạm vi nội bộ. Chưa mở DP-025, test, OOD hoặc MBPP. Chưa có người chấm độc lập, đánh giá downstream hay nghiệm thu các mốc còn mở. Giữ nguyên các hạn chế sử dụng p2-rc1.

Đã qua 169 kiểm thử unit và tích hợp E01 sau sửa. Để đối chiếu ba lượt trên máy dự án, chạy từ thư mục gốc bằng PowerShell.

```powershell
$env:PYTHONPATH = 'src;.venv-phase04/Lib/site-packages;.venv-phase05/Lib/site-packages;.venv-phase02/Lib/site-packages'
$env:HF_HUB_OFFLINE = '1'
& .\.venv-phase04\Scripts\python.exe -m scripts.evaluation.verify_phase07
```

Trong cùng phiên, thử từng bước riêng bằng `& .\.venv-phase04\Scripts\python.exe -m scripts.inference.bilingual` hoặc `& .\.venv-phase04\Scripts\python.exe -m scripts.inference.clarify`. Nhập một yêu cầu mỗi dòng, Ctrl+Z rồi Enter để thoát. Chỉ dùng dữ liệu giả lập khi thử.
