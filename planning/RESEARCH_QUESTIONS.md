# Câu hỏi và giả thuyết nghiên cứu

Chưa có kết quả. Các ngưỡng sau là đề xuất trước pilot. Xem [cổng ra quyết định](ACCEPTANCE_CRITERIA.md), [ma trận](EXPERIMENT_MATRIX.md) và [thống kê](../docs/11_evaluation_methodology.md). U là yêu cầu nguyên văn. Khi dùng cụm “cổng chung”, áp dụng CI, hiệu chỉnh phép thử và bảo toàn ý định như đã định.

## RQ1 · Model 1,5B có tối ưu được prompt một cách hữu ích không?

- **Giả thuyết.** Qwen gốc có thể viết lại mà vẫn giữ mục tiêu tốt hơn mức tối thiểu.
- **Biến độc lập.** Đường đi U hoặc E00
- **Biến phụ thuộc.** Thành công tác vụ, đúng hành động, giữ ý định
- **Kiểm soát.** Cùng input, tiêu chí, executor và ngân sách downstream
- **Chỉ số.** Delta thành công, tỷ lệ viết thay vì trả lời, điểm intent
- **Dữ liệu cần.** Tập vi/en đủ và thiếu dữ kiện trong các miền MVP
- **Nhiễu cần xét.** Prompt gốc đã tốt, năng lực downstream, độ khó
- **Tiêu chí ủng hộ.** E00 tăng thành công so U theo cổng chung, đạt ngưỡng intent, báo cả tỷ lệ trả lời nhầm.

## RQ2 · SFT có cải thiện so với chỉ Prompt Engineering?

- **Giả thuyết.** Adapter học quy tắc hỏi lại và giữ ràng buộc ổn định hơn ví dụ trong context.
- **Biến độc lập.** E01, E02 và E02 với template E01
- **Biến phụ thuộc.** Chất lượng prompt và thành công tác vụ
- **Kiểm soát.** Cùng model, precision, validation, giới hạn token, không RAG
- **Chỉ số.** Tỷ lệ qua ràng buộc, clarify F1, delta downstream
- **Dữ liệu cần.** Cặp đã duyệt và test độc lập cân bằng hành động
- **Nhiễu cần xét.** Khác template, số mẫu nhìn thấy, prompt dài
- **Tiêu chí ủng hộ.** E02 vượt E01 trên tác vụ cuối, kiểm lại hiệu ứng khi cố định template, qua cổng intent.

## RQ3 · RAG có tăng độ đúng kỹ thuật trong miền?

- **Giả thuyết.** Bằng chứng truy xuất giảm thuật ngữ sai và giả định vô căn cứ.
- **Biến độc lập.** E03 so E00, E04 so E02
- **Biến phụ thuộc.** Điểm kỹ thuật, độ tin cậy nguồn
- **Kiểm soát.** Cùng adapter trong cặp, corpus đóng băng, cùng input budget
- **Chỉ số.** Delta correctness, hallucination, Precision@3, Recall@3
- **Dữ liệu cần.** Câu hỏi kỹ thuật có nguồn chuẩn, ca không có bằng chứng và relevance pool
- **Nhiễu cần xét.** Phiên bản tài liệu, tỷ lệ no-hit, cắt context
- **Tiêu chí ủng hộ.** Cận dưới CI chênh điểm kỹ thuật dương, không tăng lỗi nghiêm trọng, báo tác vụ cuối.

## RQ4 · QLoRA kết hợp RAG có vượt từng phương pháp riêng lẻ?

- **Giả thuyết.** Học hành vi giúp dùng evidence đúng lúc.
- **Biến độc lập.** Adapter bật/tắt × retrieval bật/tắt
- **Biến phụ thuộc.** Thành công, an toàn và chi phí
- **Kiểm soát.** E00/E02/E03/E04 cùng chỉ dẫn, precision, checkpoint tương ứng và snapshot
- **Chỉ số.** E04−E02, E04−E03, tương tác 2 × 2, p95
- **Dữ liệu cần.** Test kỹ thuật cùng nhóm cho cả bốn nhánh
- **Nhiễu cần xét.** Lệch context train/inference, trần điểm, nhiều phép thử
- **Tiêu chí ủng hộ.** Cả hai delta chính vượt 0 theo kiểm định hiệu chỉnh, qua cổng intent. Kết luận tương tác riêng.

## RQ5 · Có chuyển được sang miền nghề nghiệp chưa thấy?

- **Giả thuyết.** Quy tắc viết lại tổng quát có thể giữ lợi ích trên marketing.
- **Biến độc lập.** In-domain so OOD, nhánh chọn trên validation so U
- **Biến phụ thuộc.** Khả năng chuyển giao và lỗi đổi mục tiêu
- **Kiểm soát.** Không dùng marketing cho train, template, chọn model hoặc index. Ghép độ khó và ngôn ngữ
- **Chỉ số.** Delta OOD, gap giữa miền, intent và lỗi cứng
- **Dữ liệu cần.** Marketing niêm phong và test MVP tương ứng
- **Nhiễu cần xét.** Pretraining không rõ, khác chuyên gia và phân phối độ khó
- **Tiêu chí ủng hộ.** Cận dưới CI delta OOD so U trên −5 điểm phần trăm, qua cổng intent. Chỉ nói cải thiện nếu CI trên 0.

