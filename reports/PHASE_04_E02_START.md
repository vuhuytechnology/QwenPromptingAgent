# Phase 4 · Khởi động QLoRA E02

**22/12/2026 · DP-016 đạt · DP-017 hoàn tất phạm vi một epoch · [DP-018 đã đánh giá nội bộ](DP018_QUALITY.md)**

[Đã học 23.742 mẫu](../experiments/E02_sft_qlora/E02_fast_20261222T093756+0700/epoch1.md) với 1.857.676 token đích trong 1.484 bước. Thời gian các bước train cộng dồn 6.550,51 giây, chưa tính validation, lưu và đổi phiên. Kết thúc lúc 11:19:05 UTC+7. Checkpoint 1.484 đạt loss thấp nhất trong bốn lần validation, 0,054408 trên 2.968 mẫu. Đã dừng trước epoch 2.

[Trạng thái mới nhất](../experiments/E02_sft_qlora/E02_fast_20261222T093756+0700/progress.json) · [Phiếu chạy](../experiments/E02_sft_qlora/E02_fast_20261222T093756+0700/RUN.md) · [Thông số thực tế](../experiments/E02_sft_qlora/E02_fast_20261222T093756+0700/attempt-4484.json) · [Lịch sử bước](../experiments/E02_sft_qlora/E02_fast_20261222T093756+0700/metrics.jsonl) · [Manifest chia tập](../data/splits/e02-long-v1/manifest.json)

## Hiệu năng sau huấn luyện · DP-018

[Tóm tắt một trang](E02_Qwen_tom_tat.pdf) · [Phiếu chạy](../experiments/E02_sft_qlora/E02_fast_20261222T093756+0700/latency_epoch1/RUN.md) · [Kết quả và phân vị](../experiments/E02_sft_qlora/E02_fast_20261222T093756+0700/latency_epoch1/20261222T105940+0700/report.md) · [Dữ liệu đo](../experiments/E02_sft_qlora/E02_fast_20261222T093756+0700/latency_epoch1/20261222T105940+0700/requests.jsonl)

Đo ngày 22/12/2026 trên RTX 5050 Laptop. Dùng cùng checkpoint 1.484, base BF16, LoRA riêng, mỗi lượt một yêu cầu. Ba chế độ đều sinh tổng cộng 746 token nội dung trong 16 lượt, không chạm giới hạn 256 token. Đối chiếu chuỗi token và EOS khớp 16/16 lượt với Transformers generate. KV cache tĩnh cấp phát trước để tránh nối lại cache ở từng bước. CUDA Graphs phát lại các phép tính cho phần đọc prompt và bước sinh tiếp theo, giảm số lần CPU phải gửi lệnh cho GPU.

| Chỉ số | Transformers generate | KV tĩnh, eager | KV tĩnh, CUDA Graphs | Thay đổi cuối so với đầu (CI 95%) |
|---|---:|---:|---:|---:|
| TTFT trung bình, ms | 129,20 | 119,75 | 62,68 | −51,5% (−71,0% đến −27,3%) |
| TPOT trung bình, ms | 103,69 | 95,20 | 19,48 | −81,2% (−83,4% đến −78,0%) |
| TPS gộp, token/s | 10,79 | 12,53 | 47,80 | +342,8% (+268,9% đến +468,0%) |
| E2E trung bình, ms | 4.319,58 | 3.720,64 | 975,45 | −77,4% (−82,4% đến −72,9%) |

[Khoảng bootstrap](../experiments/E02_sft_qlora/E02_fast_20261222T093756+0700/latency_epoch1/20261222T105940+0700/paired_bootstrap.json) lấy lại 8 prompt có hoàn lại theo cặp 10.000 lần, RNG NumPy default_rng(42), giữ cả hai lượt của mỗi prompt, lấy phân vị 2,5 và 97,5% của thay đổi tương đối. Khoảng này chỉ mô tả biến động trên 8 prompt chọn có chủ đích. Không dùng làm cam kết độ trễ khi triển khai. Đo sau làm nóng, loại thời gian nạp model 9,41 giây và dựng đồ thị 3,91 giây. Chưa tính mạng và hàng đợi. TPOT bỏ EOS, TPS gộp chia tổng token nội dung cho tổng giây E2E.

