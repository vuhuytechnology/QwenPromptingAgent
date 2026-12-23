# Lịch sử thay đổi

## 2026-12-23 · DP-027/028

- Thêm chế độ Làm giàu chuyên môn vào demo E02-v1, với gợi ý theo miền và nhãn nhận biết mẫu dự phòng. [Chi tiết](reports/PHASE08_STREAMLIT_DEMO.md).

## Chưa phát hành · 2026-12-23 · Phase 8 Demo Streamlit cục bộ (`DP-027`, `DP-028`)

- Tạo môi trường riêng `.venv-phase08` (`requirements/phase08.in`, `requirements/phase08-win-py311.lock`, `35` package gồm `streamlit==1.69.0`), tái sử dụng runtime `.venv-phase04` qua `PYTHONPATH` và bảo toàn nguyên vẹn `12/12` hash trong `selected.json` của `E02-v1`.
- Thêm `src/domainprompt/inference/demo_service.py` (không load GPU lúc import, khóa `threading.Lock()` tuần tự hóa đa tab, xác minh hash/budget/chat marker, không import FAISS, không log prompt), `frontend/app.py` (giao diện tiếng Việt cục bộ `127.0.0.1`, tách đề đã gửi / đầu ra của Qwen, mục Chi tiết, lịch sử theo phiên), `scripts/demo/start_streamlit.ps1` (`--server.fileWatcherType none`), và `tests/unit/test_phase08_demo.py`.
- Xác minh sống trên `http://127.0.0.1:8501`: khớp nguyên văn CLI `e02.ps1 -Interactive`, sửa lỗi hiển thị traceback khi vượt `768` token (`_is_demo_error`), `0` rò sentinel trong log, cô lập 2 tab. Xuất [PHASE08_STREAMLIT_DEMO.md](reports/PHASE08_STREAMLIT_DEMO.md). Cập nhật `TASKS.md` (`DP-027`, `DP-028` `DONE` phạm vi demo nội bộ), `PROGRESS.md` và `reports/README.md`. Không tạo PDF, không commit/push.

## Chưa phát hành · 2026-12-23 · Chốt hồ sơ bàn giao Phase 7 & phiếu chấm mù độc lập

- Thêm `scripts/evaluation/phase07_blind_review.py` (`build`/`verify`/`score`) và unit test `tests/unit/test_phase07_blind_review.py` (`3/3` đạt).
- Xuất [báo cáo quản lý PHASE07_HANDOFF.md](reports/PHASE07_HANDOFF.md), [phiếu chấm mù PHASE07_BLIND_REVIEW.xlsx](reports/PHASE07_BLIND_REVIEW.xlsx) (`48` prompt thiếu, gộp trùng `144 → 133` dòng duy nhất, `0` rò rỉ, cột người chấm để trống, kiểm thử tính điểm vòng kín đạt) và khóa ghép nhánh riêng `phase07_blind_review_key.json`.
- Chạy lại `--verify-only` cho cả hai pilot (`VERIFY OK`). Cập nhật `PROGRESS.md` và `TASKS.md` ghi rõ phần pilot đã xong, phần chờ người review và điều kiện sang Phase 8 (không tự ký nghiệm thu, giữ `E02-v1` mặc định, không tạo PDF, không commit/push).

## Chưa phát hành · 2026-12-23 · Implicit SFT Weighting v1 (`w_missing=3,08`, đối chứng `A/B/C`)

