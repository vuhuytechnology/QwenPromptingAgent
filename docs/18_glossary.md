# 18 · Thuật ngữ dùng trong nghiên cứu

| Thuật ngữ | Cách hiểu và cách kiểm tra |
|---|---|
| Prompt Engineering | Thay chỉ dẫn, context hoặc ví dụ lúc gọi, giữ nguyên trọng số. E01 kiểm riêng thay đổi này |
| Fine-tuning | Cập nhật trọng số hoặc adapter để học hành vi bền hơn, cần dữ liệu và đánh giá quên kiến thức |
| Knowledge acquisition | Thu thập và kiểm chứng tri thức có thể truy nguyên, cập nhật bằng corpus riêng |
| Behavior learning | Học khi nào giữ nguyên, hỏi lại, viết lại hoặc bỏ bằng chứng không phù hợp |
| SFT / DPO | SFT tối đa hóa xác suất đích mẫu. DPO dịch chuyển ưu tiên giữa hai phương án cùng đầu vào so với policy tham chiếu |
| PEFT, LoRA, QLoRA | PEFT là nhóm phương pháp tiết kiệm tham số. LoRA học cập nhật hạng thấp. QLoRA áp dụng adapter lên backbone lượng tử hóa |
| RAG | Chọn bằng chứng ngoài model tại thời điểm yêu cầu. Khác fine-tuning ở nơi lưu tri thức và cách cập nhật |
| Token và context window | Đơn vị của tokenizer và giới hạn tổng chuỗi. Đếm riêng cho E5 và Qwen, kể cả mốc chat |
| VRAM | Bộ nhớ trên GPU. Phân biệt tensor đang cấp phát, bộ nhớ allocator giữ lại và toàn bộ mức dùng thiết bị |
| Prompt quality | Mức giữ ý định, đầy đủ và đúng kỹ thuật theo rubric |
| Downstream performance | Tác vụ cuối có đạt tiêu chí khi model khác dùng prompt hay không. Có thể khác chiều với điểm prompt |
| OOD / leakage | OOD là miền chưa tham gia phát triển. Leakage là thông tin từ test đi vào quá trình học, chọn hoặc truy xuất |
| Ablation / baseline | Bỏ một thành phần để đo đóng góp. Baseline là đối chứng có cấu hình xác định |
| Revision / run | Phiên bản artifact bất biến và một lần chạy có cấu hình, phần cứng, dữ liệu xác định |
| CI | Khoảng tin cậy của quy trình ước lượng. Phải nêu đơn vị lấy mẫu và mức tin cậy |

Dùng các định nghĩa này khi gán nhãn và ghi [thí nghiệm](../experiments/README.md). Nếu hai người hiểu khác nhau, cập nhật rubric trước khi mở test và tăng phiên bản. Xem [phương pháp đo](11_evaluation_methodology.md) và [tài liệu gốc](19_references.md).
