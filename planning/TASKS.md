# Sổ công việc

P0 thuộc lộ trình chính, P1 là cải tiến tùy nguồn lực nếu phát sinh, P2 là nghiên cứu mở rộng. Giờ là ước lượng công sức của một người, chưa tính thời gian chờ GPU. Trạng thái hợp lệ gồm TODO, IN_PROGRESS, BLOCKED, DONE, DEFERRED. Chỉ ghi DONE sau khi đối chiếu bằng chứng trong [tiến độ](PROGRESS.md). Checklist có thể đánh dấu tại [kế hoạch tổng](MASTER_PLAN.md).

| Đạt | Task ID | Phase | Công việc | Ưu tiên | Trạng thái | Phụ thuộc | Giờ | Tiêu chí nghiệm thu |
|---|---|---|---|---|---|---|---:|---|
| [x] | DP-001 | 0 | Tạo cây dự án, Git và bảo vệ tệp cục bộ | P0 | DONE | — | 1 | Đủ đường dẫn, raw và secrets bị bỏ qua, không remote |
| [x] | DP-002 | 0 | Kiểm kê máy và tách dependency | P0 | DONE | DP-001 | 1 | Python 3.11 cục bộ, 6 manifest và giới hạn CUDA ghi rõ |
| [x] | DP-003 | 0 | Lấy 5 dataset và đối chiếu metadata | P0 | DONE | DP-001 | 1 | Đúng hash, số hàng, split, license và bất thường được ghi |
| [x] | DP-004 | 0 | Chọn tài liệu và lấy metadata model | P0 | DONE | DP-001 | 1 | 7 nguồn có license, 3 model có card và cấu hình, không weights |
| [x] | DP-005 | 0 | Thiết kế nghiên cứu và lập kế hoạch | P0 | DONE | DP-002, DP-003, DP-004 | 2 | 20 chương, 7 schema, YAML, 10 RQ, E00–E06 và phân công |
| [x] | DP-006 | 0 | Kiểm kê cuối và viết báo cáo Phase 0 | P0 | DONE | DP-005 | 1 | Đối chiếu cây, link, checksum, Git, số byte và phạm vi |
| [x] | DP-007 | 1 | Xác minh wheel CUDA và kernel trên máy | P0 | DONE | DP-006 | 2 | Kiểm tra torch, runtime, GPU, arch list và phép toán đồng bộ, lưu log |
| [x] | DP-008 | 1 | Chuẩn bị base đúng commit và kiểm chat template | P0 | DONE | DP-007 | 2 | Hash, tokenizer, special tokens và hành vi không trust_remote_code được xác minh |
| [x] | DP-009 | 1 | Đo E00 trên ca development được phép | P0 | DONE | DP-008 | 2 | Ghi lỗi trả lời hộ, thời gian, token, VRAM và giới hạn bộ nhớ |
| [ ] | DP-010 | 2 | Rà quyền và tuyển mẫu viết lại | P0 | IN_PROGRESS | DP-003, DP-009 | 3 | Cách ly nguồn thiếu quyền, xác nhận PII và người duyệt từng nguồn |
| [ ] | DP-011 | 2 | Gán và [rà nhãn](../reports/E5_REVIEW.md), rà [dp25-v1](../reports/DATA_EXPANSION.md), [kết quả E5 hai phần](../reports/E5_REVIEW.md), [14.839 cặp sau áp dụng QA](../reports/LONG_V2_APPLIED.md), [chia nhóm e02-long-v1](../reports/PHASE_04_E02_START.md) và nghiệm thu họ ý định, [rà sai khác VI–EN R32](RISK_REGISTER.md) | P0 | IN_PROGRESS | DP-010 | 6 | Không dùng response làm đích, không trùng ngữ nghĩa đã biết, khóa marketing và MBPP |
| [ ] | DP-012 | 2 | Kiểm schema và đóng băng benchmark | P0 | IN_PROGRESS | DP-011 | 4 | Xuất manifest phiên bản, phân bố vi/en và báo cáo leakage đã duyệt |
| [x] | DP-013 | 3 | Thiết kế biến thể E01 có version | P0 | DONE | DP-012 | 3 | Có zero-shot, one-shot, few-shot và constraint, truy được nguồn ví dụ |
| [x] | DP-014 | 3 | Chạy ablation trên validation thử nghiệm riêng | P0 | DONE | DP-013 | 4 | Cố định decoding, ghi token, lỗi ý định và lỗi hành động cho từng nhánh |
| [x] | DP-015 | 3 | Khóa template pilot và quy tắc chọn | P0 | DONE | DP-014 | 3 | Ghi quyết định, hash và overhead, không mở test |
| [x] | DP-016 | 4 | Thử NF4 và kiểm mask trên lô nhỏ | P0 | DONE | DP-015 | 3 | Giải mã đích đúng cho viết lại và hỏi lại, backward hữu hạn |
| [x] | DP-017 | 4 | [Huấn luyện E02 một epoch](../experiments/E02_sft_qlora/E02_fast_20261222T093756+0700/epoch1.md) và [hiệu chỉnh v2 trên 288 mẫu](../reports/E02_V2.md) | P0 | DONE | DP-016 | 8 | Có loss theo bước, LR, peak, seed, thời lượng và quyết định dừng |
| [x] | DP-018 | 4 | [Kiểm lại adapter và quên năng lực](../reports/DP018_QUALITY.md) · [Đối chiếu v2](../reports/E02_v2_review.xlsx) · [Phạt lặp khi tự sinh](../reports/E02_PENALTY_GENERATION.md) | P0 | DONE | DP-017 | 4 | So base cùng precision, nạp lại được, đánh giá control không dùng test |
| [ ] | DP-019 | 5 | Thẩm định và tách đoạn nguồn được phép · [Pilot E03](../reports/E03_RAG.md) | P0 | IN_PROGRESS | DP-004, DP-012 | 4 | Đoạn có heading, locator, license, không chứa test hoặc marketing |
| [ ] | DP-020 | 5 | Lập chỉ mục và kiểm truy xuất song ngữ · [Pilot E03](../reports/E03_RAG.md) | P0 | IN_PROGRESS | DP-019 | 5 | Khôi phục được snapshot, nguồn và chiều vector nhất quán |
| [ ] | DP-021 | 5 | Đánh giá E03 và chọn k trên validation · [Pilot E03](../reports/E03_RAG.md) | P0 | IN_PROGRESS | DP-020, DP-015 | 4 | Có precision, recall, no-hit, latency, so no-context và oracle |
| [ ] | DP-022 | 6 | Kết nối RAG và adapter, hỗ trợ ablation · [Pilot E04](../reports/E04_RAG.md) | P0 | IN_PROGRESS | DP-018, DP-021 | 4 | Bật tắt độc lập, giữ revision và token budget |
| [ ] | DP-023 | 6 | Kiểm fallback, an toàn và hồi quy · [Pilot E04](../reports/E04_RAG.md) | P0 | IN_PROGRESS | DP-022 | 4 | Ghi lỗi xung đột, không context, nguồn độc hại, vượt độ dài và OOM |
| [ ] | DP-024 | 7 | Đăng ký protocol và hiệu chuẩn chấm · [Phiếu E02 riêng](GEMINI_NEON_E02_EVAL.md) · [Holdout nội bộ đã xong](../reports/E02_HOLDOUT.md) · [Kiểm tra validation](../reports/E02_VALIDATION_PENALTY.md) · [Pilot song ngữ](../reports/PHASE_07_BILINGUAL.md) · [Hồ sơ bàn giao](../reports/PHASE07_HANDOFF.md) · [Phiếu chấm mù 48 prompt](../reports/PHASE07_BLIND_REVIEW.xlsx) | P0 | IN_PROGRESS | DP-023 | 5 | Pilot nội bộ xong; chờ chủ dự án chấm phiếu mù, chốt downstream và thứ tự trước test |
| [ ] | DP-025 | 7 | Đo U và E00–E04 trên test khóa | P0 | TODO | DP-024 | 6 | Đủ log paired, OOD tách riêng, lỗi được giữ và không chạy mã ngoài sandbox |
| [ ] | DP-026 | 7 | Phân tích hiệu ứng và độ bất định · [Pilot song ngữ](../reports/PHASE_07_BILINGUAL.md) · [Pilot SFT](../reports/IMPLICIT_SFT_PILOT.md) · [Weighting](../reports/IMPLICIT_SFT_WEIGHTING.md) · [Bàn giao](../reports/PHASE07_HANDOFF.md) | P0 | IN_PROGRESS | DP-025 | 4 | CI, hiệu chỉnh đa so sánh, chi phí, sai lệch và giới hạn có nguồn; chờ điểm người chấm độc lập |
| [x] | DP-027 | 8 | Dựng demo Streamlit cục bộ *(demo nội bộ đã duyệt)* · [Báo cáo](../reports/PHASE08_STREAMLIT_DEMO.md) · [app.py](../frontend/app.py) | P0 | DONE | DP-026 | 3 | Hoàn tất demo nội bộ `127.0.0.1:8501` dùng `E02-v1` (CUDA Graphs, tắt RAG, bảo toàn `12/12` hash `selected.json`); tách rõ tự sinh/không log; *các mốc M2/M5/M6 và phiếu Codex/Gemini vẫn giữ nhãn đánh giá AI chờ người duyệt* |
| [x] | DP-028 | 8 | Thử kịch bản và chế độ lỗi *(demo nội bộ đã duyệt)* · [Báo cáo](../reports/PHASE08_STREAMLIT_DEMO.md) · [Test](../tests/unit/test_phase08_demo.py) | P0 | DONE | DP-027 | 4 | Đã kiểm thật trên trình duyệt: 4 lượt VI–EN, khớp CLI 100%, sửa đề/xóa, 2 tab, vượt 768 token, `<|im_start|>`, sentinel `0` rò log; kiểm mô phỏng GPU bận/OOM/thiếu checkpoint/256 token |
| [ ] | DP-029 | 9 | Tái lập môi trường và kiểm rollback | P0 | TODO | DP-028 | 3 | Runbook ghi đúng revision, phục hồi trên môi trường sạch và kiểm quyền |
| [ ] | DP-030 | 9 | Hoàn thiện báo cáo và thuyết trình | P0 | TODO | DP-029 | 5 | Bảng và biểu đồ truy đến run, nêu giới hạn, không có bí mật |
| [ ] | DP-031 | Sau MVP | So adapter chuyên miền E05 | P2 | DEFERRED | DP-026 | 12 | So cùng rank, dữ liệu và chi phí, có đánh giá chéo miền |
| [ ] | DP-032 | Sau MVP | Thử DPO E06 | P2 | DEFERRED | DP-026 | 16 | Có cặp được duyệt, reference và đối chứng SFT |
| [ ] | DP-033 | Sau MVP | Tự động định tuyến miền | P2 | DEFERRED | DP-026 | 8 | Macro-F1 và lỗi từ chối trên miền lạ |
| [ ] | DP-034 | Sau MVP | So Hybrid Search | P2 | DEFERRED | DP-021 | 6 | Đo recall, latency và lỗi truy vấn mã kỹ thuật |
| [ ] | DP-035 | Sau MVP | Thử reranking | P2 | DEFERRED | DP-021 | 6 | So cùng candidate pool và chi phí p95 |
| [ ] | DP-036 | Sau MVP | Quản lý phản hồi liên tục | P2 | DEFERRED | DP-028 | 10 | Có đồng ý, xóa, kiểm drift và tách test |
| [ ] | DP-037 | Sau MVP | Nghiên cứu distillation | P2 | DEFERRED | DP-026 | 16 | Xác nhận quyền teacher và so sai lệch, tài nguyên |
| [ ] | DP-038 | Sau MVP | Đánh giá triển khai production | P2 | DEFERRED | DP-030 | 20 | Xác định SLA, bảo mật, giám sát, quyền và rollback |