- Rà soát pháp y `48` prompt `missing` của pilot cũ (`pilot_missing_audit_48.json`), tách riêng `8` prompt có rubric thừa/lệch (`IMP026-missing-en` đạt hiệu chỉnh `1/48` cho cả `E02-v1` và `B`).
- Thêm `src/domainprompt/training/weighted_batched.py` (không sửa `batched.py`/`qlora.py`), unit test CPU `tests/unit/test_weighted_batched.py` (`3/3` đạt, sai số `<= 1e-6`), builder `24` họ mới `WGT001`–`WGT024` (`0` trùng khuôn / `12` nguồn = `24.822` văn bản) và runner train/eval/score tách riêng.
- Chạy QLoRA `w_missing=3,08` (`train_20261223T095415+0700`, `251,8s`, peak `2.251,2 MiB`, bảo toàn lượt chẩn đoán `train_20261223T095252+0700`), đánh giá mù `A/B/C` (`261` mục duy nhất) + `242` hồi quy. Kết quả âm cho chỉ số chính (`0/24` cả 3, `C−B = −3,13 pp`). Xuất [IMPLICIT_SFT_WEIGHTING.md](reports/IMPLICIT_SFT_WEIGHTING.md) và [IMPLICIT_SFT_WEIGHTING_REVIEW.xlsx](reports/IMPLICIT_SFT_WEIGHTING_REVIEW.xlsx). Giữ `E02-v1` mặc định, không tạo PDF, không commit/push.

## Chưa phát hành · 2026-12-22 · Implicit SFT Pilot v1 & `privacy_filter_v2.py`

- Thêm `src/domainprompt/optimization/privacy_filter_v2.py` (tách riêng khỏi `clarify.py` và `privacy_filter.py`) sửa cả `F17-en` (bị động xóa bỏ) lẫn `F19-vi` (câu pha lệnh rủi ro sau dấu phẩy) và mẫu `"thay vì"`/`"instead of"`; kiểm thử `tests/unit/test_implicit_sft_pilot.py` đạt `0` chặn nhầm / `0` bỏ lọt trên cả 24 ca đối kháng cũ lẫn 16 ca diễn đạt lại mới.
- Xây dựng và khóa 120 họ tình huống thiếu/đủ song ngữ mới (`480` mẫu, `120` khuôn riêng, `0` trùng trên 11 nguồn = `24.342` văn bản) trộn `320` replay phân tầng từ `e02-long-v1/train.jsonl`; chạy QLoRA 1 epoch (`80` bước, `228,2s`, peak `2.251,2 MiB`) tạo ứng viên tách riêng `checkpoint-00080` (giữ nguyên `E02-v1` `checkpoint-01484`). Bảo toàn thư mục lỗi `train_20261222T171327+0700` do thiếu autocast khi kiểm mask.
- Đánh giá mù `191` mục duy nhất trên 24 họ giữ kín (`96` prompt) bằng CUDA Graphs riêng từng adapter, hồi quy 146 prompt và benchmark riêng tư v2. Xuất [báo cáo IMPLICIT_SFT_PILOT.md](reports/IMPLICIT_SFT_PILOT.md) và [Excel IMPLICIT_SFT_REVIEW.xlsx](reports/IMPLICIT_SFT_REVIEW.xlsx). Giữ nguyên cấu hình mặc định, không tạo PDF, không commit/push.

## Chưa phát hành · 2026-12-22 · DP-024 Follow-up (SYSTEM_V2 & bộ lọc riêng tư theo mệnh đề)

- Thêm `src/domainprompt/optimization/privacy_filter.py` tách riêng khỏi `clarify.py` (không làm đổi checksum cũ), sửa `10/10` chặn nhầm cũ, giữ chặn `D02-vi`/`D18-en`/`D17-en` và đạt `0/12` chặn nhầm, `0/12` bỏ lọt trên bộ 24 ca đa mệnh đề đối kháng (`tests/unit/test_privacy_filter.py`).
- Audit 24 ca `clarify_implicit` cũ, tạo và khóa bộ 24 cặp mới (`48` prompt, `0` trùng trên 10 nguồn = `24.294` văn bản), chạy hồi quy 96 câu cũ và đánh giá 4 nhánh `A/B/C/D` (chấm ẩn danh 104 văn bản duy nhất).
- Xuất [báo cáo DP024_GEMINI_FOLLOWUP.md](reports/DP024_GEMINI_FOLLOWUP.md) và [Excel DP024_GEMINI_FOLLOWUP.xlsx](reports/DP024_GEMINI_FOLLOWUP.xlsx). Giữ nguyên cấu hình mặc định, không tạo PDF, không commit/push.

