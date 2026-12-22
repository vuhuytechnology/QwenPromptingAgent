# E02 Holdout · So sánh nội bộ E02-v1 và E02-v2 trên toàn bộ Validation và Test (`e02-long-v1`)

**Ngày 22/12/2026 (UTC+7) · Run ID `E02_holdout_20261222T125610+0700` · RQ2 · Đánh giá nội bộ (không phải đánh giá chính thức Phase 7).**

- **Tài liệu nguồn & kết quả:** [Phiếu khóa RUN.md](../experiments/E02_sft_qlora/E02_holdout_20261222T125610+0700/RUN.md) · [Tổng hợp JSON](../experiments/E02_sft_qlora/E02_holdout_20261222T125610+0700/summary.json) · [Bảng phân tầng CSV](../experiments/E02_sft_qlora/E02_holdout_20261222T125610+0700/paired_summary.csv) · [Bảng tự sinh CSV](../experiments/E02_sft_qlora/E02_holdout_20261222T125610+0700/generation_summary.csv) · [Bảng so sánh Excel (8 trang)](E02_holdout_comparison.xlsx)
- **Biểu đồ vector (SVG):** [01 Tổng quan](figures/e02_holdout/01_overall_v1_vs_v2.svg) · [02 Miền & Ngôn ngữ](figures/e02_holdout/02_domain_and_language.svg) · [03 Độ dài & Hành động](figures/e02_holdout/03_band_and_action.svg) · [04 Tự sinh độc lập](figures/e02_holdout/04_generation_and_agreement.svg) · [05 Chuyển trạng thái & Vị trí lỗi](figures/e02_holdout/05_flips_and_error_positions.svg)

> **Tình trạng niêm phong tập test:** Tập `test.jsonl` của `e02-long-v1` **đã được mở và đo lần đầu lúc `2026-12-22T13:25:30+07:00`** theo phê duyệt trực tiếp của chủ dự án cho phép đánh giá nội bộ E02. Từ thời điểm này, tập test `e02-long-v1` **không còn ở trạng thái chưa sử dụng**; tuyệt đối không dùng kết quả này để huấn luyện tiếp, tinh chỉnh tham số hoặc chọn checkpoint. Phép đo này **không đánh dấu hoàn tất DP-024–026 (Phase 7)** và giữ nguyên `manifest.json`, `p2-rc1`, OOD, marketing, MBPP và raw. Không có nội dung đề, nhãn hay văn bản sinh nào được in hay lưu vào log, CSV, JSON hoặc Excel.

---

## 1. Tóm tắt điều hành và Bảng chốt 4 dòng

[Bản tóm tắt một trang](E02_HOLDOUT.pdf) · Ngày 22/12/2026 đã đối chiếu hash, ghép từng dòng giữa hai bản, tính lại điểm từ 8 tệp CSV và so với Excel. Cả 7 kiểm thử của bộ đo đều đạt. Không chạy lại mô hình trên test.

Đánh giá 2.968 mẫu validation và 2.968 mẫu test cho mỗi phiên bản, tổng cộng 11.872 lượt chấm theo tiền tố nhãn và 256 lượt tự sinh. **V1 khớp trọn nhãn trên test ở 842/2.968 mẫu (28,37%), hơn v2 690 mẫu.** Tỷ lệ này cao hơn ở cả 40 phân nhóm trong CSV trên từng tập. Các nhóm có thể chồng lấp. V1 vẫn là bản mặc định như trước khi mở test.

### Bảng chốt 4 dòng (Phiên bản × Tập dữ liệu)

| Phiên bản | Tập dữ liệu | Khớp trọn nhãn + EOS (penalty 1,1) | Tỷ lệ EM (%) | Cross-Entropy Loss (tự nhiên) | Perplexity | Token Acc Top-1 trước phạt (%) | Tự sinh khớp nhãn (n=64) | Tự sinh đúng dấu `?` (n=64) | Đồng thuận TF↔Generate (n=64) |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|
| **E02-v1** | **Validation** | **890 / 2.968** | **29,99%** | **0,087034** | **1,090933** | **97,72%** | **16 / 64 (25,00%)** | **61 / 64 (95,31%)** | **64 / 64 (100,00%)** |
| **E02-v2** | **Validation** | **169 / 2.968** | **5,69%** | **0,172675** | **1,188480** | **95,09%** | **2 / 64 (3,12%)** | **57 / 64 (89,06%)** | **64 / 64 (100,00%)** |
| **E02-v1** | **Test** | **842 / 2.968** | **28,37%** | **0,089324** | **1,093435** | **97,68%** | **18 / 64 (28,12%)** | **58 / 64 (90,62%)** | **63 / 64 (98,44%)** |
| **E02-v2** | **Test** | **152 / 2.968** | **5,12%** | **0,174501** | **1,190652** | **95,03%** | **1 / 64 (1,56%)** | **56 / 64 (87,50%)** | **64 / 64 (100,00%)** |

