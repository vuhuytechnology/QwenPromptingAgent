# Cổng nghiệm thu

## Hoàn tất công việc

Một task DONE cần đủ đầu ra, đối chiếu tiêu chí trong [TASKS](TASKS.md), có bằng chứng tái kiểm và không để lỗi chưa báo. Kết quả nghiên cứu âm vẫn có thể là công việc hoàn thành. Không đánh dấu đạt giả thuyết khi phép thử chưa đủ căn cứ.

- **Khởi tạo.** Đúng cây thư mục, tài liệu có nội dung, manifest khớp byte, license có trạng thái, không triển khai, không remote. Có báo cáo cuối và danh sách chưa xác minh.
- **Máy và dữ liệu.** Cần bằng chứng wheel/kernel chạy được trước baseline. Chỉ dùng mẫu có quyền, schema hợp lệ, không trùng nhóm đã biết và không marketing ngoài OOD. Không đưa MBPP vào train, prompt mẫu hoặc index.
- **Thử nghiệm.** Khóa seed, revision, budget, downstream và rubric. Cần log train/validation, kiểm mask, kiểm OOM, kiểm ngữ cảnh, đối chứng đã định và lịch sử lần lỗi. Không sửa test dựa vào output.
- **Demo và bàn giao.** Tái lập bản cục bộ, rollback có kiểm, nêu giới hạn, tách minh họa khỏi số liệu, không tiết lộ dữ liệu.

## Ngưỡng quyết định đề xuất, chưa được đo

Ưu tiên delta downstream dương với cận dưới CI 95% trên 0 và kiểm định đã hiệu chỉnh theo [protocol](../docs/11_evaluation_methodology.md). Dự kiến ngưỡng không suy giảm cho tỷ lệ giữ ý định là −2 điểm phần trăm so với đối chứng tương ứng. Dùng cận dưới CI của delta để xét. Không chấp nhận trường hợp vi phạm an toàn nghiêm trọng đã biết trong bundle demo. Với OOD, biên so với U dự kiến −5 điểm phần trăm. Khóa ngưỡng bằng pilot và mục tiêu người dùng trước DP-025. Thay đổi cần biên bản, không thay sau xem test.

Ngày 20/12/2026, sau DP-009, đề xuất mốc rà soát hồi quy cho đúng pilot ngắn E00 là p95 toàn lượt 3 giây và peak allocated khi sinh 3.200 MiB, dựa trên [hai lần đo](../reports/PHASE_01_BASELINE_REPORT.md). Chưa xác lập SLA hoặc ngân sách chung cho tác vụ dài, RAG và training. Trước khi chọn biến thể mới, chốt ngân sách theo workload tương ứng. Báo riêng từng ngôn ngữ, miền, số mẫu, CI, OOM và fallback. Khi thiếu mẫu, kết luận chưa xác định.
