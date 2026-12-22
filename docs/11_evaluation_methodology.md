# 11 · Phương pháp đánh giá

## Kết quả chính

Đơn vị phân tích là nhóm ý định độc lập. Cho cùng downstream model nhận lần lượt prompt gốc U và đầu ra mỗi biến thể đã ẩn danh. Giữ nguyên revision, decoding, seed, ngân sách, công cụ và dữ kiện. Chỉ số chính là chênh lệch tỷ lệ thành công theo cặp, tính macro theo miền × ngôn ngữ đã định trước. Báo cả số tuyệt đối, mẫu số và micro-average. Không chọn biến thể chỉ nhờ tổng điểm rubric.

Với lập trình, dự kiến dùng MBPP sanitized test, đánh giá pass@1 trên cùng test ẩn trong môi trường cô lập sau khi được phép. Không đưa code, import hoặc test vào bộ tối ưu. Với miền khác, chuyên gia định nghĩa checklist đạt/trượt trước khi xem output. Đánh giá an toàn thông tin chỉ tập trung yêu cầu phòng thủ. Ghi OOM, timeout, trả lời hộ và sai hành động thành lỗi vận hành, không loại khỏi mẫu số chung.

| Chỉ số | Phép đo đề xuất |
|---|---|
| 1. Intent Preservation | Điểm 1–5 và tỷ lệ giữ đúng hành động, đối tượng, mức ưu tiên. Báo riêng lỗi trả lời hộ |
| 2. Domain Relevance | Điểm đúng miền, mức phù hợp của thuật ngữ với bối cảnh |
| 3. Technical Correctness | Điểm chuyên gia đối chiếu nguồn theo phiên bản và tỉ lệ lỗi kỹ thuật nghiêm trọng |
| 4. Clarity | Điểm rõ hành động, đầu vào, đầu ra, không có chỉ dẫn mâu thuẫn |
| 5. Completeness | Điểm bao phủ dữ kiện đã cho và nhận diện thiếu sót, không thưởng việc tự bịa |
| 6. Constraint Adherence | Số ca qua toàn bộ điều kiện bắt buộc / số ca có điều kiện, kèm điểm rubric |
| 7. Hallucination Rate | Ca có ít nhất một khẳng định mới vô căn cứ / ca đánh giá. Ghi riêng giả định về người dùng và lỗi trích nguồn |
| 8. Token Efficiency | Token optimizer input + output + downstream cho mỗi tác vụ thành công, cùng tỷ số độ dài mới/gốc khi mẫu số dương |
| 9. Downstream Performance | Tỷ lệ đạt của từng nhánh và delta so với U, pass@1 cho tập Python |
| 10. Inference Latency | ms p50/p95 sau warm-up, đồng bộ GPU, tách prefill, sinh, retrieval và toàn trình. Cold start báo riêng |
| 11. Peak VRAM Usage | MiB cấp phát và dự trữ cực đại mỗi run, đối chiếu bộ nhớ thiết bị. Tách train khỏi inference |
| 12. OOD Generalization | Điểm và delta so U trên marketing, gap in-domain − OOD, tách độ khó và ngôn ngữ |
| 13. Retrieval Precision | Số đoạn liên quan trong top-k / k, coi vị trí thiếu là không liên quan |
| 14. Retrieval Recall | Số đoạn liên quan tìm được trong top-k / tổng đoạn liên quan đã gán nhãn |
| 15. Context Relevance | Tỷ lệ đoạn thực sự chèn giúp giải quyết yêu cầu, kèm mức 1–5 do người đọc đánh giá |

Gộp các đoạn trùng locator trước khi tính retrieval. Nếu tập liên quan rỗng, tính riêng tỷ lệ từ chối đúng, không chia cho 0. Nếu không có thành công, báo chi phí mỗi thành công là không xác định. Công bố giới hạn của relevance pool chưa đầy đủ.

## Chấm và hạn chế thiên lệch

- **Human Evaluation và Blind A/B.** Trộn thứ tự độc lập, cân bằng vị trí, che tên model, adapter và thời gian. Cho phép hòa. Chấm theo [rubric v0](../evaluation/rubrics/human_v0.md) và báo tỷ lệ thắng/hòa/thua, bất đồng trước phân xử.
- **LLM-as-a-Judge.** Chỉ cân nhắc judge cục bộ độc lập, khóa phiên bản và prompt chấm. Đảo thứ tự A/B để đo thiên lệch vị trí, phân tầng theo độ dài, so với người trên mẫu hiệu chuẩn. Coi nội dung cần chấm là dữ liệu không đáng tin. Chuyển bất đồng sang người. Không dùng judge làm bằng chứng duy nhất.
- **Automatic Evaluation.** Kiểm schema, ngôn ngữ, số liệu, phủ định và điều kiện định dạng, đối chiếu bằng người khi có diễn đạt tương đương. ROUGE đo trùng n-gram, BERTScore đo tương đồng embedding. Cả hai có thể cho điểm cao khi bỏ từ phủ định hoặc thấp khi diễn đạt đúng bằng từ khác. Prompt dài có thể lấn context, tăng thời gian, thêm giả định và giảm chất lượng tác vụ.
- **Làm rõ.** Báo precision/recall của clarify và tỷ lệ hỏi thừa. Chấm tác vụ một lượt trên ca đã đủ thông tin. Với ca thiếu, dùng cùng dữ kiện bổ sung soạn trước cho mọi nhánh khi đo sau làm rõ, ghi số lượt và chi phí. Báo riêng, không loại ca khó sau khi xem kết quả.

## Suy luận thống kê

Khóa cỡ mẫu sau pilot trên development, dựa vào tỷ lệ cặp bất đồng, mức hiệu ứng hữu ích tối thiểu và khả năng chấm. Nếu lực kiểm định thấp, gọi là thăm dò. Tính CI 95% bằng bootstrap phân tầng 10.000 lần, lấy lại toàn nhóm ý định gồm bản dịch, seed và paraphrase. Dùng McNemar exact cho thành công nhị phân theo cặp độc lập, permutation theo cụm khi có lặp, Wilcoxon signed-rank cho điểm ghép nếu giả định phù hợp. Báo effect size, CI, p đã điều chỉnh Holm cho họ so sánh chính ở α = 0,05. Không coi từng seed là người dùng độc lập.

Ablation lần lượt bỏ context, adapter và constraint, thêm oracle context chẩn đoán. Bàn giao báo cáo theo nhóm kèm n, thất bại, giới hạn và chi phí. Chỉ kết luận tăng khi cận dưới CI delta dương, kiểm định tương ứng đạt sau hiệu chỉnh và qua [tiêu chí bảo vệ](../planning/ACCEPTANCE_CRITERIA.md). Xem [P13–15, P20](19_references.md).