### Hiệu số ghép cặp `Delta = V2 − V1` (Bootstrap phân tầng theo block, 10.000 lượt, seed 42)

Mỗi tập có 196 block và **0 block đa miền** (mỗi block thuộc đúng 1 miền, giữ nguyên cặp Việt–Anh), nên bootstrap được phân tầng theo miền đúng theo [RUN.md](../experiments/E02_sft_qlora/E02_holdout_20261222T125610+0700/RUN.md).

| Tập & Tổng hợp | Delta EM (điểm %) `[95% CI]` | Delta Loss `[95% CI]` | Delta Perplexity `[95% CI]` | Delta Token Acc (điểm %) `[95% CI]` | V1 trượt → V2 đạt | V1 đạt → V2 trượt | Chênh ròng |
|---|---:|---:|---:|---:|---:|---:|---:|
| **Validation · Micro** | **−24,29** `[−27,48; −21,38]` | **+0,085642** `[+0,078478; +0,094240]` | **+0,097547** `[+0,088339; +0,108972]` | **−2,63** `[−2,92; −2,40]` | +33 | −754 | **−721** |
| **Validation · Macro (8 ô)** | **−24,36** `[−27,20; −22,11]` | **+0,087608** `[+0,081785; +0,097179]` | **+0,099956** `[+0,092609; +0,112765]` | **−2,70** `[−3,02; −2,50]` | +33 | −754 | **−721** |
| **Test · Micro** | **−23,25** `[−26,11; −20,66]` | **+0,085177** `[+0,079034; +0,092570]` | **+0,097217** `[+0,089158; +0,106955]` | **−2,64** `[−2,88; −2,45]` | +40 | −730 | **−690** |
| **Test · Macro (8 ô)** | **−23,33** `[−25,62; −21,42]` | **+0,087003** `[+0,082017; +0,095429]` | **+0,099380** `[+0,093002; +0,110709]` | **−2,72** `[−3,00; −2,55]` | +40 | −730 | **−690** |

*Ghi chú tách biệt khái niệm:*
- **Token Accuracy Top-1** (97,68% ở V1 vs 95,03% ở V2 trên test) đo xác suất dự đoán đúng token tiếp theo khi *luôn được cung cấp tiền tố đích đúng* (teacher-forcing, trước phạt lặp). Độ chính xác token >95% vẫn có thể tương ứng với Exact Match rất thấp vì chỉ cần lệch 1 token trên chuỗi dài 70–200 token là toàn mẫu trượt.
- **Exact Match toàn nhãn (kèm EOS, penalty 1,1)** đo khả năng tái tạo *đúng từng token* nhãn chuẩn `e02-long-v1`. Do V2 học tiếp 288 mẫu hiệu chỉnh với văn phong khác (ví dụ thêm cấu trúc mục và gỡ mã trong ngoặc), một phần độ sụt Exact Match phản ánh **dịch chuyển văn phong (style drift)** chứ không đồng nghĩa mọi đầu ra của V2 đều sai nghĩa.
- Mức khớp dấu hỏi khi tự sinh là 119/128 ở v1 và 113/128 ở v2. Dấu câu là chỉ báo hình thức. Chưa thể suy ra mức độ giữ ý hoặc kết luận mô hình quên kiến thức từ phép đo này.

![Tổng quan E02-v1 vs E02-v2](figures/e02_holdout/01_overall_v1_vs_v2.svg)

---

## 2. Phân tích chi tiết theo Miền và Ngôn ngữ

### 2.1. Theo Miền (Domain)

