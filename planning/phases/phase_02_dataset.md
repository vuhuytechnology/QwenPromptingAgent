# Phase 2 · Dataset và kiểm soát chất lượng

Tuần 2 · 13 giờ dự kiến · xem trạng thái hiện tại trong [bảng việc](../TASKS.md).

**20/12/2026 · Bản p2-rc1 chờ review.** [Báo cáo, hướng dẫn và giới hạn](../../reports/PHASE_02_DATASET_REPORT.md) · [Manifest](../../data/metadata/p2-rc1/manifest.json) · [Dò trùng](../../data/metadata/p2-rc1/leakage.json). Đã xuất 64 mẫu train, 8 validation, 8 test và 8 OOD. Người duyệt cần ghi quyết định cho nguồn, nhãn, cặp khó và phần kín trước M2.

## Mục tiêu và điều kiện vào

Tạo tập nhãn nhỏ nhưng có nguồn và benchmark không giao nhau.

Có giới hạn tokenizer thực, chính sách quyền và rubric.

**Kiến thức cần có.** Gán nhãn song ngữ, PII, dedup ngữ nghĩa, group split, schema.

## Công việc và phụ thuộc

- **DP-010** · Rà quyền và tuyển mẫu viết lại (3 giờ). Cách ly nguồn thiếu quyền, xác nhận PII và người duyệt từng nguồn.
- **DP-011** · Gán nhãn, rà họ ý định và chia theo nhóm (6 giờ). Không dùng response làm đích, không trùng ngữ nghĩa đã biết, khóa marketing và MBPP.
- **DP-012** · Kiểm schema và đóng băng benchmark (4 giờ). Xuất manifest phiên bản, phân bố vi/en và báo cáo leakage đã duyệt.

Lịch dự kiến sau [Phase 1](phase_01_baseline.md). Quan hệ phụ thuộc cụ thể theo từng ID trong bảng việc, có thể chuẩn bị phần độc lập khi đã được phép.

## Bàn giao và nghiệm thu

[Bổ sung dp25-v1](../../reports/DATA_EXPANSION.md) ngày 21/12/2026 đã đủ số lượng yêu cầu. Chờ quyết định từng nguồn, nhãn và cặp gần nghĩa. Bảo toàn bản p2-rc1.

[Tổng hợp E5 hai phần](../../reports/E5_REVIEW.md) đã nhận đủ kết quả cho 10.100 cặp. Quét 10.095 cặp, giữ cách ly 5 ID. Bản dp25-e5-both-v1 có 11.656 mẫu đại diện chờ duyệt.

**21/12/2026 · DP-011.** [Lô Codex](../../reports/LONG_PROMPTS.md) có 5.321 cặp mới và 4.429 tham chiếu ngắn. Đã nhận 5.250 cặp mới từ Gemini Neon, [kiểm chéo đủ 15.000 cặp](../../reports/LONG_REVIEW.md). Tạm giữ 306 ID, còn chờ duyệt nhãn và quyền.

[Long-v2-a](../../reports/LONG_V2.md) giữ 10.570 cặp v1 và 1.191 cặp mới sau sàng lọc. Đã đối chiếu tệp sửa của Gemini. [Long-v2-combined](../../reports/LONG_V2_COMBINED.md) bù 3.239 cặp còn thiếu với 179 cặp mới của Gemini và 3.060 cặp Codex tổng hợp. Đủ 3.750 cặp mỗi miền. [Rà nhãn long-v2-qa1](../../reports/LONG_V2_LABEL_QA.md) đã kiểm theo quy tắc toàn bộ ID và ghi chú 32 ca. [Đã áp dụng quyết định cho 244 cặp](../../reports/LONG_V2_APPLIED.md). Bản hiện tại còn 14.839 cặp. DP-011 vẫn IN_PROGRESS, chờ duyệt nhãn và họ ý định.

Ngày 22/12 đã [chia e02-long-v1](../../reports/PHASE_04_E02_START.md) cho E02 theo yêu cầu của chủ dự án. Bản cha và p2-rc1 giữ nguyên. Không dùng test để chọn checkpoint.

- **Sản phẩm.** Manifest đã duyệt, tập train/validation, test và OOD niêm phong, báo cáo loại.
- **Tiêu chí.** Mọi mẫu có lineage và đúng schema, không nhóm ý định giao nhau, không marketing ngoài OOD.
- **Rủi ro.** Thiếu người chấm hoặc license. Giới hạn nguồn, giảm số mẫu và ghi mức bất định.
- **Definition of Done.** Kiểm độc lập ca sát ngưỡng, đóng băng hash, lưu bằng chứng quyền và phân phối từng nhóm. Lưu bằng chứng, cập nhật tiến độ và ghi ngoại lệ chưa xử lý.

Tham chiếu [mốc nghiệm thu](../MILESTONES.md) và [quy tắc ra quyết định](../ACCEPTANCE_CRITERIA.md).
