# 12 · Thiết kế thí nghiệm

## Đối chứng và yếu tố

U chuyển nguyên văn yêu cầu đến bộ thực hiện. E00 là Qwen chưa điều chỉnh nhận chỉ dẫn tối thiểu để làm đúng nhiệm vụ viết lại. U đo giá trị của cả bước tối ưu, E00 đo khả năng cơ sở. Không dùng một prompt trống khiến model trả lời sai nhiệm vụ rồi xem đó là baseline công bằng.

Tổ hợp E00/E02/E03/E04 là thiết kế 2 × 2 với adapter chung bật/tắt và retrieval bật/tắt. Chỉ dẫn tối thiểu, template, lượng tử hóa khi đánh giá và context budget giống nhau. Ghi so sánh 16-bit ↔ 4-bit riêng. E01 được phép đổi chỉ dẫn, giữ nguyên các yếu tố khác. Khác biệt E02–E01 là so hai gói phương pháp. Muốn cô lập đóng góp SFT khi đã có prompt tốt, thêm ablation E02 dùng đúng template E01 và so E01.

## Trình tự thực hiện sau khi được phép

1. Đo E00 thử trên development ở Phase 1, chỉ dùng ca được phép, chưa mở test. Đóng băng nhóm ý định, ràng buộc và phiên bản dữ liệu Phase 2.
2. Chọn template, checkpoint và k trên validation. Ghi số lần thử, công sức gán nhãn, chi phí xây index và cả biến thể hỏng. Không chọn bằng test.
3. Trước mở test, điền revision downstream, corpus, dữ liệu, môi trường, ngưỡng và hash cấu hình. Xếp lịch nhánh xen kẽ để giảm ảnh hưởng pin, nhiệt, cache. Cố định batch 1, greedy, 768 token input và 256 token sinh. Với ca vượt, đánh dấu để kiểm theo quy tắc chung, không cắt điều kiện.
4. Lưu mỗi run độc lập. Đo cold start, warm-up dự kiến 3 lượt và lặp đo latency ít nhất 5 lượt trên tập con cố định. Seed chính 42, tùy ngân sách lặp 43 và 44 với các bước ngẫu nhiên. Không suy diễn độc lập từ số lần lặp greedy.
5. Chấm mù trên kết quả đã khóa. Báo cáo hiệu ứng chính và tương tác (E04 − E02) − (E03 − E00), có CI. Tương tác dương cần kiểm riêng với việc E04 thắng từng nhánh đơn.

**Giới hạn.** Chi phí GPU, ngôn ngữ của downstream và độ khó giữa miền có thể làm sai so sánh. Khóa các biến theo [ma trận](../planning/EXPERIMENT_MATRIX.md), ghi ngoại lệ trước khi gộp. Bàn giao [phiếu tái lập](../experiments/EXPERIMENT_TEMPLATE.md) cùng [phương pháp chấm](11_evaluation_methodology.md).
