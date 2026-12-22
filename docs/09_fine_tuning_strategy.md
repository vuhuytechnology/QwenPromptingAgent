# 09 · Chiến lược Fine-tuning

## Học hành vi

SFT dùng đích do người duyệt chấp nhận để học viết lại và hỏi đúng lúc. Full Fine-Tuning cập nhật toàn bộ tham số, tốn gradient và optimizer state. PEFT chỉ cập nhật tập nhỏ. Với LoRA, cố định W và học cập nhật hạng thấp ΔW = (α/r)BA. QLoRA giữ backbone lượng tử hóa và truyền gradient tới adapter. Lợi thế dự kiến là tiết kiệm bộ nhớ. Chi phí là sai số lượng tử, giải lượng tử khi tính toán và phụ thuộc kernel.

Quantization giảm số bit biểu diễn trọng số. NF4 dùng bảng mức 4-bit thiết kế cho trọng số có phân phối gần chuẩn. Double Quantization lượng tử cả hằng số lượng tử hóa theo block để giảm overhead. Compute dtype là lựa chọn riêng, cần kiểm BF16 thực tế. Không giả định mọi tensor đều 4-bit.

## Giả thuyết khởi đầu cho E02

| Tham số | Đề xuất và lý do | Rủi ro và tác động bộ nhớ |
|---|---|---|
| Backbone | 4-bit NF4, double quantization bật để tiết kiệm bộ nhớ tĩnh | So cùng base 4-bit không adapter để phát hiện nhiễu. Thử LoRA 16-bit nếu đủ VRAM |
| Rank | 16 cho một adapter chung, đủ linh hoạt để thử nhiều miền | Tăng rank tăng tham số, gradient và optimizer state. Hạ 8 khi thiếu bộ nhớ |
| Alpha | 32, hệ số α/r = 2 để kiểm độ mạnh cập nhật | Cập nhật quá mạnh làm lệch hành vi. So 16 cùng rank, ít ảnh hưởng VRAM |
| Dropout | 0,05 để thử giảm ghi nhớ mẫu | Có thể underfit tập nhỏ. So 0, không phải đòn bẩy VRAM chính |
| Learning rate | 2e-4 cho adapter mới, so 1e-4 nếu loss dao động | Theo dõi gradient norm, NaN và suy giảm năng lực |
| Learning Rate Scheduling | Warmup 3% số bước rồi cosine để giảm bước cập nhật cuối | Quá ít bước làm warmup vô nghĩa. Đối chứng constant và lưu LR từng bước |
| Epoch | Tối đa 3 lượt qua train nhằm quan sát xu hướng | Dừng sớm theo validation. Tăng thời gian và dung lượng checkpoint |
| Microbatch | 1 mẫu mỗi GPU nhằm giảm activation | Thông lượng thấp, chiều dài biến thiên gây spike |
| Gradient Accumulation | 16 microstep, batch hiệu dụng 16 mẫu trên một GPU nếu đủ batch | Không cần giữ 16 đồ thị cùng lúc. So loss theo số token đích, ghi batch cuối |
| Sequence | 1.024 token tổng gồm template, input, context và đích | Giảm còn 768 hoặc 512 trước khi đổi model. Không cắt mất nhãn hay ràng buộc |
| Gradient Checkpointing | Bật để tính lại activation khi backward, tắt KV cache trong train | Tăng thời gian, cần kiểm gradient adapter khác 0 |

Thử projection attention q, k, v, o sau khi kiểm tên module thật. Cố định seed ban đầu 42. [YAML](../configs/training/qlora_sft.yaml) là thiết kế, chưa có dataset được duyệt.

## Ngăn học sai đích

- Render system và user giống inference. Dùng prompt–completion hoặc mask đã xác minh trên token, đánh dấu prompt, context, padding bằng ignore index −100. Chỉ giữ completion assistant và EOS tương ứng. Không giả định template có sẵn vùng generation mà TRL cần cho assistant-only loss.
- Trước chạy dài, giải mã phần được tính loss cho mẫu vi/en, ca làm rõ và chuỗi dài. Loại ca mất đích, rò đáp án gốc, thiếu ràng buộc hoặc mask rỗng. Tắt packing ban đầu để kiểm ranh giới.
- Huấn luyện có ca không context, có bằng chứng và thiếu bằng chứng nếu muốn dùng chung E02/E04. Tài liệu, giới hạn và cơ chế chèn giống lúc phục vụ. Giữ nguyên adapter giữa hai nhánh, ghi rõ nếu thiết kế train có context.

## Theo dõi và bảo toàn năng lực

Ghi MLflow cục bộ theo optimizer step gồm loss bình quân token đích, LR, gradient norm, số token, tốc độ và peak VRAM. Đánh giá không gradient trên validation cố định với cùng mask mỗi phần tư epoch nếu đủ bước và ở cuối epoch. Loss train giảm trong khi loss validation tăng, sao chép mẫu hoặc giảm intent là tín hiệu overfitting. Đề xuất dừng sau hai lần kiểm liên tiếp không cải thiện, chọn checkpoint theo validation đã định trước, không chọn theo test.

Đo catastrophic forgetting bằng bộ đối chứng độc lập về làm theo chỉ dẫn, giữ nguyên ngôn ngữ và định dạng trước/sau bật adapter. Giảm LR, số epoch hoặc tăng đa dạng ca nếu suy giảm. Giữ base đóng băng để rollback. DPO dùng cặp ưu tiên cùng input và reference policy, để sau SFT khi đủ nhãn. Knowledge Distillation có thể chuyển phân phối teacher hoặc nhãn chuỗi sang student, cần kiểm chi phí, quyền và thiên lệch.

Bàn giao adapter, đường cong train/validation, mẫu lỗi đã ẩn danh và so sánh E00/E01/E02. Nghiệm thu kỹ thuật khi mask đúng, loss hữu hạn, chạy lặp được và không OOM trên cấu hình đã công bố. Hiệu quả cần [kiểm định riêng](11_evaluation_methodology.md). Tham khảo [P06–09, P18, PEFT và TRL](19_references.md).
