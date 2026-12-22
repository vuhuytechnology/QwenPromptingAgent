# Phiếu E02 · E02_long_20261222T091429+0700

Đăng ký nội bộ ngày 22/12/2026 trước khi đo. DP-016 và DP-017 theo yêu cầu chia tập và bắt đầu train của chủ dự án.

| Trường | Thiết kế |
|---|---|
| RQ2 | Thử khả năng học viết lại và hỏi làm rõ qua một adapter chung. Đối chứng dự kiến E00, E01. Lượt này chỉ theo dõi khả năng tối ưu, chưa so sánh chất lượng chính thức. |
| Base và tokenizer | Qwen/Qwen2.5-1.5B-Instruct tại 989aa7980e4cf806f80c7fef2b1adb7bc71aa306. Base cục bộ đóng băng. Khởi tạo LoRA mới. |
| Dữ liệu | e02-long-v1, manifest d6fbebd36a19fc8d23e063bdaba6ca17ab8eb97a0f0537a70adb470d906ec9d8. Train 23.742, validation 2.968. Không dùng 2.968 mẫu test đã niêm phong. Bản cha long-v2-qa1-applied giữ nguyên quyền. Chưa có xác nhận con người từng nhãn. |
| Tham số | NF4 double quantization, BF16, LoRA r16 alpha 32 dropout 0,05 trên q/k/v/o, seed 42. Một mẫu mỗi lần, cộng gradient 16 lần, chia cho tổng số token đích. AdamW, LR đỉnh 0,0002, cosine, warmup 3%, clip norm 1, tối đa 3 epoch. |
| Template | System E00 và chat template gốc. Chỉ tính loss trên assistant đến hết EOS. Không packing, không cắt chuỗi, không RAG, không decoding, không dùng framed_few. |
| Thử trước | So khớp đích giải mã, backward trên cả hai ngôn ngữ và hai hành động cùng đích dài nhất. Kiểm gradient hữu hạn khác 0, peak VRAM và trạng thái base. Không cập nhật tham số trong bước thử. |
| Quyết định | Theo dõi toàn bộ validation mỗi 1/4 epoch. Chọn adapter có cross-entropy trung bình theo token đích thấp nhất. Dừng sau hai lần liên tiếp không giảm hoặc khi gặp giá trị không hữu hạn. Không chấm test, không có downstream hay rubric chính thức. |
| Phần cứng | Windows, RTX 5050 Laptop 8 GB, driver 621.47, nguồn Balanced, CUDA 12.8, Python 3.11.15. Phiên bản, mã băm mã nguồn, config và môi trường lưu theo lần chạy. |
| Theo dõi | Log JSONL cục bộ, không gửi dữ liệu. Lưu trạng thái sau bước đầu, mỗi 50 bước và sau validation. Adapter, optimizer và trạng thái RNG ở thư mục checkpoint riêng. |
| Tái lập | Dùng venv Phase 4 và lock Windows. Tạo cache bằng python -m domainprompt.training.inputs từ split đã khóa. Dùng python -m scripts.training.e02 trên workspace có thư mục đầu ra mới. |

Chưa nghiệm thu M2. Quyền SFT nội bộ chỉ cho train của phiên bản đã ghi. Tập validation dùng để theo dõi loss. DP-018, đánh giá chất lượng và công bố nằm ngoài lượt này.

## Bằng chứng khởi động

[DP-016](probe_1.json) đạt 5 lượt backward. [DP-017](attempt-12816.json) khởi động 09:17:06 UTC+7. Kiểm tra [checkpoint đầu](../../../models/checkpoints/E02_long_20261222T091429+0700/checkpoint-00001/checkpoint.json) đạt, 112 ma trận B đã thay đổi. [Trạng thái](progress.json) và [chỉ số theo bước](metrics.jsonl) được cập nhật bởi tiến trình. [Báo cáo](../../../reports/PHASE_04_E02_START.md) ghi quy trình và phạm vi đo.
