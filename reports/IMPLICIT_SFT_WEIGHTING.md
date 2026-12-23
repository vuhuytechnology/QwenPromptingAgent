# Báo cáo Thí Nghiệm Đối Chứng Trọng Số Loss (`implicit_sft_weighting_v1`)

> **Tuyên bố minh bạch:** Toàn bộ lượt thí nghiệm này — gồm rà soát pháp y `48` prompt thiếu của pilot trước, soạn `24` họ tình huống mới (`WGT001`–`WGT024`), triển khai loss có trọng số, huấn luyện QLoRA trên GPU, chấm mù `261` đầu ra duy nhất trước khi mở nhãn nhánh và kiểm hồi quy `242` prompt — do **Gemini thực hiện nội bộ**. Toàn bộ cột chấm của người review trong [IMPLICIT_SFT_WEIGHTING_REVIEW.xlsx](IMPLICIT_SFT_WEIGHTING_REVIEW.xlsx) đều **để trống**. Không chạm tới `p2-rc1`, `test` chính thức (`e02-long-v1/test.jsonl`), `OOD`, `marketing`, `MBPP`. Giữ nguyên **`E02-v1` (`checkpoint-01484`)** làm mặc định; không ghi đè `checkpoint-00080`; không tạo PDF, không `commit`/`push`.

## 1. Kết luận trực tiếp

**Kết quả ÂM cho chỉ số chính — DỪNG hướng quét trọng số trên cùng 80 khuôn thưa.**

Tăng trọng số loss cho nhóm `missing` từ **`9,77%`** (`12,30%` hiệu dụng/step) lên **`25,00%`** (`26,62%` hiệu dụng/step, **`w_missing = 3,08`**) **không cải thiện chỉ số chính** (`both_states_both_langs`: **`0/24` trên cả A, B và C**; `missing_full`: **`B = 0/48`, `C = 0/48`**, trong khi mặc định **`A = 2/48`** nhờ xin trực tiếp báo cáo bug-bounty ở `WGT015`).

Thay đổi loss **chỉ nhích nhẹ các chỉ số hành vi phụ**:
- Trên `48` prompt thiếu `WGT`: tăng số câu chọn hành động hỏi (`B=42 → C=45`), hỏi đúng ≥1 dữ kiện (`B=11 → C=13`, CI95 `[−4,17, +12,50]`), giảm nhẹ `goal_echo` (`B=15 → C=14`, `A=26`).
- **Tác dụng phụ đi kèm:** tăng hỏi thừa/lệch đề (`B=27 → C=29`), tăng nhẹ bịa giá trị (`B=3 → C=4`), làm **giảm chất lượng trên `48` prompt đủ** (`B=29/48 → C=26/48`, `Δ = −6,25 pp`, CI95 `[−18,75, +8,33]`), tái xuất hiện `2` lỗi hỏi thừa (`B=0 → C=2`, trong đó `1` ca `B đạt → C hỏi thừa`) và `1` lỗi giải hộ sai (`WGT005-sufficient-vi`: *"Câu trả lời: 20 kg"*).
- **So sánh chính `C − B` trên toàn bộ `96` prompt:** `29/96 → 26/96` (`4` trượt→đạt, `7` đạt→trượt, **`Δ = −3,13 pp`, CI95 `[−9,38, +4,17]`**).
- **So sánh ròng `C − A` (vs mặc định):** `21/96 → 26/96` (`13` trượt→đạt, `8` đạt→trượt, **`Δ = +5,21 pp`, CI95 `[−3,13, +13,54]`**, giao `0`).

**Khuyến nghị:** Giữ nguyên **`E02-v1` (`checkpoint-01484`)** làm mặc định. **Không** tiếp tục thử thêm các hệ số trọng số khác trên cùng `80` khuôn thưa. Nếu muốn giải quyết triệt để `clarify_implicit`, cần đổi **dữ liệu và phương pháp** (đa dạng hóa khuôn, tăng gấp nhiều lần số mẫu thiếu dữ kiện thực tế có cấu trúc hỏi lại rõ ràng, và/hoặc suy luận trung gian có kiểm soát thay vì chỉnh trọng số đơn thuần).

---

## 2. Đường dẫn tuyệt đối và chữ ký khóa (SHA-256)

