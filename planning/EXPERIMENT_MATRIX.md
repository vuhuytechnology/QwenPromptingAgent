# Ma trận thí nghiệm

U là đối chứng không qua optimizer. Không tính U là một run Qwen viết lại. Mọi mốc chỉ là dự kiến.

| ID | Biến thể | Khác biệt | So với | RQ | Mốc |
|---|---|---|---|---|---|
| E00 | Qwen2.5-1.5B-Instruct nguyên bản | Chỉ dẫn tối thiểu, không adapter, không RAG | U | 1, 6, 7, 9 | M1 pilot, M7 test |
| E01 | Qwen + Prompt Engineering | Thay template đã chọn trên validation | E00 | 2, 6, 7, 9 | M3, M7 |
| E02 | Qwen + QLoRA SFT | Một adapter chung, chỉ dẫn E00 | E00, E01 | 2, 4, 5, 6, 7, 8, 9, 10 | M4, M7 |
| E03 | Qwen + RAG | Base với context, không adapter | E00 | 3, 4, 5, 6, 7, 8, 9 | M5, M7 |
| E04 | Qwen + QLoRA SFT + RAG | Adapter E02 và retrieval E03 | E02, E03, U | 3, 4, 5, 6, 7, 8, 9 | M6, M7 |
| E05 | Qwen + LoRA chuyên miền | Một adapter mỗi miền với nhãn miền chuẩn | E02 | 10, 7 | DEFERRED |
| E06 | Qwen + DPO | Khởi đầu từ checkpoint SFT, dùng cặp ưu tiên | E02 | 6, 7, 8 bổ sung | DEFERRED |

## Các biến phải cố định

- Base và tokenizer tại `989aa7980e4cf806f80c7fef2b1adb7bc71aa306`. Cùng precision và cùng format chat khi so nhánh chính. Một lượt, batch 1, greedy, seed 42, 768 token đầu vào kể cả context, tối đa 256 token sinh. Ablation khác ngân sách phải ghi nhãn riêng.
- Dùng một test manifest, thứ tự đã ngẫu nhiên hóa theo seed, group_id, rubric v0 và một downstream model có revision cố định. Lưu riêng cấu hình executor. Không cho executor biết nhánh.
- Cùng máy, driver, chế độ nguồn, warm-up và phép đo VRAM. Tách cold start, retrieval và latency toàn trình. Mỗi cặp RAG dùng đúng một corpus hash, encoder, index, k và ngưỡng fallback. Cặp so adapter giữ nguyên retrieval nếu có.
- Kiểm nhiễu bằng so 4-bit không adapter, template E01 với/không adapter, no-context và oracle context. Chọn một biến thể duy nhất từ validation cho OOD chính. Ghi rõ nếu RQ5 dùng nhánh khác để thăm dò.
- E06 chỉ thay bằng bước preference sau SFT, lưu reference và nguồn của cặp, kiểm chi phí bổ sung. Không tính kết quả sau MVP vào kết luận MVP.

Cần điền phiên bản còn thiếu trong [cấu hình](../configs/experiments/comparison.yaml) trước test. [Câu hỏi](RESEARCH_QUESTIONS.md), [protocol](../docs/12_experiment_design.md) và [phiếu run](../experiments/EXPERIMENT_TEMPLATE.md) là căn cứ đối chiếu.