Đã [chọn graph](../experiments/E02_sft_qlora/E02_fast_20261222T093756+0700/latency_epoch1/selected.json). Dùng `.\scripts\inference\e02.ps1 -Interactive` tại thư mục dự án và giữ cửa sổ mở cho các yêu cầu liên tiếp. Dùng một dòng cho mỗi prompt. Bộ nhớ KV dùng riêng cho một request tại một thời điểm. Nếu model, adapter hoặc mã suy luận đổi, chạy lại phép đo bằng `.\scripts\inference\e02.ps1`. Đã có [kiểm tra riêng với base](DP018_QUALITY.md).

## Phạm vi hiện tại · một epoch

Ngày 22/12/2026, chủ dự án chọn dừng sau epoch đầu để đánh giá. [Điều khiển phiên](../experiments/E02_sft_qlora/E02_fast_20261222T093756+0700/epoch1-policy.json) nạp checkpoint 226 và giữ lịch LR gốc 4.452 bước để bảo toàn quá trình học. Mục tiêu hiện tại là 1.484 bước, tắt dừng sớm trong epoch này. Khi hoàn tất validation ở bước 1.484, phiên lưu checkpoint và dừng trước epoch 2. Báo cáo epoch1.md trong thư mục run so sánh loss tại 371, 742, 1.113, 1.484, kiểm hash và xác định checkpoint tốt nhất. Chưa so sánh hành vi với base.

Mở bảng bằng `.\scripts\training\watch_e02.ps1`. Đóng bảng không dừng train. Nếu bị ngắt trước 1.484, xác nhận không còn tiến trình, bỏ cờ pause của phiên nhanh nếu có và dùng `.\scripts\training\start_fast.ps1 -EpochOne`. Không tiếp tục epoch 2 khi chưa có yêu cầu.

## Phạm vi sử dụng

Ngày 22/12, chủ dự án yêu cầu chia tập và bắt đầu train sau khi [áp dụng 83 sửa đổi và loại 161 cặp](LONG_V2_APPLIED.md). Quyền này áp dụng cho SFT nội bộ trên phần train của e02-long-v1. Validation chỉ dùng theo dõi loss và chọn checkpoint. Không gán human_verified, không thay đổi cờ của bản cha, không dùng lại quyền ví dụ E01. M2 chưa nghiệm thu. p2-rc1, Excel, raw, tập kín cũ, OOD và MBPP giữ nguyên. Chưa có quyền đánh giá chính thức hay công bố.

## Bản chia e02-long-v1

[Train](../data/splits/e02-long-v1/train.jsonl) · [Validation](../data/splits/e02-long-v1/validation.jsonl) · [Ánh xạ ID](../data/splits/e02-long-v1/assignment.jsonl) · [Mã chia tập](../scripts/data/split_e02.py)

| Miền | Train | Validation | Test khóa riêng | Tổng cặp |
|---|---:|---:|---:|---:|
| General | 3.000 | 375 | 375 | 3.750 |
| Software Engineering | 3.000 | 375 | 375 | 3.750 |
| Cybersecurity | 2.944 | 368 | 368 | 3.680 |
| Machine Learning | 2.927 | 366 | 366 | 3.659 |
| **Cặp VI–EN** | **11.871** | **1.484** | **1.484** | **14.839** |
| **Mẫu** | **23.742** | **2.968** | **2.968** | **29.678** |

Tỷ lệ mục tiêu 80/10/10 theo [chiến lược dữ liệu](../docs/08_dataset_strategy.md). Seed 42, xử lý theo miền, ưu tiên nhóm lớn rồi tối thiểu hóa sai lệch theo độ dài, hành động và nguồn. Mỗi nhóm nằm trong một tập. Gộp thêm các họ C3 và M3 có cùng số bối cảnh trong từng miền. Đã kiểm tra ánh xạ ID của 14.839 cặp, 3.069 họ và 1.951 nhóm sau gộp. Không có giao nhau giữa các tập ở ba cấp này. Test được ghi và băm khi chia, không nạp lại nội dung trong phiên phát triển.

