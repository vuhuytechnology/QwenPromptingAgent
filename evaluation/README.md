# Tổ chức đánh giá

metrics dành cho định nghĩa và phép đo, rubrics giữ [thang chấm v0](rubrics/human_v0.md), test_cases chỉ chứa ca độc lập được duyệt. human_evaluation và results giữ phiếu ẩn danh và đầu ra máy, Git bỏ qua.

Tách benchmark downstream khỏi nhãn huấn luyện. Báo số mẫu, CI, lỗi và phiên bản, không lấy điểm văn bản thay cho kết quả tác vụ. Xem [15 chỉ số](../docs/11_evaluation_methodology.md).