## Chưa phát hành · 2026-12-22 · DP-024 Đánh giá độc lập song ngữ (Gemini nội bộ)

- Thiết kế và khóa bộ đề mới `DP024_gemini_independent_v1` (48 cặp VI–EN = 96 prompt, 4 miền, `0` trùng trên 9 nguồn train/dev = `24.198` văn bản). Không chạm `p2-rc1`, `test`, `OOD`, `marketing`, `MBPP`.
- Chạy `E02-v1` (`checkpoint-01484`, BF16, CUDA Graphs, RAG tắt) sinh 96 đầu ra gốc và chạy song song nhánh `B` (`bilingual.py`) và `C` (`clarify.py`) → 288 đầu ra, chấm ẩn danh 152 văn bản duy nhất trước khi unblind.
- Xuất [báo cáo DP024_GEMINI_INDEPENDENT.md](reports/DP024_GEMINI_INDEPENDENT.md) và [Excel DP024_GEMINI_REVIEW.xlsx](reports/DP024_GEMINI_REVIEW.xlsx) (để trống cột người review cho `65` ca). Không bật B/C mặc định, không commit/push, không tạo PDF.

## Chưa phát hành · 2026-12-22 · DP-024, DP-026

- [Phân tích lỗi Việt–Anh](reports/PHASE_07_BILINGUAL.md) trên hai tập phát triển, thử xử lý điều kiện và câu hỏi thiếu dữ kiện, bổ sung kiểm tra riêng tư và phân tích thống kê E04. Giữ nguyên cấu hình mặc định.

## Chưa phát hành · 2026-12-22 · DP-022–023

- Tích hợp [E04](reports/E04_RAG.md) với bốn trạng thái adapter và RAG, kiểm nguồn, ngân sách token và fallback. [96 lượt đối chiếu](reports/E04_review.xlsx) trên 24 câu phát triển. Giữ E02-v1 làm mặc định.

## Chưa phát hành · 2026-12-22 · DP-019–021

- Thêm [pilot E03](reports/E03_RAG.md) với E5, FAISS CPU, lệnh chạy nội bộ và [bảng đối chiếu](reports/E03_review.xlsx). Đã kiểm tra 56 câu, so sánh đầu ra của ba nhánh trên 24 câu. Giữ cấu hình E02-v1 và các quyền dữ liệu cũ.

## Chưa phát hành · 2026-12-22 · Phạt lặp khi tự sinh

- Đo ba mức phạt trên cùng 128 đầu vào validation của E02-v1. [Báo cáo](reports/E02_PENALTY_GENERATION.md) ghi nhận 1,05 khớp thêm 9 mẫu, nhưng có một phản hồi bị cắt. Giữ 1,10 làm mặc định.

## Chưa phát hành · 2026-12-22 · Xác minh holdout E02

- Đối chiếu 8 CSV và Excel, sửa số nhóm từ 36 thành 40 trên mỗi tập. Thêm [PDF một trang](reports/E02_HOLDOUT.pdf) và [đối chiếu phạt lặp trên validation](reports/E02_VALIDATION_PENALTY.md). Giữ nguyên checkpoint và cấu hình.

## Chưa phát hành · 2026-12-22 · Đánh giá holdout nội bộ E02-v1 và E02-v2