## RQ6 · Prompt được tối ưu có cải thiện hiệu suất tác vụ cuối?

- **Giả thuyết.** Bản được chọn trên validation giúp executor hoàn thành nhiều ca hơn prompt gốc.
- **Biến độc lập.** U so biến thể khóa trước test
- **Biến phụ thuộc.** Đạt hay trượt tác vụ ẩn
- **Kiểm soát.** Cùng revision downstream, test, seed, ngân sách và quyền công cụ
- **Chỉ số.** Delta ghép cặp, pass@1, tỷ lệ qua checklist
- **Dữ liệu cần.** MBPP sanitized test và checklist theo miền
- **Nhiễu cần xét.** Nhiễm pretraining, test chưa đầy đủ, độ mạnh executor
- **Tiêu chí ủng hộ.** Delta macro dương qua cổng thống kê, công bố riêng Python và từng miền.

## RQ7 · Chất lượng đổi lấy độ trễ, token và phần cứng ra sao?

- **Giả thuyết.** Có cấu hình cải thiện chất lượng trong ngân sách máy cá nhân.
- **Biến độc lập.** Nhánh E00–E04, k, độ dài và precision trong ablation riêng
- **Biến phụ thuộc.** Tài nguyên và mức thành công
- **Kiểm soát.** Nguồn điện, tải nền, warm-up, batch, ca và trạng thái cache
- **Chỉ số.** p50/p95, token mỗi ca đạt, peak MiB, OOM, điểm rubric
- **Dữ liệu cần.** Replay ca ngắn, dài, vi/en và no-hit
- **Nhiễu cần xét.** Thermal throttling, cache và chạy cùng downstream
- **Tiêu chí ủng hộ.** Xác định được phương án không bị lấn át, không OOM, đạt ngân sách chốt sau M1 và qua cổng chất lượng.

## RQ8 · Model nhỏ có giữ ý định khi thêm thuật ngữ chuyên môn?

- **Giả thuyết.** Grounding đúng nguồn có thể tăng tính phù hợp mà không giảm intent đáng kể.
- **Biến độc lập.** E03/E00 và E04/E02, có hoặc thiếu bằng chứng
- **Biến phụ thuộc.** Giữ ý định, ràng buộc và chuyên môn
- **Kiểm soát.** Cặp cùng input và adapter, chấm mù theo cùng rubric
- **Chỉ số.** Tỷ lệ giữ ý định, điểm relevance, tỷ lệ thêm giả định
- **Dữ liệu cần.** Ca có phủ định, phiên bản, giới hạn, yêu cầu mơ hồ
- **Nhiễu cần xét.** Người chấm thích văn phong chuyên gia, nguồn xung đột
- **Tiêu chí ủng hộ.** Cận dưới CI intent trên −2 điểm phần trăm, relevance tăng có CI dương, không phát sinh lỗi cứng nghiêm trọng.

## RQ9 · Hiệu quả tiếng Việt khác tiếng Anh như thế nào?

- **Giả thuyết.** Mức lợi ích giữa hai ngôn ngữ có thể tương đương trong biên định trước.
- **Biến độc lập.** Ngôn ngữ trong cặp cùng ý định
- **Biến phụ thuộc.** Chênh mức cải thiện và chi phí token
- **Kiểm soát.** Cùng nhánh, người duyệt song ngữ, độ khó, thứ tự cân bằng
- **Chỉ số.** Chênh delta downstream vi−en, token, clarify F1
- **Dữ liệu cần.** Cặp dịch hai chiều do người rà, cùng group_id
- **Nhiễu cần xét.** Dịch sát chữ, tokenizer, năng lực tiếng Việt của executor
- **Tiêu chí ủng hộ.** Đề xuất tương đương khi toàn bộ CI 95% của chênh delta nằm trong ±5 điểm phần trăm. Nếu chưa đủ, nêu chưa xác định.

## RQ10 · Adapter chuyên miền có vượt adapter chung?

- **Giả thuyết.** Chuyên môn hóa có thể cải thiện trong miền nhưng làm giảm chuyển giao.
- **Biến độc lập.** E05 chuyên miền so E02 chung, route theo nhãn chuẩn
- **Biến phụ thuộc.** Thành công nội miền và suy giảm chéo miền
- **Kiểm soát.** Cùng rank, base, số token train, số bước, không RAG. Báo tổng chi phí nhiều adapter
- **Chỉ số.** Delta từng miền, macro, lỗi route, VRAM chuyển adapter
- **Dữ liệu cần.** Train được cấp quyền theo từng miền và test độc lập
- **Nhiễu cần xét.** Khác số lượng mẫu duy nhất, thiên lệch routing và nhiều adapter
- **Tiêu chí ủng hộ.** Macro nội miền tăng qua cổng thống kê và intent, báo riêng tổn thất chéo miền và tổng chi phí. Sau MVP.