| Tập | Miền | n | V1 EM | V2 EM | Delta EM (pp) `[95% CI]` | V1 Loss | V2 Loss | Delta Loss | V1 TokAcc | V2 TokAcc | Chuyển (+/−) |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| Val | Cybersecurity | 736 | 310 (42,12%) | 54 (7,34%) | −34,78 `[−38,68; −30,69]` | 0,083330 | 0,157447 | +0,074118 | 97,99% | 95,67% | +10 / −266 |
| Val | General | 750 | 149 (19,87%) | 16 (2,13%) | −17,73 `[−24,48; −13,29]` | 0,085750 | 0,181697 | +0,095947 | 97,48% | 94,52% | +3 / −136 |
| Val | Machine Learning | 732 | 286 (39,07%) | 87 (11,89%) | −27,19 `[−31,27; −23,30]` | 0,093555 | 0,160064 | +0,066509 | 97,86% | 95,83% | +18 / −217 |
| Val | Software Eng. | 750 | 145 (19,33%) | 12 (1,60%) | −17,73 `[−25,00; −12,89]` | 0,085039 | 0,193889 | +0,108850 | 97,51% | 94,20% | +2 / −135 |
| **Test** | **Cybersecurity** | **736** | **279 (37,91%)** | **42 (5,71%)** | **−32,20** `[−36,89; −27,68]` | **0,091742** | **0,171190** | **+0,079447** | **97,72%** | **95,29%** | +13 / −250 |
| **Test** | **General** | **750** | **140 (18,67%)** | **28 (3,73%)** | **−14,93** `[−19,37; −11,78]` | **0,077868** | **0,170317** | **+0,092449** | **97,72%** | **94,86%** | +11 / −123 |
| **Test** | **Machine Learning** | **732** | **284 (38,80%)** | **62 (8,47%)** | **−30,33** `[−34,48; −26,20]` | **0,099968** | **0,166785** | **+0,066817** | **97,67%** | **95,65%** | +8 / −230 |
| **Test** | **Software Eng.** | **750** | **139 (18,53%)** | **20 (2,67%)** | **−15,87** `[−21,26; −12,14]` | **0,086322** | **0,191179** | **+0,104858** | **97,59%** | **94,23%** | +8 / −127 |

**Nhận xét theo miền:**
- Ở V1, **Cybersecurity** (37,91% test / 42,12% val) và **Machine Learning** (38,80% / 39,07%) đạt Exact Match cao gấp đôi **General** (18,67% / 19,87%) và **Software Engineering** (18,53% / 19,33%), đặc biệt nổi bật ở hành động `rewrite` (test: ML 47,31% và Cyber 47,28%, so với General 17,23% và SE 15,59%). Điều thú vị là Loss trên token của General (0,0779) và SE (0,0863) lại thấp hơn ML (0,1000). Điểm từng token và tỷ lệ khớp trọn chuỗi có thể xếp hạng các miền khác nhau.
- Ở V2, **Software Engineering** chịu mức tăng Loss nặng nhất (+0,1049 trên test, +0,1089 trên val) và Token Accuracy giảm mạnh nhất (−3,36 pp trên test), đồng thời EM rớt xuống chỉ còn **2,67%** trên test (1,60% trên val).

### 2.2. Theo Ngôn ngữ (Language) và Miền × Ngôn ngữ

| Tập | Ngôn ngữ | n | Số token đích | V1 EM | V2 EM | Delta EM (pp) `[95% CI]` | V1 Loss | V2 Loss | Delta Loss | V1 TokAcc | V2 TokAcc |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| Val | Tiếng Việt (`vi`) | 1.484 | 130.516 | 412 (27,76%) | 86 (5,80%) | −21,97 `[−25,26; −18,86]` | 0,090823 | 0,167434 | +0,076611 | 97,69% | 95,36% |
| Val | English (`en`) | 1.484 | 101.509 | 478 (32,21%) | 83 (5,59%) | −26,62 `[−30,75; −22,90]` | 0,082161 | 0,179414 | +0,097253 | 97,75% | 94,73% |
| **Test** | **Tiếng Việt (`vi`)** | **1.484** | **131.910** | **369 (24,87%)** | **81 (5,46%)** | **−19,41** `[−22,37; −16,67]` | **0,091666** | **0,169204** | **+0,077538** | **97,63%** | **95,32%** |
| **Test** | **English (`en`)** | **1.484** | **102.725** | **473 (31,87%)** | **71 (4,78%)** | **−27,09** `[−30,78; −23,72]` | **0,086317** | **0,181303** | **+0,094986** | **97,73%** | **94,67%** |

