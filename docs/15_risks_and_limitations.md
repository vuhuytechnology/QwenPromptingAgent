# 15 · Rủi ro và giới hạn kết luận

Mục tiêu là phát hiện lúc nào một cải tiến có vẻ tốt nhưng không có giá trị thực. Dùng [sổ rủi ro](../planning/RISK_REGISTER.md) để phân công, theo dõi dấu hiệu và quyết định dừng.

## Độ tin cậy của phép đo

- **Sai khái niệm.** Rubric cao vì văn phong đẹp có thể che lỗi số liệu. Đặt kết quả tác vụ cuối lên trước và kiểm từng ràng buộc cứng. Tách hỏi lại đúng khỏi từ chối vô ích.
- **Nhiễu thực nghiệm.** Khác biệt quantization, template, số lượt hoặc ngân sách context có thể giải thích delta. Giữ một biến thay đổi mỗi ablation và báo cả chế độ 16-bit nếu khả thi.
- **Rò dữ liệu.** MBPP từng được công khai và có thể đã vào pretraining. Có thể kiểm trùng trong nguồn của dự án nhưng không chứng minh base chưa từng thấy đề. Dùng holdout tự viết được phép về sau và báo riêng.
- **Thiên lệch chọn mẫu.** Cặp tiếng Anh trực tiếp ít hơn mô tả card, seed tiếng Việt có thể chứa dấu vết dịch. Nếu thiếu ca độc lập, thu hẹp kết luận và báo CI thay vì nhân bản mẫu.
- **Khả năng chuyển giao.** Một laptop, một downstream model và một miền OOD không đại diện toàn bộ thiết bị, ngành hoặc ngôn ngữ. Marketing là phép thử ban đầu. Không khẳng định chuyên môn phổ quát.

## Cách ra quyết định

Trước test, khóa [tiêu chí](../planning/ACCEPTANCE_CRITERIA.md) và ghi giả định nguồn, người chấm, phần cứng. Khi phát hiện leakage, nguy cơ riêng tư hoặc sai quyền, ngừng dùng artifact liên quan, cách ly và truy các run phụ thuộc. Nếu model nhỏ không cải thiện, ghi rõ vùng thất bại và ưu tiên baseline đơn giản trong demo.

Bàn giao bảng dừng/tiếp tục theo từng rủi ro, CI, tỷ lệ lỗi và đánh giá khả năng tái lập. Không công bố kết luận khi thiếu đối chứng hay revision. Xem [thiết kế](12_experiment_design.md) và [an toàn](16_ethics_and_safety.md).