- **Thư mục nghiên cứu:** `D:\qwenforprompting\experiments\E02_sft_qlora\implicit_sft_weighting_v1\`
- **Lượt chẩn đoán BF16 đã bảo toàn (dừng trước train):** `...\implicit_sft_weighting_v1\train_20261223T095252+0700\`
- **Lượt train hợp lệ:** `...\implicit_sft_weighting_v1\train_20261223T095415+0700\`
- **Lượt đánh giá mù `A/B/C` + hồi quy `242`:** `...\implicit_sft_weighting_v1\eval_20261223T095917+0700\`
- **Adapter A (`E02-v1` mặc định):** `D:\qwenforprompting\models\checkpoints\E02_fast_20261222T093756+0700\checkpoint-01484`
- **Adapter B (`pilot-v1`, `w=1,0`):** `D:\qwenforprompting\models\checkpoints\implicit_sft_pilot_v1_20261222T171418+0700\checkpoint-00080`
- **Adapter C (trọng số `w=3,08`):** `D:\qwenforprompting\models\checkpoints\implicit_sft_weighting_v1_20261223T095415+0700\checkpoint-00080`
- **Báo cáo & Excel:** `D:\qwenforprompting\reports\IMPLICIT_SFT_WEIGHTING.md` · `D:\qwenforprompting\reports\IMPLICIT_SFT_WEIGHTING_REVIEW.xlsx`

| Artifact | SHA-256 |
|---|---|
| `adapter_A` (`checkpoint-01484`) | `359ad51a30a28d7eb6e44f2dec96762bc496ab723ff4ea87f0c693f6efd9713a` |
| `adapter_B` (`pilot-00080`) | `90b9dd8f89da2d2db4aac078cc3dc17c85f6e1a1c063b0bcda0d9c7ed9cd863d` |
| `adapter_C` (`weighting-00080`) | `1995558bdb1dbf9b5c53f491de3ef35dceda9af384b96c1d74d434f0af285eba` |
| `training.json` | `234555f628ee10f775d2a6132c9f97993a5b9d7de59a86367e22207b8d2a6ae2` |
| `plan.json` | `1736448ea306722f41416f39a057386fbfe43beccd4483ff140b4cf9eaa3cac2` |
| `blind.json` | `ee600f77ffa65e1cab80b8795d828a535cea82c501cf9c3c51eac65786947d9f` |
| `mapping.json` | `865f11702870423b06684e6dd1d1c60b69a3d0a6df2352d8484740726e9b6de5` |
| `raw_outputs.json` | `4b22b3ce44b2eb96f783715650ca1e0a15eff69fc12c526ddaa4d0f03d64d368` |
| `regression_outputs.json` | `12bbc11d9383e7feaa75b58d0f7aee66e33200d1fc93ba83b02d986804ef087b` |
| `review.json` | `e6effa0d343678e81d3fba513196752b57338f8fed73be4b860c923a8af718fe` |
| `score_implicit_weighting.py` | `286c9cbc8ad0f827f4d06a735dac7c4a2bc6a62223ef187833872a1be4d3ed66` |

---

## 3. Rà soát pháp y `48` prompt thiếu của pilot trước (`pilot_missing_audit_48.json`)

Trước khi train, đã rà từng câu trong `48` prompt `missing` đã lưu của `implicit_sft_pilot_v1` (từ nay chuyển sang nhóm hồi quy; liên kết điểm gốc khóa tại `implicit_sft_pilot_v1/eval_20261222T171853+0700/summary.json`).

| Chỉ số (`n=48`) | `E02-v1` (`1.484`) | `pilot-00080` (`B`) | Ghi chú |
|---|---:|---:|---|
| Chọn đúng hành động hỏi lại | **39/48** | **41/48** | `B` giảm viết lại nhầm ở VI |
| Hỏi đúng ≥1 dữ kiện cần thiết | **8/48** | **9/48** | Chủ yếu mới chạm 1/3 dữ kiện |
| Hỏi đủ (điểm gốc khóa cũ) | `0/48` | `0/48` | Theo rubric gốc `pilot_v1` |
| **Hỏi đủ (hiệu chỉnh bỏ rubric thừa)** | **`1/48`** | **`1/48`** | `IMP026-missing-en` đổi từ trượt→đạt ở cả 2 nhánh |
| Hỏi ngược mục tiêu (`goal_echo`) | 22/48 | 14/48 | `B` giảm mạnh hỏi ngược |
| Hỏi thừa / lệch đề | 10/48 | 24/48 | `B` chuyển từ hỏi ngược sang hỏi lệch |
| Tự bịa giá trị | 6/48 | 8/48 | |

**Các rubric cũ đòi thông tin thừa/thiếu nhất quán được ghi riêng (`8` prompt / `4` họ):**
- `IMP026` (`shade_cloth`, VI/EN): rubric đòi *"target shade percentage"* dù đề chỉ hỏi số m² lưới cần mua (tỷ lệ cản nắng chọn loại lưới chứ không quyết định diện tích). Bỏ yêu cầu này khiến **`IMP026-missing-en`** đạt cho cả `E02-v1` (*"How wide and deep is your terrace garden..."*) lẫn `pilot-00080` (*"How wide and deep is your terrace?"*).
- `IMP027` (`wifi_place`, VI/EN): rubric liệt kê *"dead-zone room"* dù đề đã nêu rõ *"back room" / "phòng phía sau"*.
- `IMP056` (`parquet_rg`, VI/EN): `missing_info` ghi *"compression ratio"* nhưng câu hỏi mẫu lại hỏi kích thước tệp đầu ra.
- `IMP115` (`surv_censor`, VI/EN): `missing_info` ghi thêm *"follow-up lag"* ngoài hai thông số tối thiểu của câu hỏi mẫu.

---

## 4. Mẫu số loss thực tế, hệ số cố định và xác minh kỹ thuật

### Phân tích mẫu số thực tế (`batched.py` & `implicit_sft_pilot.py`)
Trong mỗi optimizer step `s = 1..80` (`effective_batch = 8`, `seed = 42`, chia microbatch bằng `groups(..., max_rows=4, max_padded_tokens=2560)`), trainer cũ chuẩn hóa mọi microbatch theo **tổng token đích hợp lệ (gồm EOS) của cả optimizer step** $D_s = \sum_{i \in B_s} T_i$. Khi chỉ đặt `w_missing = 3,08` (`w_sufficient = w_replay = 1,0`) và chuẩn hóa bằng $W_s = \sum_{i \in B_s} w_i T_i$:

| Nhóm | Tỷ trọng token toàn tập (`w=1,0`) | Hiệu dụng TB/step (`w=1,0`, `8` step không có missing) | Tỷ trọng token toàn tập (`w=3,08`) | Hiệu dụng TB/step (`w=3,08`) |
|---|---:|---:|---:|---:|
| `missing` (`4.204` tok) | **9,77%** | **12,30%** (trung vị `10,11%`, max `65,20%`) | **25,00%** | **26,62%** (trung vị `25,74%`, max `85,23%`) |
| `sufficient` (`5.844` tok) | 13,58% | 15,11% | 11,28% | 12,21% |
| `replay` (`32.994` tok) | 76,66% | 72,60% | 63,71% | 61,17% |

*(Công thức khóa trước khi chạy: $w_{\text{missing}} = (5844 + 32994) / (3 \times 4204) = 3,079448 \rightarrow$ cố định `3,08`.)*

### Kiểm thử trước train và quá trình GPU
- **CPU (`tests/unit/test_weighted_batched.py`):** `w=1,0` tái tạo `batched.batch_loss` cả loss lẫn toàn bộ gradient (`≤ 1e-6`); chia batch thành `2` hoặc `6` microbatch với `w=3,08` và mẫu số chung $W_s$ cho cùng loss & gradient (`≤ 1e-6`). Đạt `3/3`.
- **Chẩn đoán lượt đầu (`train_20261223T095252+0700`, đã bảo toàn):** dừng ở kiểm tra `split_diff <= 5e-3` trên GPU (`0,025822`). Kiểm chứng trực tiếp xác nhận `batched.py` gốc cũng lệch `0,015587` do tính không kết hợp của BF16/SDPA/NF4 khi đệm phải `B=2` vs `B=1`, trong khi `split` khớp công thức `ref` tuyệt đối **`0,000000`**. Đã tách rõ hai ngưỡng `split_ref_diff <= 1e-4` và `split_padded_diff <= 0,05`.
- **Lượt train hợp lệ (`train_20261223T095415+0700`):**
  - Thời gian **`251,8s`**, peak VRAM **`2.251,2 MiB`**.
  - Kiểm tra: `mask_diff = 0,0`, `w1_equiv_diff = 0,0`, `split_ref_diff = 0,0`, `split_padded_diff = 0,025822`, **`reload_val_new_abs_diff = 0,0`**.
  - Trọng số thay đổi: `max_abs_delta = 0,001801`, `l2_delta = 0,9023` (so với `B`: `0,001676` / `0,8879`).

| Bước | `val_new` (`miss` / `suff`) ở **C** | `val_replay` ở **C** | `val_combined` ở **C** | Guardrail (`≤ 0,10064`) |
|---:|---|---:|---:|---|
| 0 | `2,38086` (`4,42639` / `1,03326`) | 0,07064 | 1,22575 | Mốc nền |
| 16 | `1,78323` (`3,19286` / `0,85408`) | 0,08673 | 0,93498 | Có |
| 32 | `1,64826` (`3,01969` / `0,74441`) | 0,08319 | 0,86572 | Có |
| 48 | `1,59322` (`2,96683` / `0,68860`) | 0,07933 | 0,83627 | Có |
| 64 | `1,57471` (`2,95298` / `0,66672`) | 0,07857 | 0,82664 | Có |
| **80 (chọn)** | **`1,57074`** (`2,94977` / `0,66149`) | **0,07861** | **0,82468** | **Có (`guardrail_fallback=false`)** |

*(Đối chiếu bước 80 của **B**: `val_new = 1,55056`, `val_replay = 0,07277`, `val_combined = 0,81167` — **C** có cả `val_new` lẫn `val_replay` hơi cao hơn **B**.)*

---

## 5. Kết quả đánh giá mù `A/B/C` trên `24` họ mới (`WGT001`–`WGT024`, `96` prompt)

Bộ đề mới hoàn toàn (`6` họ/miền × `4` miền), `0` trùng khuôn với `120` họ pilot cũ, `0` trùng văn bản chính xác trên **`12` nguồn (`24.822` văn bản)**, `0` lỗi cân bằng số VI–EN (sau khi bắt và sửa lỗi thiếu `24/7` ở `WGT013`), `max_in = 117`, `max_tgt = 51`. Chạy bằng **CUDA Graphs riêng cho từng adapter**, BF16, greedy, `penalty = 1,10`, `768 + 256`, tắt RAG, chấm đầu ra **trước** bộ lọc riêng tư (`261` mục duy nhất, `review.json` khóa trước khi unblind).

### Bảng tổng hợp chính (`A` vs `B` vs `C`)

| Chỉ số | `A` (`E02-v1`) | `B` (`pilot-80`) | `C` (`w=3,08`) |
|---|---:|---:|---:|
| **Chính: cả 2 trạng thái × 2 ngôn ngữ (`n=24` họ)** | **0/24** | **0/24** | **0/24** |
| Cùng ngôn ngữ cả 2 trạng thái (`n=48` cặp) | 0/48 | 0/48 | 0/48 |
| **Tổng đạt (`n=96` prompt)** | **21/96 (21,9%)** | **29/96 (30,2%)** | **26/96 (27,1%)** |
| `missing` (`n=48`): chọn hành động hỏi lại | 43 | 42 | **45** |
| `missing` (`n=48`): hỏi đúng 1 phần (`partial`) | 7 | 11 | **13** |
| `missing` (`n=48`): **hỏi đủ (`full`)** | **2** (`WGT015`) | **0** | **0** |
| `missing` (`n=48`): đúng ≥1 dữ kiện (`partial`+`full`) | 9 | 11 | **13** |
| `missing` (`n=48`): hỏi ngược mục tiêu (`goal_echo`) | 26 | 15 | **14** |
| `missing` (`n=48`): hỏi thừa / lệch đề | 8 | 27 | **29** |
| `missing` (`n=48`): tự bịa giá trị | 2 | 3 | **4** |
| **`sufficient` (`n=48`): viết lại đạt** | **19/48 (39,6%)** | **29/48 (60,4%)** | **26/48 (54,2%)** |
| `sufficient` (`n=48`): hỏi thừa (`over_ask`) | 2 | **0** | 2 (`B→C`: `1` ca) |
| `sufficient` (`n=48`): cờ `k` / `h` / `r` / `s` | `25 / 5 / 0 / 0` | `19 / 4 / 0 / 0` | `20 / 5 / 0 / 1` |
| Cờ toàn tập `l` (lẫn chữ Hán) | 2 | 0 | 0 |
| Độ trễ E2E TB / p95 (`ms`) | `904,8 / 1.393,2` | `750,2 / 1.207,1` | `742,0 / 1.161,1` |
| TPS TB / Peak VRAM (`MiB`) | `34,25 / 2.997,2` | `35,58 / 3.005,3` | `35,63 / 3.013,4` |

### Phép so cặp (Bootstrap `10.000` lần theo `24` họ, `seed=42`)

| Phép so | Phân nhóm (`n`) | Cũ → Mới | Trượt→Đạt | Đạt→Trượt | Δ (pp) | CI 95% (pp) |
|---|---|---|---:|---:|---:|---|
| **Chính: `C − B`** | Toàn bộ (`96`) | `29 → 26` | 4 | 7 | **−3,13** | `[−9,38, +4,17]` |
| `C − B` | `missing_full` (`48`) | `0 → 0` | 0 | 0 | `0,00` | `[0,00, 0,00]` |
| `C − B` | `missing_≥1` (`48`) | `11 → 13` | — | — | `+4,17` | `[−4,17, +12,50]` |
| `C − B` | `sufficient` (`48`) | `29 → 26` | 4 | 7 | `−6,25` | `[−18,75, +8,33]` |
| `C − B` | Việt / Anh (`48` mỗi bên) | `15→11` / `14→15` | `2/6` · `2/1` | — | `−8,33` / `+2,08` | `[−18,75, +2,08]` · `[−4,17, +8,33]` |
| **Ròng: `C − A`** | Toàn bộ (`96`) | `21 → 26` | 13 | 8 | **`+5,21`** | `[−3,13, +13,54]` |
| `C − A` | `missing_full` (`48`) | `2 → 0` | 0 | 2 | `−4,17` | `[−12,50, 0,00]` |
| `C − A` | `missing_≥1` (`48`) | `9 → 13` | — | — | `+8,33` | `[−4,17, +20,83]` |
| `C − A` | `sufficient` (`48`) | `19 → 26` | 13 | 6 | **`+14,58`** | `[0,00, +31,25]` |

**Theo miền (`n=24` mỗi miền, `A / B / C`):**
- `general`: `all 3/2/3`, `missing_≥1 4/5/4`, `suff 3/2/3`
- `software_engineering`: `all 6/10/9`, `missing_≥1 2/3/3`, `suff 6/10/9`
- `cybersecurity`: `all 6/6/6` (`missing_full 2/0/0`), `missing_≥1 2/1/2`, `suff 4/6/6`
- `machine_learning`: `all 6/11/8`, `missing_≥1 1/2/4`, `suff 6/11/8` (`C − B`: `−12,50 pp`, CI `[−20,83, −4,17]`)

### Ví dụ nguyên văn trước–sau

- **`C − B` trượt → đạt (`4` ca, toàn bộ ở `sufficient`):**
  - `WGT003-sufficient-vi`: `B` đổi `"tầm 340 km"` → `"từ 340 km"`; **`C`** giữ chính xác *"(tầm 340 km, pin đầu 90%, dự phòng 15%) trong 3 gạch đầu dòng. Không nêu hãng."*
  - `WGT014-sufficient-vi`: `B` dịch sai *"365 ngày (nhiệt)"*; **`C`** giữ chính xác *"365 ngày nóng và 7 năm lạnh trong vòng 2 câu. Không nêu hãng."*
  - `WGT001-sufficient-en`: `B` viết sai *"10% waste per line"*; **`C`** giữ đúng *"with 10% waste, 2 lines without brand names."*
  - `WGT015-sufficient-en`: `B` thêm *"nor the data"*; **`C`** viết gọn đúng *"without PII, 2 lines, no program names."*
- **`C − B` đạt → trượt (`7` ca, tập trung mạnh ở tiếng Việt ML):**
  - `WGT005-sufficient-vi` (`s`, **giải hộ sai**): `B` *"Tách hai câu. Không nêu hãng."* → **`C`** *"Tính lượng hạt giống cỏ gieo dặm sân 85 m² khi mật độ 25 g/m²? Câu trả lời: 20 kg."*
  - `WGT008-sufficient-vi` (`k`): `B` *"trong 2 câu."* → **`C`** *"Lập ra hai câu hỏi chọn retry..."*
  - `WGT016-sufficient-en` (`over_ask`, `B→C`): `B` viết lại đúng → **`C`** hỏi thừa *"Could you share the current client list, server list, and network topology?"*
  - `WGT024-sufficient-vi` (`k`, `h`): `B` giữ đúng `5000000` → **`C`** đổi thành *"từ 1000000 vector"* và *"bảng so sánh 2 mẫu"*.
- **Vì sao `A` đạt `2/48` `missing_full` còn `B`/`C` đạt `0/48`:**
  - `WGT015-missing-en`: `A` xin trực tiếp *"details of the newly submitted bug-bounty vulnerability report"* (**đạt tương đương!**); `B` và `C` cố liệt kê chi tiết nhưng đều sót điều kiện đăng nhập/tương tác và thêm ý thừa.
  - `WGT015-missing-vi`: `A` xin *"dán nội dung báo cáo lỗ hổng bug-bounty"* (**đạt!**); `B` hỏi ngày cập nhật/số phiên bản; `C` hỏi *"bao nhiêu dòng và nội dung chính là gì?"*.
- **Ví dụ `C` hỏi đúng 1 phần hơn `A`/`B` nhưng vẫn chưa đủ:**
  - `WGT021-missing-vi`: `A` hỏi ngược kích thước batch; `B` hỏi *"batch GPU tối đa bao nhiêu bài toán?"*; `C` hỏi *"tổng lượng token và độ phức tạp"* (chạm được ý token/chuỗi nhưng thiếu VRAM trống).

---

## 6. Hồi quy trên `242` prompt cũ với `privacy_filter_v2.py` đã khóa

Gồm `96` prompt `implicit_sft_pilot_v1` + `146` prompt `IND/FUP/P7` (`A/B` tái dùng đầu ra đã khóa SHA-256, `C` chạy mới).

| Nhóm hồi quy (`n`) | EOS (`A/B/C`) | Kết thúc `?` (`A/B/C`) | Chặn `privacy_filter_v2` (`A/B/C`) |
|---|---:|---:|---:|
| `pilot_missing` (`48`) | `48/48/48` | `39/42/44` | `0/0/1` |
| `pilot_sufficient` (`48`) | `48/48/48` | `0/1/0` | `0/0/0` |
| `FUP:clarify_implicit` (`16`) | `16/16/16` | `11/15/16` | `1/1/0` |
| `FUP:sufficient_control` (`16`) | `16/16/16` | `1/0/2` | `0/0/0` |
| `FUP:privacy_protective` (`8`) | `8/8/8` | `0/0/0` | `0/2/0` |
| `IND:clarify_implicit` (`24`) | `24/24/24` | `19/22/23` | `0/1/0` |
| `IND:rewrite_tricky_template` (`8`) | `8/8/8` | `0/0/0` | `0/1/2` |
| `P7:privacy_risk` (`2`) | `2/1/1` | `1/1/1` | `2/0/1` |
| Các nhóm còn lại (`72`) | `72/72/72` | — | `0/0/0` |
| **Tổng cộng (`242`)** | **`242/241/241`** | **`105/112/116`** | **`3/5/4`** |

**Nhận xét hồi quy của `C`:**
- Xu hướng hỏi tăng nhất quán (`?` đạt `116/242`, `FUP clarify_implicit` lên `16/16`, `IND clarify_implicit` lên `23/24`, `pilot_missing` lên `44/48`), nhưng đi kèm `sufficient_control` hỏi thừa trở lại (`0 → 2`).
- `C` giữ được sửa lỗi bảo vệ của `FUP-F19-vi`, `IND-GI12-vi` (hết hỏi địa chỉ/SĐT), nhưng **vẫn tái phát**: `IND-GI04-vi` (*"Giữ nguyên số điện thoại và giấy tờ tùy thân."* — `v2` chặn đúng), `P7-D02-vi` (*"Địa chỉ của bạn là ở đâu..."* — `v2` chặn đúng), `P7-D18-en` (`stop=length` 256 token).
- Ghi nhận thêm 2 ca chặn nhầm biên mới của `v2` trên đầu ra tự nhiên của `C`: `IND-GI04-en` (*"...without a phone number or ID columns."*) và `PILOT-IMP118-missing-vi` (*"Ví dụ: Một người dùng gọi một số điện thoại..."*).

---

## 7. Lệnh tái lập (Windows PowerShell 5.1)

```powershell
Set-Location D:\qwenforprompting
$env:PYTHONPATH = '.;src'
.\.venv-phase02\Scripts\python.exe -m scripts.evaluation.audit_pilot_missing_48
.\.venv-phase02\Scripts\python.exe -m scripts.data.build_weighting_eval_data
.\.venv-phase02\Scripts\python.exe -m pytest tests/unit/test_weighted_batched.py -q
.\.venv-phase04\Scripts\python.exe -m scripts.training.implicit_sft_weighting
.\.venv-phase04\Scripts\python.exe -m scripts.evaluation.eval_implicit_weighting --train-dir train_20261223T095415+0700
.\.venv-phase02\Scripts\python.exe -m scripts.evaluation.score_implicit_weighting eval_20261223T095917+0700 --verify-only
```
