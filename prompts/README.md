# Vòng đời template

## E01 · Quyết định ngày 21/12/2026

[Bản khóa thăm dò](e01_pilot.lock.json) chọn framed_few. Dùng system zero theo ngôn ngữ, bọc mọi lượt user trong [khung v2](system/e01_frame_v2.yaml), giữ nguyên hai lượt assistant từ train P2G03 rồi P2S02. Đặt yêu cầu mới cuối cùng. Kiểm thử dựng lại prefix theo cả hai ngôn ngữ. [Kết quả và chi phí](../reports/PHASE_03_PROMPT_ENGINEERING.md) chỉ áp dụng cho 16 ca đã đo.

## E01 · e01-v1

Ngày 21/12/2026 · [Nội dung vi/en](system/e01_v1.yaml) · [Danh sách nhánh](../configs/experiments/e01.yaml) · [Giao thức](../experiments/E01_prompt_engineering/PROTOCOL.md). Mỗi ca là một lần sinh. Ngôn ngữ do bộ pilot cung cấp trước, không dùng domain, nhãn hay tiêu chí làm chỉ dẫn.

| Nhánh | So với | Yếu tố thay đổi |
|---|---|---|
| E00 | Mốc Phase 1 | System tiếng Anh tối thiểu theo [cấu hình gốc](../configs/experiments/e00_pilot.yaml) |
| zero | E00 | System mới theo ngôn ngữ của yêu cầu |
| constraint | zero | Thêm điều kiện giữ số, thứ tự, định dạng và hỏi dữ kiện thiếu |
| role | zero | Đặt vai trò biên tập viên song ngữ |
| structured | zero | Yêu cầu JSON gồm action, text |
| one | zero | Thêm một cặp lượt user và assistant P2G03 |
| few | one | Thêm P2S02 sau P2G03 để minh họa hỏi rõ |

Hai nhóm train dùng [phê duyệt giới hạn](../experiments/E01_prompt_engineering/demo_review.json) theo hash p2-rc1. Chọn bản cùng ngôn ngữ với từng yêu cầu, không trộn hai bản dịch vào một chat. Ví dụ được đọc cục bộ từ train, đối chiếu lineage và SHA-256. Xem [cách dựng](../src/domainprompt/prompting/e01.py) và [rà trùng](../experiments/E01_prompt_engineering/input_audit.json). Không cấp quyền huấn luyện hoặc đánh giá toàn bộ p2-rc1.

Mỗi biến thể cần ID, mục tiêu, ngôn ngữ, mã ví dụ từ train, hash, token và lịch sử chọn trên validation. Loại đáp án mẫu test, dữ liệu nhạy cảm và miền marketing. Xem [kế hoạch E01](../docs/07_prompt_engineering.md).