- Trên test, v1 khớp 24,87% nhãn tiếng Việt và 31,87% nhãn tiếng Anh. Tổng số token đích lần lượt là 131.910 và 102.725. Chưa xác định được phần chênh lệch do độ dài hoặc ngôn ngữ.
- **Hiệu ứng suy giảm ngược ở V2:** V2 làm tụt tiếng Anh mạnh hơn tiếng Việt ở cả Loss (+0,0950 EN vs +0,0775 VI trên test) lẫn Exact Match (−27,09 pp EN vs −19,41 pp VI), đặc biệt ở `cybersecurity__en` (−39,95 pp trên test) và `en__clarify` (Token Acc giảm tới −7,57 pp).
- **Tính nhất quán cặp song ngữ (1.484 cặp trên test):** V1 đạt cả hai ngôn ngữ ở 199 cặp (13,4%), chỉ EN 274 cặp, chỉ VI 170 cặp, cả hai trượt 841 cặp. V2 chỉ đạt cả hai ngôn ngữ ở **19 cặp (1,3%)**, cả hai trượt tới **1.351 cặp (91,0%)**.

![So sánh theo Miền và Ngôn ngữ](figures/e02_holdout/02_domain_and_language.svg)

---

## 3. Phân tích chi tiết theo Độ dài Prompt và Loại hành động

### 3.1. Theo Độ dài Prompt (Band)

| Tập | Nhóm độ dài | n | V1 EM | V2 EM | Delta EM (pp) `[95% CI]` | V1 Loss | V2 Loss | Delta Loss | V1 TokAcc | V2 TokAcc |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| Val | Short | 902 | 429 (47,56%) | 71 (7,87%) | −39,69 `[−43,48; −35,99]` | 0,089157 | 0,264213 | +0,175056 | 97,55% | 91,66% |
| Val | Medium | 876 | 213 (24,32%) | 69 (7,88%) | −16,44 `[−19,71; −13,33]` | 0,122679 | 0,212256 | +0,089578 | 96,92% | 94,35% |
| Val | Long | 744 | 188 (25,27%) | 28 (3,76%) | −21,51 `[−26,32; −16,63]` | 0,060210 | 0,125523 | +0,065313 | 98,30% | 96,33% |
| Val | Extended | 446 | 60 (13,45%) | 1 (0,22%) | −13,23 `[−16,67; −9,82]` | 0,085063 | 0,153622 | +0,068559 | 97,84% | 95,72% |
| **Test** | **Short** | **900** | **390 (43,33%)** | **92 (10,22%)** | **−33,11** `[−36,25; −30,11]` | **0,097748** | **0,275957** | **+0,178208** | **97,42%** | **91,35%** |
| **Test** | **Medium** | **878** | **230 (26,20%)** | **39 (4,44%)** | **−21,75** `[−25,63; −18,29]` | **0,100578** | **0,191837** | **+0,091259** | **97,40%** | **94,76%** |
| **Test** | **Long** | **748** | **154 (20,59%)** | **19 (2,54%)** | **−18,05** `[−22,14; −14,06]` | **0,084011** | **0,147828** | **+0,063817** | **97,78%** | **95,83%** |
| **Test** | **Extended** | **442** | **68 (15,38%)** | **2 (0,45%)** | **−14,93** `[−18,53; −11,46]` | **0,081197** | **0,147674** | **+0,066477** | **97,94%** | **95,87%** |

- **Suy giảm theo độ dài ở cả hai bản:** V1 giảm đều từ **43,33%** (`short`) xuống **15,38%** (`extended`) trên test (và 47,56% → 13,45% trên validation).
- Trên prompt ngắn của test, loss tăng từ 0,0977 ở v1 lên 0,2760 ở v2. Nhiều yếu tố thay đổi cùng lúc trong đợt hiệu chỉnh nên chưa thể tách riêng nguyên nhân.
- **Nhóm `Extended` ở V2 gần như bằng 0:** chỉ đạt **1/446 (0,22%)** trên validation và **2/442 (0,45%)** trên test.

### 3.2. Theo Loại hành động (Action) và Giao điểm Độ dài × Hành động

