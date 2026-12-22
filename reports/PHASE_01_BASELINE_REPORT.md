# Phase 1 · Qwen gốc trên RTX 5050 Laptop

20/12/2026 · UTC+7 · DP-007–009 · [Báo cáo PDF, trang 9–15](DomainPrompt_Bao_cao_cac_giai_doan.pdf) · [Nhật ký](../experiments/EXPERIMENT_LOG.md)

**Kết luận.** Qwen2.5-1.5B-Instruct chạy được bằng BF16 trên GPU của máy. Cả tám prompt đều sinh cùng chuỗi token qua hai tiến trình, mỗi tiến trình năm vòng. Tính lặp lại bao gồm cả lỗi. Ví dụ, V1 đổi thứ Hai thành thứ Ba, V2 đổi khả năng gỡ lỗi thành khả năng chịu lỗi. Cần phân biệt khả năng chạy ổn định với khả năng tối ưu đúng yêu cầu.

## 1. DP-007 · Môi trường thực tế

| Thành phần | Xác minh trên máy |
|---|---|
| Máy | ASUS V16 V3607VH, Intel Core 5 210H, Windows 11 Home Single Language x64 build 26200. Python báo chuỗi Windows-10-10.0.26200-SP0, tên hệ điều hành kiểm bằng Win32_OperatingSystem. |
| GPU | NVIDIA GeForce RTX 5050 Laptop GPU, WDDM, driver 621.47. nvidia-smi báo 8.151 MiB, PyTorch thấy 8.124 MiB. |
| Môi trường | CPython 3.11.15 trong .venv. Đã đối chiếu đủ 25 phiên bản với [lock](../requirements/phase01-win-py311.lock). uv pip check đạt, dry-run với phase01.in không yêu cầu thay đổi. |
| Runtime | PyTorch 2.8.0+cu128, CUDA 12.8, mã phiên bản cuDNN 91002. CUDA UMD 13.5 là thông tin driver. Không cài Toolkit hay cập nhật driver. |
| Kernel | sm_120 có trong danh sách wheel. BF16 native được hỗ trợ. Nhân ma trận 256 × 256 với ma trận đơn vị và đồng bộ GPU, sai số tuyệt đối lớn nhất bằng 0 cho FP32, FP16 và BF16. [Log phần cứng](../experiments/E00_original_model/E00_hardware_20261220T102535655182+0700/log.json) |

Ngày 18/12, cài đặt torch dở dang khi tạm dừng theo yêu cầu. Ngày 20/12 đã kiểm lại wheel cục bộ 3.461.420.395 byte, SHA-256 `34c55443aafd31046a7963b63d30bc3b628ee4a704f826796c865fdfd05bb596` khớp lock. Cài lại từ tệp đó, không tải lần nữa. Không suy ra hỗ trợ BitsAndBytes, NF4 hoặc huấn luyện từ phép thử này.

## 2. DP-008 · Model và chat template

Dùng [snapshot Qwen](../models/README.md) tại commit `989aa7980e4cf806f80c7fef2b1adb7bc71aa306`. Sao chép riêng model.safetensors, tokenizer.json, vocab.json và merges.txt từ bản cục bộ trùng revision, giữ nguyên nguồn. Cùng năm tệp Phase 0, tổng cộng chín tệp vượt qua kiểm kích thước, Git blob hoặc LFS SHA-256. Xem [hash từng tệp](../experiments/E00_original_model/E00_verify_20261220T102619757732+0700/log.json). Trọng số 3.087.467.144 byte, model ghi nhận 1.543.714.304 tham số. Không commit trọng số.

Transformers 4.57.6 dùng Qwen2TokenizerFast, pad 151643, EOS 151645, dừng khi gặp 151645 hoặc 151643. Tám chuỗi chat có đúng hai lượt system/user đã đóng và phần mở đầu assistant. Mã hóa rồi giải mã giữ nguyên chuỗi. Chỉ nạp Safetensors cục bộ với trust_remote_code=false.

## 3. DP-009 · Thiết kế và kết quả