Có 395 trong 735 mã khung lệnh xuất hiện ở cả ba tập. Cách chia này đo trên họ tình huống mới, có thể gặp lại cách diễn đạt và cấu trúc quen thuộc. Các phép so ngữ nghĩa và Jaccard kế thừa [bản đã sàng lọc](LONG_V2_COMBINED.md) cùng kiểm lại đầu vào sau sửa. Chưa có kết luận về khả năng tổng quát hóa sang khung hoàn toàn mới.

## Kiểm tra trước huấn luyện

- Môi trường .venv-phase04 riêng. Lần cài ngoại tuyến đầu không tìm thấy wheel theo URL của PyTorch. Đã dùng wheel CUDA 12.8 lưu sẵn sau khi kiểm tra SHA-256 theo lock, cài thêm PEFT 0.17.1, BitsAndBytes 0.48.2 và Accelerate 1.11.0. [Lock](../requirements/phase04-win-py311.lock) có 28 gói, uv pip check đạt. PyTorch 2.8.0+cu128 nhận sm_120, BF16 và CUDA của BitsAndBytes.
- [Kiểm đầu vào](../data/interim/e02-long-v1/manifest.json) dùng system E00 và chat template gốc Qwen. Giải mã đúng toàn bộ 26.710 đích train và validation, chỉ giữ phần assistant đến EOS khi tính loss. Không tính dòng trống sau EOS. Độ dài cao nhất là 870 token ở train và 813 token ở validation.
- [Thử NF4](../experiments/E02_sft_qlora/E02_long_20261222T091429+0700/probe_1.json) có 5 lượt backward. Bao gồm ca dài nhất theo ngôn ngữ và hành động cùng đích dài nhất. Gradient norm từ 0,9262 đến 1,5095, hữu hạn và khác 0. Không có gradient trên tham số base. Đỉnh cấp phát của PyTorch trong thử nghiệm là 1991,27 MiB.
- Sử dụng vòng lặp PyTorch và PEFT để kiểm soát chính xác phần token được tính loss. So sánh loss lẫn gradient với cách đặt nhãn tiền tố bằng −100 trong kiểm thử CPU. Ghi JSONL tại máy thay cho dịch vụ theo dõi. Ruff đạt và 105 kiểm thử đạt với `python -m pytest -q tests/unit tests/integration/test_e01.py`.

## Khởi động thực tế

Run `E02_long_20261222T091429+0700` bắt đầu lúc 09:17:06 UTC+7 trên RTX 5050 Laptop GPU. Chỉ học 4.358.144 tham số LoRA, dùng NF4 double quantization và BF16. Cấu hình theo [kế hoạch QLoRA](../configs/training/qlora_sft.yaml) và [thiết lập E02](../configs/training/e02_long_v1.yaml). Mỗi bước cộng dồn 16 mẫu, batch cuối 14 mẫu, tối đa 1.484 bước mỗi epoch và 4.452 bước trong ba epoch. Warmup 134 bước, sau đó cosine. Kiểm toàn bộ validation ở mỗi 371 bước. Dừng sớm sau hai lần liên tiếp loss không giảm.

Đã ghi [checkpoint bước 1](../models/checkpoints/E02_long_20261222T091429+0700/checkpoint-00001/checkpoint.json) lúc 09:17:50 UTC+7 sau 16 mẫu và 1.462 token đích, loss 0,97093. Kiểm tra các tệp checkpoint khớp SHA-256 và 112/112 ma trận LoRA B có giá trị khác 0, không có tham số adapter NaN hay Inf. Trọng số gốc vẫn khớp mã băm E00. Loss mỗi bước dùng các mẫu khác nhau. Chưa có kết quả validation tại thời điểm ghi nhận. Chưa kiểm quên năng lực, so E01 hay kết luận mức cải thiện.

## Tăng tốc ngày 22/12/2026 · UTC+7