- Xây dựng runner đánh giá nội bộ (`scripts/evaluation/e02_holdout.py`), script phân tích bootstrap/biểu đồ/Excel (`scripts/evaluation/e02_holdout_analyze.py`) và 7 unit test CPU (`tests/unit/test_e02_holdout.py`).
- Đo trọn vẹn 2.968 validation và 2.968 test của `e02-long-v1` cho cả E02-v1 (`checkpoint-01484`) và E02-v2 (`checkpoint-00036`) — tổng 11.872 lượt teacher-forced và 256 lượt tự sinh `Transformers generate` cân bằng 32 tổ hợp, không lưu văn bản đề/nhãn/câu trả lời. Tập `test.jsonl` của `e02-long-v1` được ghi nhận đã mở lần đầu lúc 13:25:30 UTC+7.
- Xuất [báo cáo E02_HOLDOUT.md](reports/E02_HOLDOUT.md), [bảng so sánh Excel 8 trang](reports/E02_holdout_comparison.xlsx), 5 biểu đồ SVG (`reports/figures/e02_holdout/`), `summary.json` và các tệp CSV. E02-v1 vượt trội E02-v2 trên mọi phân nhóm (Test EM 28,37% vs 5,12%; Loss 0,0893 vs 0,1745; đồng thuận TF↔Gen 255/256 = 99,61%). Giữ nguyên E02-v1 mặc định; Phase 7 chưa đánh dấu hoàn tất.

## Chưa phát hành · 2026-12-22 · Hiệu chỉnh E02-v2

- Tạo bản sửa tách riêng cho 621 cặp train, chọn 32 cặp và bổ sung 224 mẫu song ngữ. Huấn luyện 36 bước từ adapter 1.484 với validation riêng.
- [So sánh trước và sau](reports/E02_V2.md) trên 16 đề mới, 32 đề hồi quy và 16 lệnh thông thường. Giữ v1 làm mặc định vì v2 còn bỏ ràng buộc, có lần hỏi thông tin riêng và giảm điểm lệnh trực tiếp.
- Đo TTFT, TPOT, TPS và E2E của v2. Các phương án tăng tốc chỉ khớp 14/16 lượt so với generate. Đã kiểm 121 test và giữ nguyên thiết lập suy luận của v1.

## Chưa phát hành · 2026-12-22 · Đánh giá nội bộ DP-018

- Chạy lại E00, E01 và E02 trên 32 đề song ngữ. Đối chiếu 16 lệnh trung tính với adapter tắt và bật. Đã xuất [PDF](reports/DP018_Qwen.pdf), [Excel](reports/DP018_review.xlsx) và [phân tích](reports/DP018_QUALITY.md).
- E02 đạt đủ 6/32. Chưa có bằng chứng rõ ràng vượt E01, còn lỗi mất điều kiện và tự thêm dữ kiện. Giữ checkpoint 1.484, chưa train thêm.

## Chưa phát hành · 2026-12-22 · Hoàn tất một epoch và đo suy luận

- DP-017 hoàn thành 23.742 mẫu train. Chọn bước 1.484 theo loss validation 0,054408 trên 2.968 mẫu. Dừng trước epoch 2.
- DP-018 thêm phép đo TTFT, TPOT, TPS và E2E ở máy cục bộ. Thử KV cache tĩnh và CUDA Graphs, đối chiếu từng chuỗi token với Transformers trước khi chọn chế độ.

## Chưa phát hành · 2026-12-22 · Giới hạn E02 ở epoch đầu

- DP-017 tiếp tục từ bước 226, dừng sau validation bước 1.484. Thêm bảng terminal trực tiếp và báo cáo loss tự động.

## Chưa phát hành · 2026-12-22 · Tăng tốc DP-017

- Tiếp tục E02 từ checkpoint 141. Nạp cache token lên GPU, nhóm theo độ dài trong từng bước và tính loss theo khối. [Bốn cấu hình đã thử](experiments/E02_sft_qlora/E02_fast_20261222T093756+0700/benchmark.json). Giữ nguyên dữ liệu, số mẫu mỗi bước, lịch LR và validation.
- Bổ sung kiểm thử gradient, padding, EOS và thao tác tiếp tục phiên GPU trong [báo cáo](reports/PHASE_04_E02_START.md).

## Chưa phát hành · 2026-12-22 · Chia tập và bắt đầu huấn luyện

- DP-011 tách e02-long-v1 theo họ. DP-016 kiểm mask và NF4. DP-017 khởi động [QLoRA E02 nội bộ](reports/PHASE_04_E02_START.md), lưu checkpoint đầu và xác minh trọng số gốc. Chưa có kết quả chính thức.