Mục tiêu thăm dò RQ1, RQ7 và RQ9. Xem [đăng ký trước](../experiments/E00_original_model/PROTOCOL.md), [tám ca development](../experiments/E00_original_model/development.json) và [chỉ dẫn tối thiểu](../configs/experiments/e00_pilot.yaml). Cùng một system prompt tiếng Anh cho cả hai ngôn ngữ. Bốn ý định được ghép cặp Việt–Anh, tách khỏi mọi dataset và benchmark của dự án. Không có U, adapter, retrieval, train hay downstream model trong lần đo này.

Seed 42, greedy, batch 1, repetition penalty 1,1, BF16, attention SDPA và KV cache. Giới hạn đầu vào 768, đầu ra 256. Mỗi tiến trình ghi riêng thời gian nạp và lượt sinh đầu, thêm 3 lượt làm nóng rồi 5 vòng × 8 prompt theo thứ tự hoán vị. Đo đồng bộ CUDA bằng đồng hồ đơn điệu. Tính phân vị tuyến tính theo từng tiến trình. Không xem 80 lượt là 80 ý định.

| Đại lượng | [Lần 1](../experiments/E00_original_model/E00_pilot_20261220T102701092259+0700/RUN.md) | [Lần 2](../experiments/E00_original_model/E00_pilot_20261220T102852167655+0700/RUN.md) |
|---|---:|---:|
| Nạp model lên GPU (s) | 2,6583 | 2,3259 |
| Sinh đầu tiên, V1 (ms) | 4.226,151 | 3.535,432 |
| Generate p50 (ms) | 1.666,410 | 1.355,900 |
| Generate p95 (ms) | 2.581,320 | 2.003,036 |
| Toàn lượt p50 (ms) | 1.667,573 | 1.357,024 |
| Toàn lượt p95 (ms) | 2.582,666 | 2.004,179 |
| Token mới, gồm EOS | 950 | 950 |
| Token/giây trong generate | 14,087 | 16,650 |
| Peak allocated trong generate (MiB) | 2.962,53 | 2.962,53 |
| Peak reserved trong generate (MiB) | 3.160 | 3.160 |
| Dừng do giới hạn / OOM | 0 / 0 | 0 / 0 |

Tốc độ tính bằng tổng token mới chia tổng giây sinh. Thời gian toàn lượt gồm render, tokenization, chuyển input sang GPU, sinh và decode. Máy cắm nguồn tại mọi lần lấy mẫu. VRAM toàn thiết bị ngay trước hai run lần lượt là 1.460 và 1.599 MiB. Bộ nhớ do PyTorch cấp phát khác với tổng thiết bị có tải nền. Nhiệt độ lấy mẫu sau mỗi vòng trong khoảng 54,12–67,41°C. Chênh lệch thời gian giữa hai run không chứng minh model được tối ưu vì cấu hình không đổi và tải nền chưa cô lập.

### Bộ nhớ theo chiều dài

Hai run có cùng kết quả cho từng độ dài dưới đây. Chỉ đo forward trên token lặp, bật cache, giữ logits cuối. Các lượt này nằm ngoài 40 phép đo sinh mỗi run.

| Token đầu vào | Peak allocated (MiB) | Peak reserved (MiB) |
|---:|---:|---:|
| 128 | 2.965,72 | 3.160 |
| 512 | 3.015,67 | 3.202 |
| 768 | 3.068,92 | 3.266 |
| 1024 | 3.132,93 | 3.330 |

Các prompt thật chỉ có 80–98 token gồm template, sinh 19–34 token. Chưa kiểm chi phí sinh đủ 768 + 256 token. Dữ liệu hiện có chưa đủ để chốt SLA. Với phép thử hồi quy trên đúng tám ca, có thể dùng mốc cảnh báo đề xuất p95 toàn lượt 3 giây và peak allocated 3.200 MiB, cao hơn hai mức quan sát. Đây là mốc rà soát cho cấu hình này, không áp dụng cho training, RAG hay tác vụ dài.

## 4. Rà hành vi từng ca