Đã tạm dừng [lượt gốc](../experiments/E02_sft_qlora/E02_long_20261222T091429+0700/RUN.md) lúc 09:39:26 sau bước 141, tương ứng 2.256 mẫu. Lượt mới nạp lại adapter, AdamW, trạng thái RNG và tiến độ, tiếp tục từ bước 142. Xác minh SHA-256 các tệp checkpoint 141, 142 và 150. Dữ liệu, thành viên từng bước, lịch LR và điều kiện dừng được giữ nguyên. Việc sắp theo độ dài trong bước thay đổi thứ tự dropout. Sai số làm tròn BF16 có thể khác.

[Thử trên cùng 16 mẫu train của bước 142](../experiments/E02_sft_qlora/E02_fast_20261222T093756+0700/benchmark.json) với một lượt làm nóng và một lượt đo mỗi cấu hình, không cập nhật optimizer. Trên hai mẫu train tắt dropout, loss cũ 0,48045 và loss theo nhóm 0,48110. Có 107 kiểm thử CPU đạt, gồm đối chiếu gradient và loss trên dữ liệu giả.

| Giới hạn mẫu/lượt | Token gồm cả đệm | Gradient checkpointing | Giây đo | Đỉnh cấp phát MiB |
|---:|---:|---|---:|---:|
| **4** | **2.560** | **Bật** | **3,609** | **2.264** |
| 8 | 4.096 | Bật | 4,250 | 2.783 |
| 16 | 6.144 | Bật | 4,609 | 3.561 |
| 8 | 1.024 | Tắt | 4,328 | 5.849 |

[50 bước cũ, 92–141](../experiments/E02_sft_qlora/E02_long_20261222T091429+0700/metrics.jsonl) mất 427,014 giây, 144,6 token đích/giây. [20 bước mới, 142–161](../experiments/E02_sft_qlora/E02_fast_20261222T093756+0700/metrics.jsonl) mất 78,765 giây, 311,9 token đích/giây. Trung bình giảm từ 8,54 xuống 3,94 giây/bước, nhanh gấp 2,17 lần. Các cửa sổ dùng mẫu khác nhau, chỉ đo thời gian train. [24 lần đọc nvidia-smi](../experiments/E02_sft_qlora/E02_fast_20261222T093756+0700/gpu-sample.csv) lúc 09:40:41–09:41:06 ghi nhận tải GPU trung bình 83,7%, cao nhất 99%, nhiệt độ cao nhất 78,56 °C và bộ nhớ dùng cao nhất 2.622 MiB. Chưa có validation ở mốc này.

## Vận hành tại máy

Tại thư mục dự án, chạy `.\scripts\training\status_e02.ps1` để xem tiến trình còn sống, bước hiện tại, loss và checkpoint. Tiến trình chạy nền theo phiên Windows. Giữ máy thức và cắm nguồn nếu muốn chạy liên tục.

Để tạm dừng có lưu, tạo tệp trống `pause.flag` trong [thư mục run](../experiments/E02_sft_qlora/E02_fast_20261222T093756+0700/) rồi đợi trạng thái paused. Tiến trình kiểm cờ sau bước optimizer và sau lượt validation nếu đến hạn. Khi tiếp tục trước bước 1.484, bỏ tệp cờ và dùng `.\scripts\training\start_fast.ps1 -EpochOne`. Nếu bị ngắt đột ngột, công việc từ sau checkpoint gần nhất sẽ chạy lại. Giữ nguyên cờ của lượt gốc ở bước 141. Phiên mới lưu checkpoint sau bước đầu khi tiếp tục, mỗi 50 bước, mỗi lần validation và khi nhận cờ tạm dừng.

Để tái lập trên bản sao mới, dùng môi trường theo lock, chạy lần lượt `python -m scripts.data.split_e02`, `python -m domainprompt.training.inputs`, `python -m scripts.training.probe_e02` rồi `python -m scripts.training.e02`. Để lặp lại lần chuyển này, cần checkpoint gốc bước 141, trạng thái paused và lệnh `python -m scripts.training.e02_fast` cho thư mục kết quả mới. Giữ lại các bản chia và cache đã khóa khi tiếp tục cùng run. Không khởi tạo tiến trình thứ hai trên run đang hoạt động.
