# Kết quả fine-tuning Qwen · 22/12/2026

Em đã hoàn thành một epoch fine-tuning Qwen2.5-1.5B-Instruct trên 23.742 mẫu Việt–Anh để mô hình viết lại prompt hoặc hỏi làm rõ khi thiếu thông tin. Em sử dụng Supervised Fine-Tuning (SFT) kết hợp QLoRA trên GPU RTX 5050 Laptop 8 GB. Mô hình giữ nguyên trọng số gốc và chỉ cập nhật 4.358.144 tham số LoRA.

Em đánh giá bốn lần trên cùng 2.968 mẫu validation. Checkpoint cuối ở bước 1.484 có validation loss thấp nhất, đạt 0,0544 so với 0,2538 ở mốc 25% epoch. Mức giảm 78,56% phản ánh khả năng dự đoán token trong câu trả lời mẫu. Cần chấm đầu ra riêng để kết luận mức cải thiện so với Qwen gốc.

Sau huấn luyện, em áp dụng KV cache tĩnh và CUDA Graphs. Trên 8 prompt đo 2 lần mỗi cấu hình sau khi làm nóng, thời gian phản hồi trung bình giảm từ 4,32 giây xuống 0,98 giây và tốc độ sinh tăng từ 10,79 lên 47,80 token/giây. Cả 16 lượt đều giữ nguyên chuỗi token so với Transformers generate trên cùng checkpoint.

## Kỹ thuật đã áp dụng

| Kỹ thuật | Cách áp dụng |
|---|---|
| SFT song ngữ | Chỉ tính loss trên phần phản hồi mẫu của assistant và token kết thúc. Bỏ qua phần đề bài và phần đệm. |
| QLoRA | Lượng tử hóa các lớp tuyến tính của base ở 4-bit NF4 với double quantization. Tính toán bằng BF16. LoRA rank 16, alpha 32, dropout 0,05 trên bốn phép chiếu Q, K, V, O của attention. |
| Tối ưu bộ nhớ và tốc độ | Dùng gradient checkpointing và tích lũy gradient cho 16 mẫu mỗi bước, trừ bước cuối có 14 mẫu. Sau khi đo trên GPU, gom tối đa 4 mẫu mỗi lượt theo độ dài và tính loss theo khối 256 token đích. |
| Tối ưu trọng số | AdamW, cắt gradient norm ở 1, learning rate tối đa 0,0002, warmup 134 bước rồi giảm theo cosine. Giữ lịch learning rate gốc của 3 epoch và dừng sau epoch đầu theo phạm vi đã chọn. |

[Kết quả validation](../experiments/E02_sft_qlora/E02_fast_20261222T093756+0700/epoch1.md) · [Cấu hình huấn luyện](../configs/training/qlora_sft.yaml) · [Báo cáo kỹ thuật](PHASE_04_E02_START.md)