## Chưa phát hành · 2026-12-21 · Áp dụng kết quả rà nhãn

- DP-011 tạo [long-v2-qa1-applied](reports/LONG_V2_APPLIED.md) với 29.678 mẫu. Đã sửa 83 cặp và loại 161 cặp theo quyết định của chủ dự án. Giữ nguyên bản cha, Excel gốc và quyền sử dụng.

## Chưa phát hành · 2026-12-21 · Kiểm tra chất lượng nhãn

- DP-011 xuất [long-v2-qa1](reports/LONG_V2_LABEL_QA.md) với kết quả từng ID, Excel đối chiếu và 86 đề xuất sửa trong tệp riêng. Tạm giữ 161 cặp, gồm 3 cặp chỉ sửa được một phần. Không thay dữ liệu cha, quyết định người duyệt hoặc quyền huấn luyện.

## Chưa phát hành · 2026-12-21 · Tổng hợp long-v2

- DP-011 đã đối chiếu lô Gemini, sàng lọc 17.824 cặp bằng E5 và Jaccard, đo lại token trên 30.000 mẫu. [Bản gộp](reports/LONG_V2_COMBINED.md) giữ 15.000 cặp chờ duyệt và có danh sách ưu tiên rà số cho 629 ID. Bảo toàn các bản cha, chưa chia tập hoặc huấn luyện.
- [Gói nội bộ](data/processed/long-v2-combined.zip) có 25 tệp đã kiểm tra. SHA-256 `c271ab5c02d1bf5981a6752c6aa7b57e94065ae656c4b074deb0afe73e8ace4e`.

## Chưa phát hành · 2026-12-21 · Rà số và lọc trùng

- DP-011 xuất [long-v2-a](reports/LONG_V2.md) với 23.522 mẫu chờ duyệt. Giữ lịch sử sửa và ID đối chiếu. Đã nhận phần sửa số liệu, tách riêng công việc bổ sung tình huống của Gemini Neon.

## Chưa phát hành · 2026-12-21 · Rà hai lô prompt dài

- DP-011 đã nhận đủ 5.250 cặp của Gemini Neon. [Đối chiếu long-v1-review](reports/LONG_REVIEW.md) kiểm 30.000 mẫu bằng Qwen, E5 và Jaccard, xuất bảng rà nhãn nội bộ và tạm giữ riêng 306 ID. Giữ nguyên tệp nguồn và mọi quyết định cũ.

## Chưa phát hành · 2026-12-21 · Prompt dài

- DP-011 tạo [lô Codex](reports/LONG_PROMPTS.md) với 5.321 cặp Việt–Anh mới, chọn 4.429 ID ngắn và giao [lô Gemini Neon](planning/GEMINI_NEON_LONG.md). Thêm tùy chọn kích thước batch E5, giữ mặc định cũ. Chưa cấp quyền huấn luyện hoặc đánh giá.

## Chưa phát hành · 2026-12-21 · Tổng hợp Codex và Gemini Neon

- DP-011 tạo [phiếu duyệt nhãn](reports/E5_REVIEW.md) cho 5.828 cặp đại diện, tách riêng 24 cặp chấm thử.

- DP-011 đã xác minh 10.100 ID, tổng hợp [dp25-e5-both-v1](reports/E5_REVIEW.md) và bổ sung phiếu kiểm chéo. Giữ 5.828 cặp đại diện, tách đề xuất sửa mạo từ khỏi nhãn gốc và giữ nguyên quyền sử dụng.

## Chưa phát hành · 2026-12-21 · Đối chiếu E5

- DP-011 chia đều 10.100 ID cho [Codex và Gemini Neon](planning/GEMINI_NEON_E5.md), so E5 liên phần, ghi cảnh báo và [bản đại diện sơ bộ](reports/E5_REVIEW.md). Nguồn bổ sung giữ riêng. Chưa cấp quyền huấn luyện.