| Tập | Phân nhóm | n | V1 EM | V2 EM | Delta EM (pp) `[95% CI]` | V1 Loss | V2 Loss | Delta Loss | V1 TokAcc | V2 TokAcc |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| Val | **Rewrite** | 2.082 | 699 (33,57%) | 143 (6,87%) | −26,71 `[−30,63; −23,07]` | 0,063895 | 0,131976 | +0,068081 | 98,29% | 96,07% |
| Val | **Clarify** | 886 | 191 (21,56%) | 26 (2,93%) | −18,62 `[−21,82; −15,77]` | 0,273982 | 0,501503 | +0,227521 | 93,12% | 87,15% |
| **Test** | **Rewrite** | **2.088** | **662 (31,71%)** | **109 (5,22%)** | **−26,48** `[−30,31; −22,95]` | **0,059657** | **0,127570** | **+0,067913** | **98,42%** | **96,15%** |
| **Test** | **Clarify** | **880** | **180 (20,45%)** | **43 (4,89%)** | **−15,57** `[−18,59; −12,77]` | **0,333025** | **0,560011** | **+0,226986** | **91,62%** | **85,85%** |
| Test | Short · Clarify | 274 | 122 (44,53%) | 41 (14,96%) | −29,56 `[−34,70; −24,44]` | 0,097397 | 0,301913 | +0,204516 | 97,11% | 91,04% |
| Test | Medium · Clarify | 258 | 23 (8,91%) | 1 (0,39%) | −8,53 `[−11,65; −5,45]` | 0,403148 | 0,672049 | +0,268901 | 90,22% | 83,90% |
| Test | Long · Clarify | 220 | 18 (8,18%) | 1 (0,45%) | −7,73 `[−11,74; −4,13]` | 0,425795 | 0,630901 | +0,205106 | 89,28% | 83,98% |
| Test | Extended · Clarify | 128 | 17 (13,28%) | 0 (0,00%) | −13,28 `[−18,46; −8,57]` | 0,416136 | 0,637780 | +0,221643 | 89,56% | 84,49% |

**Phát hiện trọng yếu về `Clarify`:**
- Đây là **điểm yếu lớn nhất của cả hai phiên bản**. Trên tập test, `clarify` có Loss cao gấp **5,58 lần** `rewrite` ở V1 (`0,3330` vs `0,0597`, PPL `1,3952` vs `1,0615`, TokAcc `91,62%` vs `98,42%`). Riêng phân nhóm `medium/long/extended × clarify`, V1 chỉ còn EM **8,18%–13,28%** và Loss **0,403–0,426**.
- Gộp các yêu cầu làm rõ từ độ dài trung bình trở lên, v2 khớp 0/614 nhãn validation và 2/606 nhãn test.

![So sánh theo Độ dài Prompt và Loại hành động](figures/e02_holdout/03_band_and_action.svg)

---

## 4. Kiểm tự sinh độc lập (`Transformers generate`, n=64 mỗi tập · 256 lượt)

Chọn mẫu cố định trước khi mở nội dung test theo hàm băm SHA-256 nhỏ nhất của `42|{split}|{group_id}` trong đủ 32 tổ hợp `domain × band × action`, lấy cả hai ngôn ngữ `vi` và `en` (64 mẫu/tập, giống hệt nhau giữa V1 và V2). Không cấp nhãn làm đầu vào; chạy `Transformers.generate` greedy theo lô (`batch_size=8`, left-padding + `attention_mask`), KV cache, `max_new_tokens=256`, `repetition_penalty=1,1`. *Không suy rộng tỷ lệ trên mẫu cân bằng 64 ca này thành tỷ lệ toàn tập.*

| Tập | Phiên bản | n | Khớp token + EOS | Khớp chuỗi chuẩn hóa | Dừng EOS đúng `151645` | Đúng dấu `?` theo hành động | Clarify có `?` (/32) | Rewrite không `?` (/32) | Đúng chữ viết ngôn ngữ | Đồng thuận TF↔Gen | Tiền tố khớp TB (token) |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| Validation | **E02-v1** | 64 | **16 (25,00%)** | 18 (28,12%) | 64/64 (100%) | **61/64 (95,31%)** | 32/32 | 29/32 | 64/64 (100%) | **64/64 (100,00%)** | 36,59 |
| Validation | **E02-v2** | 64 | **2 (3,12%)** | 3 (4,69%) | 64/64 (100%) | **57/64 (89,06%)** | 30/32 | 27/32 | 64/64 (100%) | **64/64 (100,00%)** | 20,41 |
| Test | **E02-v1** | 64 | **18 (28,12%)** | 18 (28,12%) | 64/64 (100%) | **58/64 (90,62%)** | 30/32 | 28/32 | 64/64 (100%) | **63/64 (98,44%)** | 27,41 |
| Test | **E02-v2** | 64 | **1 (1,56%)** | 2 (3,12%) | 64/64 (100%) | **56/64 (87,50%)** | 30/32 | 26/32 | 64/64 (100%) | **64/64 (100,00%)** | 6,16 |

