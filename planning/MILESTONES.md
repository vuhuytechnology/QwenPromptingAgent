# Mốc bàn giao

Mỗi mốc là điều kiện kiểm tra, không phải tuyên bố kết quả. Người phụ trách là chủ dự án, cần bổ sung người duyệt độc lập cho đánh giá.

| Mốc | Tuần | Giờ | Task | Điều kiện qua mốc |
|---|---|---:|---|---|
| [M0 · Khởi tạo không gian nghiên cứu](phases/phase_00_initialization.md) | 1 | 7 | DP-001–DP-006 | Không tạo logic, weights hoặc index. Các sai lệch và quyền chưa rõ đã được ghi nhận. |
| [M1 · Baseline và phần cứng](phases/phase_01_baseline.md) | 1 | 6 | DP-007–DP-009 | Có log CUDA, decoding, peak VRAM, latency và ít nhất một ca vi/en đã duyệt. Chưa dùng test. |
| [M2 · Dataset và kiểm soát chất lượng](phases/phase_02_dataset.md) | 2 | 13 | DP-010–DP-012 | Mọi mẫu có lineage và đúng schema, không nhóm ý định giao nhau, không marketing ngoài OOD. |
| [M3 · Prompt Engineering](phases/phase_03_prompt_engineering.md) | 3 | 10 | DP-013–DP-015 | So được zero-shot và few-shot trên cùng ca, có tỷ lệ hỏi thừa, mất ý định và chi phí. [Đã đo pilot riêng](../reports/PHASE_03_PROMPT_ENGINEERING.md), chưa duyệt đánh giá chính thức. |
| [M4 · SFT với một adapter QLoRA](phases/phase_04_fine_tuning.md) | 3–4 | 15 | DP-016–DP-018 | Loss chỉ trên đích, gradient hữu hạn, adapter nạp lại được, peak VRAM đo trên máy. |
| [M5 · Knowledge base và RAG](phases/phase_05_rag.md) | 5 | 13 | DP-019–DP-021 | Truy vết đến đoạn gốc, đo retrieval vi/en và có fallback khi thiếu bằng chứng. |
| [M6 · Tích hợp E04](phases/phase_06_integration.md) | 6 | 8 | DP-022–DP-023 | Các nhánh dùng đúng revision, không lộ test hoặc PII, có trạng thái lỗi và kiểm giới hạn. |
| [M7 · Benchmark và đánh giá](phases/phase_07_evaluation.md) | 6–7 | 15 | DP-024–DP-026 | Cùng prompt, downstream, budget và rubric. Báo đủ mẫu số và trường hợp lỗi kể cả kết quả âm. |
| [M8 · Giao diện minh họa](phases/phase_08_application.md) | 7–8 | 7 | DP-027–DP-028 | Hiển thị prompt, câu hỏi và bằng chứng rõ ràng, không lưu nội dung riêng mặc định. |
| [M9 · Bàn giao nghiên cứu](phases/phase_09_deployment.md) | 8 | 8 | DP-029–DP-030 | Một môi trường sạch có thể phục hồi bundle và đối chiếu run mẫu. Không công khai dữ liệu hạn chế. |

Khi không qua mốc, ghi nguyên nhân, artifact bị ảnh hưởng và việc độc lập còn làm được trong [tiến độ](PROGRESS.md). Không thay mục tiêu dựa trên kết quả test. [Bảng task](TASKS.md) là nguồn trạng thái.
