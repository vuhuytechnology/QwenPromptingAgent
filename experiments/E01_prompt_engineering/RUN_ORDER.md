# E01 · Bổ sung phạm vi trước lần chạy đủ bảy nhánh

Ngày 21/12/2026, sau khi tiến trình E01_pilot_20261221T132008285547+0700 khởi chạy, chủ dự án đã [duyệt riêng bốn dòng train](demo_review.json) cho ví dụ E01 và chọn validation thử nghiệm riêng. Không sửa bất kỳ mẫu, mục tiêu chấm, template hay điều kiện đo nào. Không sử dụng validation p2-rc1. Không duyệt huấn luyện hoặc toàn bộ M2.

- Lượt đầu giữ nguyên năm nhánh không dùng ví dụ. Dùng làm đối chứng về khả năng lặp lại đầu ra trên cùng máy. Không cộng vào cỡ mẫu và không chọn template từ lượt này.
- Lượt chính chạy lại từ đầu cả bảy nhánh trong một tiến trình sau khi lượt đầu kết thúc. Chỉ dùng lượt chính để chấm ẩn nhánh theo [protocol](PROTOCOL.md). So mã băm token của 80 đầu ra chung ở vòng đầu hai lượt. Tổng hợp tách biệt chi phí của từng lần chạy.
- Chốt ứng viên theo quy tắc đã đăng ký trên validation thử nghiệm. Mốc M2 và việc đưa template vào thí nghiệm chính thức vẫn cần duyệt.