**Các bằng chứng quan trọng từ phép kiểm tự sinh:**
1. Hai phép đo cùng kết luận khớp hoặc trượt ở 255/256 lượt. Có 36 lượt cùng khớp, 219 lượt cùng trượt và 1 lượt v1 trên test chỉ khớp khi tự sinh. Chưa xác định nguyên nhân của trường hợp khác biệt.
2. Cả 256 lượt đều dừng bằng EOS 151645. Phép thử ký tự tiếng Việt và tiếng Anh không phát hiện bất thường. Kiểm tra này không thể phát hiện hết lỗi chuyển ngôn ngữ.
3. **V2 giảm tuân thủ loại hành động (dấu `?`):** Dù không đòi khớp từng chữ với nhãn, tỷ lệ tuân thủ dấu hỏi giảm từ **61/64 → 57/64** trên validation (−6,25 pp) và **58/64 → 56/64** trên test (−3,12 pp), chủ yếu do V2 biến thêm đề `rewrite` thành câu hỏi (5/32 trên val, 6/32 trên test, so với 3/32 và 4/32 ở V1). Điều này khớp với thiên lệch tỷ lệ nhãn `clarify` (176/288 = 61%) trong tập hiệu chỉnh v2.
4. **Độ dài tiền tố khớp trung bình sụt mạnh ở V2:** trên test giảm từ **27,41 token** (V1) xuống **6,16 token** (V2), chứng tỏ V2 đổi cấu trúc mở đầu câu gần như ngay lập tức.

![Kiểm tự sinh độc lập](figures/e02_holdout/04_generation_and_agreement.svg)

---

## 5. Chẩn đoán cơ chế lỗi và Độ nhạy kỹ thuật

| Tập | Phiên bản | Khớp toàn nhãn | Sai ngay Token 0 | Sai Token 1–5 | Sai Token 6–20 | Sai Token 21+ | Chỉ sai EOS | Raw đạt → Pen 1,1 trượt | Raw trượt → Pen 1,1 đạt |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|
| Validation | E02-v1 | 890 | 681 | 519 | 576 | 302 | 0 | 232 | 94 |
| Validation | E02-v2 | 169 | 1.180 | 636 | 633 | 348 | 2 | 74 | 52 |
| Test | E02-v1 | 842 | 677 | 528 | 631 | 290 | 0 | 265 | 71 |
| Test | E02-v2 | 152 | 1.180 | 708 | 588 | 339 | 1 | 67 | 47 |

Ba phát hiện kỹ thuật có giá trị trực tiếp cho vòng tối ưu tiếp theo:
1. Khi so hai cách chấm trên cùng dự đoán theo tiền tố đúng, v1 khớp 1.028/2.968 nhãn validation trước phạt lặp và 890/2.968 sau phạt 1,1. Trên test, hai số tương ứng là 1.036 và 842. Chưa đo tự sinh khi tắt phạt lặp. [Phân tích ghép cặp trên validation](E02_VALIDATION_PENALTY.md).
2. **Dịch chuyển lượng tử hóa NF4-train → BF16-inference:** Ở [epoch1.md](../experiments/E02_sft_qlora/E02_fast_20261222T093756+0700/epoch1.md), validation loss của V1 khi đo trên nền lượng tử NF4 4-bit là **0,054408**. Khi nạp cùng adapter đó lên trọng số gốc BF16 đúng với môi trường phục vụ suy luận (không merge), validation loss đo được là **0,087034** (+0,032626). Hai lượt dùng độ chính xác số và quy trình tính khác nhau. Không thể quy toàn bộ chênh lệch cho lượng tử hóa.
3. **Lệch mở đầu (`Token 0`) chiếm tỷ trọng lớn nhất:** Gần **42%** số ca trượt của V2 (1.180/2.816 trên test) sai ngay từ token đầu tiên (gấp gần 1,75 lần V1: 677 ca), còn lỗi chỉ sai EOS gần như bằng 0 (0 ca ở V1, 1–2 ca ở V2).