## Chưa phát hành · 2026-12-21 · Dữ liệu bổ sung

- DP-010–012 tạo [dp25-v1](reports/DATA_EXPANSION.md) với 2.500 dòng mỗi ngôn ngữ cho mỗi miền, kèm phiếu rà, truy vết, kiểm Qwen và E5. Chưa cấp quyền sử dụng.
- Thêm [prompt cho agent](planning/AGENT_DATA_PROMPT.md) và kiểm tra hộp nhận riêng.

## Chưa phát hành · 2026-12-21 · Phase 3

- DP-013 dùng validation thử nghiệm riêng và 4 dòng train do người dùng duyệt cho ví dụ E01. Không đổi p2-rc1 hoặc phiếu Phase 2.
- DP-014 chạy 360 lượt đo sau làm nóng, 7 nhánh chính và lượt bổ sung. [Báo cáo](reports/PHASE_03_PROMPT_ENGINEERING.md), [PDF 28 trang](reports/DomainPrompt_Bao_cao_cac_giai_doan.pdf), phiếu Excel ẩn tên nhánh và kiểm thử tái lập.
- DP-015 khóa [framed_few](prompts/e01_pilot.lock.json) cho pilot. Đạt 5/16 theo nhận xét AI, chưa có chấm độc lập. M2 còn mở, chưa chuyển Phase 4.

## Chưa phát hành · 2026-12-20 · Phase 2 chờ review

- DP-010 rà 17 tệp và 5 nguồn. Giữ nguyên raw, cách ly nguồn thiếu quyền, không lấy nhãn upstream.
- DP-011 soạn 44 nhóm song ngữ. Dò trùng bằng chuẩn hóa, Jaccard và E5 trên CPU. Test, OOD và MBPP tách riêng.
- DP-012 khóa [p2-rc1](data/metadata/p2-rc1/manifest.json), xác minh 88 bản gốc và 88 bản nhãn. Thêm phiếu Excel cục bộ, [báo cáo](reports/PHASE_02_DATASET_REPORT.md), [PDF 26 trang](reports/DomainPrompt_Bao_cao_cac_giai_doan.pdf) và kiểm thử. Chờ người duyệt trước M2, chưa chuyển Phase 3.

## Chưa phát hành · 2026-12-20 · Phase 1

- Tiếp tục DP-007 sau khi tạm dừng ngày 18/12. Khôi phục wheel đã kiểm SHA-256, đối chiếu 25 phiên bản package, xác nhận CUDA 12.8, sm_120 và BF16 trên RTX 5050 Laptop.
- DP-008 đối chiếu 9 tệp Qwen và template của 8 ca tự soạn. Trọng số và tokenizer chỉ lưu cục bộ.
- DP-009 đo E00 hai lần với 40 lượt mỗi lần. Kết quả lặp theo token nhưng có lỗi trả lời hộ và thay đổi ràng buộc. Đã lưu [phiếu run](experiments/EXPERIMENT_LOG.md), [báo cáo Phase 1](reports/PHASE_01_BASELINE_REPORT.md) và [PDF 24 trang](reports/DomainPrompt_Bao_cao_cac_giai_doan.pdf).
- Chưa mở benchmark test, chưa làm Phase 2.

## Chưa phát hành · 2026-12-18 · Phase 0

- Khởi tạo Git cục bộ, bố cục nghiên cứu, quy tắc bảo vệ raw, Python 3.11 và sáu manifest theo mục đích.
- Bổ sung tài liệu tiếng Việt, thiết kế 10 câu hỏi nghiên cứu, E00–E06, rubric, lộ trình, schema và YAML giả thuyết.
- Tải và kiểm năm dataset, bảy nguồn tài liệu có chọn lọc và metadata ba model. Ghi riêng vướng mắc giấy phép và số hàng Prompt Refinement.
- Chi tiết ở [báo cáo khởi tạo](reports/PHASE_00_INITIALIZATION_REPORT.md). Chưa có bản phát hành, code ứng dụng, benchmark hoặc trọng số.
