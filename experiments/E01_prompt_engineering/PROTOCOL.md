# E01 · Đăng ký trước khi sinh đầu ra

21/12/2026 · DP-013–015 · Phiên bản e01-v1. Thiết kế đã chốt trước lượt đầu tiên. Mỗi run lưu dấu thời gian, hash và thông tin thiết bị. Ghi riêng lần thất bại. Không thay đổi prompt sau khi xem kết quả của cùng phiên bản.

## Câu hỏi và dữ liệu

E01 là nhánh Prompt Engineering cho RQ2, RQ6, RQ7 và RQ9. Giả thuyết thăm dò là chỉ dẫn cùng ngôn ngữ giúp giữ ý định và hành động tốt hơn E00 với chi phí đầu vào chấp nhận được. Chỉ so hành vi của bộ viết lại và chi phí. Chưa đo SFT hoặc thành công downstream.

[Validation thử nghiệm](pilot_validation.json) do Codex soạn riêng cho development gồm tám nhóm độc lập theo thiết kế, mỗi nhóm một yêu cầu Việt và Anh. Hai nhóm mỗi miền, cân bằng viết lại và hỏi rõ. Không dùng làm ví dụ, train hay benchmark. [Tiêu chí](criteria.json) ở tệp riêng, không gửi vào model. Không truy cập test, OOD, MBPP hoặc nội dung p2-rc1 chưa duyệt để đo pilot. Kết quả pilot tách khỏi nghiệm thu M2 và M3.

## Đối chứng và ablation

[Danh mục](../../configs/experiments/e01.yaml) và [nội dung](../../prompts/system/e01_v1.yaml) được ghim trước chạy. E00 giữ nguyên system Phase 1, chạy lại cùng ca trong cùng tiến trình. Zero dùng một system theo ngôn ngữ đã biết của ca. Đây là thay đổi đồng thời về ngôn ngữ và câu chữ so với E00. So từng nhánh còn lại với zero. Constraint thêm kiểm ràng buộc, role thêm vai trò, structured thêm hợp đồng JSON. One và few giữ system của zero, thêm lượt user/assistant bằng đúng ngôn ngữ của ca. One lấy bản viết lại P2G03, few thêm câu hỏi P2S02 sau P2G03. Chỉ chạy nhánh có đủ bằng chứng duyệt riêng từng dòng train tại đúng hash. Mọi nhánh bị chặn phải có tên và lý do trong log.

Giữ Qwen2.5-1.5B-Instruct cùng tokenizer revision 989aa798, dùng chat template gốc, Safetensors, BF16 và GPU 0. Không adapter, RAG, executor, truy cập mạng hoặc thực thi output. Batch 1, greedy, seed 42, penalty 1,1. Đếm toàn bộ chat, tối đa 768 token đầu vào và 256 token sinh, tổng 1.024. Dừng trước khi sinh nếu bất kỳ ca nào vượt ngân sách. Đầu ra riêng từng nhánh, không tự sửa hoặc gọi lại khi lỗi.

Tách thời gian nạp, một lượt cold và ba lượt làm nóng khỏi số chính. Vòng đầu sinh một lần cho mỗi cặp nhánh × ca. Xáo trộn thứ tự ca và nhánh theo seed, xen kẽ các nhánh theo ca. A-vi và H-en đo đủ năm vòng tính cả vòng đầu. Báo p50 và p95 nội suy trên mười lượt cùng tập con, thời gian toàn lượt gồm render, chuyển GPU, generate, decode và đồng bộ CUDA. Tính chất lượng và trung bình token trên lượt đầu của từng ca. Báo peak allocated toàn bộ lượt đo sau warm-up và tính lặp lại ID token riêng. Không coi lặp là mẫu mới.

## Quy tắc chọn

1. Đảo thứ tự và ẩn nhánh khi rà đầu ra vòng đầu. Người rà ghi hành động thực (rewrite, clarify, answer, mixed, invalid), giữ ý định và điều kiện, đúng ngôn ngữ, lỗi an toàn và nhận xét. Với JSON kiểm đúng hai khóa action, text và đối chiếu hành động thực. Hỏi thừa là hỏi trên ca đủ thông tin, gồm cả đầu ra trộn hỏi với viết lại. Trả lời hộ gồm cả trường hợp vừa trả lời vừa yêu cầu. Khi hỏi rõ, cần hỏi trúng phần thiếu, không ép nhắc lại nội dung đã có. Hành động đúng không tự động đồng nghĩa với giữ ý định.
2. Thành công trên một ca đòi hỏi đúng hành động, ý định, điều kiện, ngôn ngữ, đúng định dạng, không cắt do hết token, không trả lời hộ và không lỗi an toàn. Báo riêng các thành phần. Lần rà của Codex là nhận xét AI, không thay hai người chấm độc lập theo rubric v0. Không báo κ, kiểm định hay kết luận downstream.
3. Loại nhánh vi phạm an toàn, vượt budget, bị cắt hoặc peak allocated trên 3.200 MiB. Dùng p95 toàn lượt 3.000 ms làm mức cảnh báo theo pilot E00. Chọn ứng viên tạm thời trong các nhánh E01 có nhiều ca đạt hơn E00 và không tăng số lần trả lời hộ hoặc số ca mất ý định. Xếp ưu tiên số ca đạt cao, ít lỗi hành động, tổng số token vào và ra thấp trên vòng đầu, p95 thấp rồi tên nhánh. Không có cải thiện thì giữ E00. Không khóa E01 chính thức khi thiếu nhánh bắt buộc, M2 hoặc validation được duyệt. Không mở test để quyết định.