![Phân tích chuyển trạng thái và vị trí lỗi](figures/e02_holdout/05_flips_and_error_positions.svg)

---

## 6. Kiểm chứng toàn vẹn dữ liệu, chống rò rỉ và tái lập

| Hạng mục | Kết quả xác minh |
|---|---|
| Dữ liệu & SHA-256 manifest | `e02-long-v1`, SHA-256 `d6fbebd36a19fc8d23e063bdaba6ca17ab8eb97a0f0537a70adb470d906ec9d8` · 4/4 tệp (`assignment`, `train`, `validation`, `test`) khớp 100% checksum trong manifest. |
| Quy mô & ranh giới split | Validation: 2.968 dòng (1.484 cặp, 308 họ, 196 block đơn miền, 232.025 token đích, tối đa 813 ≤ 1024). Test: 2.968 dòng (1.484 cặp, 308 họ, 196 block đơn miền, 234.635 token đích, tối đa 816 ≤ 1024). 100% khớp round-trip UTF-8 và EOS `151645`. |
| Trùng chính xác sau chuẩn hóa | Validation vs train gốc (23.742) & train remedial v2 (288): **0 prompt trùng, 0 target trùng**. Test vs train gốc & train remedial v2: **0 prompt trùng, 0 target trùng**. |
| Model & Adapter | Base & tokenizer `Qwen/Qwen2.5-1.5B-Instruct` revision `989aa7980e4cf806f80c7fef2b1adb7bc71aa306` (9/9 tệp khớp). V1 `checkpoint-01484` SHA-256 `359ad51a30a28d7eb6e44f2dec96762bc496ab723ff4ea87f0c693f6efd9713a`; V2 `checkpoint-00036` SHA-256 `4a74c87dc0d6fb5a3a161e807a5f2281fef83d4ba4d42759e00b9f9781329450`. Đã kiểm cả `adapter_config.json` (LoRA r16, alpha 32, 4 phép chiếu attention). |
| Phần cứng & Môi trường | Windows 11, Python 3.11.15 (`.venv-phase04` chạy GPU, `.venv-phase02` tổng hợp & Excel), NVIDIA GeForce RTX 5050 Laptop GPU 8.151 MiB (driver `621.47`), CUDA `12.8`, PyTorch `2.8.0+cu128`, Transformers `4.57.6`, PEFT `0.17.1`, BF16 + SDPA, seed `42`. |
| Hiệu năng thực thi & VRAM | Tổng thời gian GPU ~17 phút cho 11.872 lượt TF (~19,2 mẫu/s) + 256 lượt generate. Đỉnh VRAM cấp phát: **3.241,65 MiB** (TF) và **3.327,46 MiB** (generate) — 0 OOM, 0 lỗi kỹ thuật. |
| Tính nhất quán & Quyền riêng tư | Đối chiếu khớp 100% số dòng, tổng token, checksum 8 tệp CSV trong `status.json`, và `RUN.md` bất biến (`8ad45429...`). Không tạo cache test trong thư mục train; 0 cột văn bản thô trong mọi tệp đầu ra. Excel SHA-256: `4a7436e634898ea07d492fed89c1b78351887c1c7bb75c8a22ae01d58fbb9e71`. |

---

## 7. Kết luận, Điểm yếu còn tồn tại và Đề xuất bước tiếp theo

### 7.1. So sánh hai phiên bản

**E02-v1 giữ nguyên vai trò mặc định đã chọn trước khi mở test.**
- V1 có tỷ lệ khớp trọn nhãn cao hơn v2 ở 40/40 phân nhóm trên mỗi tập, gồm 4 miền, 2 ngôn ngữ, 8 tổ hợp miền và ngôn ngữ, 4 mức độ dài, 2 hành động, 8 tổ hợp độ dài và hành động, 8 tổ hợp miền và hành động và 4 tổ hợp ngôn ngữ và hành động. Phân tích phân nhóm mang tính mô tả.
- [Pilot trước](E02_V2.md) chấm theo ý định và ràng buộc trên 16 đề mới, còn phép đo này kiểm từng token so với một nhãn tham chiếu. Hai tiêu chí khác nhau. Chưa có cơ sở để kết luận v1 hữu ích hơn trên mọi tác vụ hay v2 đã quên kiến thức.

