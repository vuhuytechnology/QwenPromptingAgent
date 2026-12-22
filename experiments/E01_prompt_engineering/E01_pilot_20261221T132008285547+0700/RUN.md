# Phiếu chạy E01_pilot_20261221T132008285547+0700

**Lượt đối chiếu, chưa dùng ví dụ train** · OK · 2026-12-21T13:20:08+07:00 đến 2026-12-21T13:23:56+07:00 · 228 giây theo đồng hồ hệ thống, độ phân giải 1 giây.

- RQ2, RQ6, RQ7, RQ9. Kiểm tra khả năng giữ yêu cầu và hành động của E01 so với E00, đo chi phí. Xem [giả thuyết, thứ tự, tiêu chí](../PROTOCOL.md), [phạm vi từng lượt](../RUN_ORDER.md) và [kế hoạch ghi trước khi sinh](plan.json).
- Qwen/Qwen2.5-1.5B-Instruct và tokenizer cùng commit `989aa7980e4cf806f80c7fef2b1adb7bc71aa306`. Safetensors, BF16, sdpa, greedy, repetition penalty 1,1, batch 1, seed 42. Giới hạn 768 token đầu vào và 256 token sinh. Không adapter, train, retrieval, index hoặc downstream.
- [Validation thử nghiệm](../pilot_validation.json), 16 ca, 8 nhóm. SHA-256 `00cff4934e04f44c9f9a61df12de4c7851f96e6a39c7a563a334f4c7ef104aec`. Mỗi nhóm gồm một bản vi và một bản en. Tất cả nhánh dùng cùng 16 ca. One và few bị chặn tại lúc khởi chạy vì chưa có quyết định cho ví dụ. Không gộp số đo với lượt chính.
- Code `ebf10ddd3171cb681380e20cc7d6a5d9f2f61f08c57f6b22b93855d3dfcb41cd`. Lock `f7694bdc042ea289c392e6be7774dac9059f26080505989b7186ea4cbd003b5a`. Phiên bản template `e01-v1`. [Log](log.json) có hash từng nhánh, tệp, thứ tự đo, thiết bị, thời gian, token, VRAM và dấu vết từng vòng. [Kết quả E00](result_E00.json) và các tệp result của E01 dùng schema chung. Trường latency_ms trong result tính thời gian generate vòng đầu. Độ trễ toàn lượt trên tập con xem trường timing.total_ms trong log.
- Windows 11 build 26200, Python 3.11.15, torch 2.8.0+cu128, Transformers 4.57.6. NVIDIA GeForce RTX 5050 Laptop GPU, 8124 MiB, sm_120, CUDA runtime 12.8, driver 621.47. Nguồn ngoài lúc bắt đầu đã kết nối. Không áp đặt chế độ hiệu năng.
- Nạp 4.3038 s. Cold 11734.998 ms. Làm nóng 1409.021 / 1468.587 / 965.881 ms. Đo 120 lượt sau warm-up. Chiều dài chat 74–195 token, peak allocated 2975.13 MiB. Vòng đầu có 1 đầu ra dừng do hết token. 10/10 tổ hợp nhánh và ca lặp có token giống nhau cả 5 lần. Không OOM. Không coi lượt lặp là quan sát chất lượng độc lập.
- Rubric v0 làm khung, áp dụng quy tắc hành động e01-pilot-action-v1. Không suy ra ý nghĩa thống kê hay điểm downstream. Không dùng đầu ra lượt này để chọn template.
- [Hướng dẫn tái kiểm](../../../reports/PHASE_03_PROMPT_ENGINEERING.md) và [thư mục run](./). Giữ nguyên tệp đã ghi, khởi tạo ID khác khi chạy lại.
