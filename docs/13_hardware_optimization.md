# 13 · Tối ưu trên ASUS V16

## Hiện trạng và bằng chứng

Ngày 2026-12-18, Windows 11 Home Single Language 64-bit build 26200, ASUS V16 V3607VH, Core 5 210H, RAM hiển thị 16.763.867.136 byte. `nvidia-smi` báo NVIDIA GeForce RTX 5050 Laptop GPU, compute capability 12.0, 8.151 MiB, WDDM, driver 621.47, CUDA UMD 13.5. Không tìm thấy nvcc trong PATH. Số UMD không xác nhận Toolkit cài đặt hay runtime PyTorch đang chạy.

| Bằng chứng chính thức | Điều có thể kết luận | Còn phải kiểm |
|---|---|---|
| [NVIDIA GPU](https://developer.nvidia.com/cuda-gpus) và truy vấn máy | Họ RTX 5050 thuộc CC 12.0, máy cũng báo 12.0 | Kernel cần hỗ trợ sm_120 |
| [PyTorch cu128](https://download.pytorch.org/whl/cu128/torch/) | Có torch 2.8.0+cu128 cp311 win_amd64 và Linux x86-64 | Cài, kiểm arch list, thực hiện phép toán CUDA và đồng bộ |
| [BitsAndBytes 0.48.2](https://huggingface.co/docs/bitsandbytes/v0.48.2/installation) | Bảng NVIDIA có sm120 với CUDA 12.8–12.9 trên Windows và Linux x86-64. Dòng Windows 11.8–12.6 không liệt kê sm120 | Nạp DLL, kiểm NF4 và backward trên máy, theo dõi lỗi kernel |
| [CUDA trên WSL](https://docs.nvidia.com/cuda/wsl-user-guide/index.html) | WSL2 dùng driver GPU từ Windows | Chưa xác minh distro, tài nguyên và hiệu năng WSL2 |

Bảng trên ghi căn cứ chọn phiên bản ở Phase 0. Ngày 20/12/2026, DP-007 xác nhận torch 2.8.0+cu128 nhận sm_120, BF16 native, không có sai số trên phép thử nhân ma trận đơn vị FP32/FP16/BF16. nvidia-smi báo 8.151 MiB thiết bị và PyTorch thấy 8.124 MiB. Xem [báo cáo thực đo](../reports/PHASE_01_BASELINE_REPORT.md). NF4, backward, WSL2 và training chưa được kiểm.

## Dự toán để quyết định thứ tự thử

1,54 tỷ tham số × 2 byte ≈ 3,08 GB ở 16-bit. Mốc lý tưởng 4-bit là 0,77 GB nếu mọi tham số đều nén. Trên thực tế còn embedding, scale, activation, workspace, cache, adapter và gradient. Với 28 lớp, 2 KV head, head dimension 128, KV 16-bit khoảng 2 × 28 × 2 × 128 × 2 = 28.672 byte/token/mẫu, tức khoảng 28 MiB cho 1.024 token, chưa tính overhead. Không cộng các mốc này thành cam kết vừa VRAM.

Full fine-tuning với chỉ hai moment FP32 đã cần khoảng 12,32 GB riêng cho 1,54B tham số. Ưu tiên QLoRA. Giữ chỗ cho desktop, đo GPU sau warm-up và peak theo giai đoạn. Đặt encoder ở CPU, đóng tải GPU không liên quan theo lựa chọn người dùng, không chạy đồng thời downstream lớn. Ghi nguồn điện, nhiệt, mức tiêu thụ và sự giảm xung. Tránh offload nhiều nếu RAM còn ít.

## Khi gặp OOM hoặc kernel lỗi

Ghi log và cấu hình trước khi thay đổi. Hạ chiều dài 1.024 → 768 → 512, giữ microbatch 1 và checkpointing. Sau đó giảm rank, số module hoặc cân nhắc optimizer tiết kiệm bộ nhớ. Tăng accumulation không làm nhỏ một microbatch. Mỗi thay đổi là một run khác. Nếu lỗi kernel, kiểm wheel và xung đột DLL trước khi thử WSL2 trong môi trường riêng. Không tự đổi driver hay model.

Hai lần chạy E00 đạt peak allocated 2.962,53 MiB khi sinh trên ca ngắn. Prefill riêng ở 1.024 token đạt 3.132,93 MiB. Không coi các số này là ước lượng peak khi train. Xem [thiết lập](17_setup_guide.md) và [chiến lược QLoRA](09_fine_tuning_strategy.md).