### 7.2. Các điểm yếu còn tồn tại

1. **Ở E02-v1 (bản mặc định):**
   - **Hành động `clarify` trên prompt trung bình/dài/rất dài** còn yếu: Loss `0,40–0,43`, EM chỉ `8,18%–13,28%` trên test (trùng khớp với ghi nhận ở DP-018 rằng V1 hay bỏ thiếu điều kiện trên đề dài).
   - **Khoảng cách tiếng Việt – tiếng Anh:** Tiếng Việt thấp hơn tiếng Anh `−7,01 điểm %` EM trên test (24,87% vs 31,87%), yếu nhất ở `general__vi` (13,07%) và `vi__clarify` (13,18%).
   - **Miền `General` và `Software Engineering`:** EM chỉ ~18,5%–18,7% (thấp hơn một nửa so với ML và Cybersecurity ~38%).
   - **Nhạy cảm với `repetition_penalty = 1,1`:** Làm mất ròng 194 ca EM trên test (−6,54 pp) vì phạt chính các từ khóa/ràng buộc từ prompt gốc.
   - **Chênh lệch NF4→BF16:** Validation loss tăng từ 0,0544 (NF4) lên 0,0870 (BF16).
2. **Ở E02-v2 (bản đối chiếu):**
   - Trên test, 41,9% số mẫu trượt của v2 lệch ở token đầu tiên. Đây có thể là thay đổi cách diễn đạt hoặc sai nội dung, cần kiểm riêng.
3. **Giới hạn phương pháp đo:**
   - Phép đo này kiểm khả năng khớp nhãn `e02-long-v1` (do AI soạn và rà theo quy tắc, có 395/735 mã khung xuất hiện ở cả ba tập theo rủi ro R20) và kiểm tự sinh hành động `?`; **chưa thay thế chấm mù của con người hay đo hiệu quả tác vụ cuối (downstream)** trên tập độc lập.

### 7.3. Đề xuất bước tiếp theo (có thứ tự ưu tiên)

1. **Giữ nguyên cấu hình phục vụ E02-v1** và ghi nhận `e02-long-v1/test.jsonl` đã được mở — không dùng lại tập này để tinh chỉnh hay báo cáo như benchmark chưa từng thấy.
2. **Thử nghiệm ablation chi phí thấp trên `validation` (không đụng `test`):**
   - Kiểm tra `repetition_penalty` ở các mức `1,00` và `1,05` so với `1,10` trên V1 để xem liệu bỏ/giảm phạt lặp có vừa tăng giữ ràng buộc vừa không gây lặp vòng vô hạn hay không.
   - Đánh giá liệu ghép trọng số hoặc calibrate LoRA ở BF16 (thay vì chỉ học trên NF4) có khép khoảng cách loss `0,0544 → 0,0870` hay không.
3. **Nếu xây dựng phiên bản hiệu chỉnh E02-v3 trong tương lai:**
   - Có thể thử trộn lại một phần dữ liệu train cũ và kiểm tra tác động trên validation. Chưa có bằng chứng chọn tỷ lệ trộn.
   - Giảm learning rate xuống `1e-5`–`2e-5`, tập trung bổ sung dữ liệu chất lượng cao cho **nhóm `clarify` dài**, **tiếng Việt**, **General** và **Software Engineering**, và bổ sung bộ test chống hỏi thông tin riêng tư (PII).
   - Đặt cổng duyệt hai tầng trên **validation**: không cho phép tăng loss validation gốc quá ngưỡng nhỏ, đồng thời kiểm lệnh trực tiếp (`control`) và chấm mù trước khi đổi mặc định.
4. **Hoàn thiện nghiệm thu con người và chuyển trục kiến trúc (Phase 2 M2 → Phase 5 RAG):**
   - Khép nghiệm thu độc lập M2 (`DP-010–012`) để có benchmark ngoài `e02-long-v1` thực sự sạch và đánh giá được chất lượng ngữ nghĩa/downstream.
   - Triển khai thử nghiệm **E03 (RAG)** và **E04 (SFT + RAG)** ở Phase 5–6 để kiểm chứng liệu tri thức truy xuất có khắc phục được lỗi thiếu điều kiện ở đề dài chuyên miền mà riêng SFT chưa giải quyết triệt để hay không.
