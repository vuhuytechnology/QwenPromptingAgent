# Đóng góp cho DomainPrompt

Đọc [AGENTS](AGENTS.md), [tiến độ](planning/PROGRESS.md) và chọn một [task](planning/TASKS.md) nằm trong yêu cầu hiện tại. Phase 0 chỉ cho phép khởi tạo. Trước sửa, kiểm tra Git và ghi rõ vấn đề, phạm vi, tiêu chí đạt và bằng chứng dự kiến.

## Thay đổi tài liệu hoặc dữ liệu

Viết tiếng Việt UTF-8, bảo toàn thuật ngữ kỹ thuật. Ưu tiên liên kết tương đối, nguồn chính thức có phiên bản, chú thích rõ giả thuyết. Kiểm liên kết, bảng và cú pháp Mermaid. Khi thêm nguồn, lưu URL, revision, license, ngày, byte, SHA-256, hạn chế và mục đích. Không chỉnh raw để khớp schema. Đối chiếu metadata và trạng thái quyền trước khi duyệt.

## Thay đổi các phase sau

Dùng đúng venv và nhóm manifest. Đưa kiểm tra đơn vị và trường hợp lỗi vào cùng phạm vi thay đổi. Khi phép đo bị ảnh hưởng, tạo run mới theo [mẫu](experiments/EXPERIMENT_TEMPLATE.md) và giải thích khả năng so với baseline. Không tự động đưa số liệu từ thử nghiệm nhanh vào báo cáo chính.

Trước bàn giao, đối chiếu [tiêu chí](planning/ACCEPTANCE_CRITERIA.md), kiểm tệp bị Git bỏ qua và bí mật, cập nhật checklist, ghi điểm chưa xác minh. Chỉ commit nếu có yêu cầu. Quy ước thông điệp khi đó là Conventional Commits kèm mã DP. Không đính kèm model, dữ liệu cá nhân hoặc raw vào thay đổi.
