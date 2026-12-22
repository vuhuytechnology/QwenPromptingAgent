# Lộ trình tám tuần

Mốc tương đối dành cho một sinh viên làm bán thời gian. Tổng 102 giờ làm việc ước tính, không coi thời gian máy tự chạy là giờ công. Hai phase của tuần 1 đã hoàn tất. Xem [số liệu E00](reports/PHASE_01_BASELINE_REPORT.md). Tuần 2 có [bản dữ liệu chờ review](reports/PHASE_02_DATASET_REPORT.md). Đã thực hiện [pilot Phase 3](reports/PHASE_03_PROMPT_ENGINEERING.md) trên tập riêng. Từ Phase 4 vẫn là dự kiến.

| Tuần | Phạm vi và ID | Giờ | Sản phẩm có thể kiểm |
|---|---|---:|---|
| 1 | P0 DP-001–006 (7 giờ), P1 DP-007–009 (6 giờ) | 13 | Kho nguồn, kiểm kê và baseline phần cứng khi được phép |
| 2 | P2 DP-010–012 | 13 | Manifest được duyệt, nhóm ý định, test và OOD khóa |
| 3 | P3 DP-013–015 (10 giờ), P4 DP-016 (3 giờ) | 13 | E01 được chọn và kiểm loss mask |
| 4 | P4 DP-017–018 | 12 | Một adapter, đường cong và đánh giá quên |
| 5 | P5 DP-019–021 | 13 | Index có nguồn, E03 và chỉ số retrieval |
| 6 | P6 DP-022–023 (8 giờ), P7 DP-024 (5 giờ) | 13 | E04, kiểm fallback và đăng ký protocol |
| 7 | P7 DP-025–026 (10 giờ), P8 DP-027 (3 giờ) | 13 | Benchmark, CI và demo ban đầu |
| 8 | P8 DP-028 (4 giờ), P9 DP-029–030 (8 giờ) | 12 | Diễn tập, rollback cục bộ, báo cáo và slide |

**Đường phụ thuộc.** Baseline xác định ngân sách, tập dữ liệu khóa trước chọn prompt, E02 và E03 hội tụ ở E04. Chỉ dùng test sau khi khóa protocol. Nếu kéo dài rà quyền hoặc thiếu người chấm, cập nhật lịch và công bố mức tin cậy thay vì bỏ qua kiểm tra.

Xem [checklist MVP](planning/MASTER_PLAN.md), [phạm vi sau MVP](planning/BACKLOG.md) và [tiến độ thực tế](planning/PROGRESS.md).
