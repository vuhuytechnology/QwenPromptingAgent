# 04 · Tổng quan nghiên cứu và khoảng trống

Tổng quan có định hướng cho thiết kế thí nghiệm, chưa phải systematic review. Các mã P dẫn tới [nguồn sơ cấp](19_references.md). Phân biệt kết quả trong bối cảnh bài báo với giả thuyết trên Qwen 1.5B.

| Nhánh | Ý tưởng có thể kiểm tra | Giới hạn khi chuyển sang DomainPrompt |
|---|---|---|
| In-context learning, APE, ProTeGi (P01, P02, P19) | Ví dụ và tìm kiếm chỉ dẫn có thể thay đổi hành vi mà không cập nhật trọng số. Dùng validation để chọn template E01. | Tìm chỉ dẫn chung cho một task khác với viết lại từng prompt có mục tiêu riêng. Không tìm kiếm trên test. |
| Self-Consistency, Self-Refine, CoVe (P03–05) | So sánh phương án, tự sửa, kiểm tra từng mệnh đề dựa vào nguồn. | Đa số có thể cùng sai. Tự phê bình có thể chỉ kéo dài output. Cần đối chứng cùng ngân sách. |
| Instruction following, LoRA, QLoRA, DPO (P06–09) | Học lựa chọn hành động rồi cân nhắc cặp ưu tiên. Adapter giúp tách hiệu ứng học với tri thức truy xuất. | SFT trên câu trả lời sẽ dạy nhầm nhiệm vụ. Lượng tử hóa và độ dài là biến gây nhiễu. |
| RAG, E5, M3 (P10–12) | Lập chỉ mục theo đoạn và so retrieval đa ngôn ngữ bằng relevance labels. | Nguồn sai phiên bản hoặc đoạn đúng chủ đề nhưng sai nhiệm vụ vẫn gây lỗi. |
| MBPP, judge, BERTScore, ROUGE (P13–15, P20) | Kết hợp đánh giá chương trình, so sánh mù và chỉ báo tương đồng. | Điểm văn bản cao có thể che mất một điều kiện phủ định. Benchmark công khai có nguy cơ nhiễm dữ liệu. |
| Self-Instruct, distillation, Qwen (P16–18) | Phân biệt dùng teacher tạo nhãn với huấn luyện từ phân phối đầu ra. Đo riêng tiếng Việt. | Nhãn tự sinh có thiên lệch và điều khoản riêng. Hỗ trợ ngôn ngữ không bảo đảm chuyên môn. |

## Khoảng trống cần kiểm nghiệm

Liệu một model nhỏ có thể học quy tắc giữ nguyên ý định, đặt câu hỏi và đưa kiến thức có dẫn nguồn vào yêu cầu song ngữ với chi phí hợp lý? Để trả lời, cố định downstream model và corpus, so E00–E04, phân tích riêng trường hợp retrieval gây hại.

Bàn giao ma trận ánh xạ công trình → biến tác động → nguy cơ. Chỉ chấp nhận luận điểm khi có nguồn gốc và phép kiểm soát phù hợp trong [ma trận](../planning/EXPERIMENT_MATRIX.md). Cập nhật mục này khi đổi model, lựa chọn baseline hoặc có kết quả trái giả thuyết.
