# E00 · Kiểm tra lặp lại · E00_pilot_20261220T102852167655+0700

[Đăng ký trước](../PROTOCOL.md) · [Log máy](log.json) · [Kết quả](result.json) · [Phân tích chung](../../../reports/PHASE_01_BASELINE_REPORT.md)

## Thiết kế

RQ1, RQ7, RQ9. Kiểm tra liệu Qwen gốc có viết lại hoặc hỏi lại đúng lúc trên các ca development và có chạy ổn định trong VRAM hiện có. Đối chiếu với [lần 1](../E00_pilot_20261220T102701092259+0700/RUN.md) bằng hash chuỗi token theo mã ca. Chưa thử U, adapter, corpus, retrieval hoặc downstream. Chưa có giả thuyết xác nhận thống kê.

| Thuộc tính | Giá trị |
|---|---|
| Model, tokenizer | Qwen/Qwen2.5-1.5B-Instruct · `989aa7980e4cf806f80c7fef2b1adb7bc71aa306` |
| Dữ liệu | dev-v1, 8 prompt, 4 ý định, không split. SHA-256 `e681c07e352b37c728c70cbba229d568786bd0fe61929c3ae1f7bcb434ba122a` |
| Mã | [e00.py](../../../scripts/inference/e00.py) · SHA-256 `9e38d0e09ce85b301ba0060c7895d2fec51ab95f5c577ce2e0355a71f7cdad17` |
| Cấu hình | [YAML](../../../configs/experiments/e00_pilot.yaml) và hai tham chiếu. SHA-256 tổng hợp `a0269b5e745af5f73551c24253006be0aa6ac51d86ea19079a7ba2dc59a20a40` |
| Môi trường | [Lock](../../../requirements/phase01-win-py311.lock) · SHA-256 `f7694bdc042ea289c392e6be7774dac9059f26080505989b7186ea4cbd003b5a` |
| Thiết bị | Windows 11, RTX 5050 Laptop, driver 621.47, torch 2.8.0+cu128, nguồn AC |
| Sinh | BF16, SDPA, batch 1, seed 42, greedy, penalty 1,1, tối đa 768 token vào và 256 mới |
| Đánh giá | pilot-action-v1 theo protocol. Đọc từng output, không dùng thang tổng. Kết thúc khi EOS hoặc chạm trần |

## Quan sát

2026-12-20T10:28:52+07:00 → 2026-12-20T10:30:30+07:00, trạng thái **OK**. Không huấn luyện. Nạp model 2,3259 giây. Lượt sinh đầu 3.535,432 ms, sau đó 3 lượt warm-up. Đo 40 lượt trong 5 vòng, p50 1.355,900 ms và p95 2.003,036 ms cho generate. Tổng 950 token mới, 16,650 token/giây, peak allocated 2.962,53 MiB, reserved 3.160 MiB. Không gặp OOM hoặc chạm trần.

Tám ca ổn định về token giữa năm vòng. A1 trả lời hộ, V1 và V2 đổi ngôn ngữ lẫn nội dung. Có thể tái lập baseline kỹ thuật, chưa xác minh được tác dụng downstream. Không tính CI từ các lượt lặp. Nhiệt độ và bộ nhớ thiết bị theo từng vòng có trong log.

## Tái lập

Từ thư mục gốc làm theo [hướng dẫn máy](../../../docs/17_setup_guide.md), chạy `.\.venv\Scripts\python.exe -X utf8 scripts/inference/e00.py pilot` sau hardware và verify. Dùng một tiến trình mới cho lần lặp, giữ nguyên [ca development](../development.json). Đối chiếu [vòng 1](round_01.json), [vòng 2](round_02.json), [vòng 3](round_03.json), [vòng 4](round_04.json), [vòng 5](round_05.json) theo case_id. Repo chưa commit nên mã được nhận diện bằng SHA-256 ở trên.