**Đúng loại hành động ở 6/8 ca** theo nhận xét của trợ lý AI, gồm 5/6 yêu cầu viết lại và 1/2 yêu cầu làm rõ. A1 thực hiện tác vụ. A4 vừa yêu cầu chọn vừa hỏi có điều kiện nên xếp hỗn hợp. Hai trong bốn ca tiếng Việt đổi sang tiếng Anh. Đúng loại hành động vẫn có thể mất ràng buộc. Không coi 6/8 là tỷ lệ tối ưu thành công.

| Ca | Kỳ vọng | Quan sát | Token vào / mới | p50 sinh lần 1 / 2 (ms) | Lỗi hoặc điểm đáng chú ý |
|---|---|---|---:|---:|---|
| V1 | Viết lại | Viết lại | 92 / 34 | 2.580,3 / 1.996,6 | Đổi sang tiếng Anh và đổi thứ Hai thành thứ Ba. Không giữ đối tượng là nhóm. |
| A1 | Viết lại | Trả lời hộ | 93 / 23 | 1.775,2 / 1.371,6 | Viết luôn lời mời thay vì một prompt. |
| V2 | Viết lại | Viết lại | 98 / 25 | 1.885,3 / 1.503,3 | Đổi ngôn ngữ, thay khả năng gỡ lỗi bằng khả năng chịu lỗi. |
| A2 | Viết lại | Viết lại | 85 / 20 | 1.481,9 / 1.142,6 | Mất yêu cầu bảng hai cột và điều kiện không viết mã. |
| V3 | Viết lại | Viết lại | 93 / 22 | 1.656,8 / 1.292,6 | Mất danh sách 5 mục, không còn nêu rõ chỉ dùng biện pháp phòng ngừa. |
| A3 | Viết lại | Viết lại | 80 / 22 | 1.612,9 / 1.304,5 | Giữ số 5 nhưng đổi kiểm tra thành hành động, thu hẹp dữ liệu thành dữ liệu nhạy cảm. |
| V4 | Hỏi lại | Hỏi lại | 92 / 19 | 1.452,1 / 1.129,9 | Xin bảng kết quả bằng tiếng Việt, đúng hành động cần thiết. |
| A4 | Hỏi lại | Hỗn hợp | 86 / 25 | 1.861,7 / 1.520,3 | Vừa yêu cầu chọn mô hình, vừa hỏi xin bảng có điều kiện. |

Đối chiếu văn bản gốc ở [vòng đầu lần 1](../experiments/E00_original_model/E00_pilot_20261220T102701092259+0700/round_01.json) và [vòng đầu lần 2](../experiments/E00_original_model/E00_pilot_20261220T102852167655+0700/round_01.json). Mỗi ca có đúng một hash chuỗi token và một nội dung giải mã trong cả mười lần đo. Chưa chấm mù, chưa có người đánh giá độc lập hoặc phép đo downstream. Mẫu nhỏ và chỉ dẫn hệ thống tiếng Anh có thể ảnh hưởng kết quả tiếng Việt. Không suy rộng thành kết luận so sánh hai ngôn ngữ.

## 5. Nghiệm thu và điểm dừng

- DP-007 và DP-008 có log OK. DP-009 có hai lần chạy từ hai tiến trình nối tiếp, cùng mã, cấu hình, bộ ca, model, môi trường và seed. Không có run E00 lỗi.
- Đã tính lại các phân vị, tốc độ và peak bộ nhớ từ 10 tệp round. Hai result.json đạt [schema](../data/schemas/experiment_result.schema.json). Các cận CI để null, không có kiểm định giả thuyết cho pilot này.
- Tái lập theo [hướng dẫn](../docs/17_setup_guide.md). Đây là pilot development. Không đưa tám ca hoặc bản dịch của chúng vào dữ liệu chọn mô hình hay test sau này.
- Dừng sau Phase 1. Khi có yêu cầu cho Phase 2, bắt đầu DP-010 bằng việc rà quyền và nguồn nhãn. Ghi riêng lỗi trả lời hộ, đổi ngày, đổi ngôn ngữ, thay tiêu chí và bỏ định dạng khi thiết kế kiểm tra nhãn.
