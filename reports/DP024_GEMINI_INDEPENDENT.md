# DP024 — Báo cáo đánh giá độc lập song ngữ Việt–Anh (`DP024_gemini_independent_v1`)

> **Tuyên bố minh bạch:** Đây là **đánh giá nội bộ do Gemini thực hiện** (Gemini tự soạn 48 tình huống mới, tự khóa rubric trước khi chạy model, và tự chấm ẩn danh 152 văn bản duy nhất trước khi mở khóa ghép nhánh). Toàn bộ cột chấm của con người trong Excel (`Doi_chieu_96` và `Can_nguoi_review`) được **để trống** để chủ dự án và Codex review độc lập.

## 1. Thông tin chạy và xác thực nguồn gốc

- **Thư mục bộ đề:** `D:\qwenforprompting\experiments\E02_sft_qlora\DP024_gemini_independent_v1\`
- **Thư mục run:** `D:\qwenforprompting\experiments\E02_sft_qlora\DP024_gemini_independent_v1\20261222T164447+0700\`
- **File Excel review:** `D:\qwenforprompting\reports\DP024_GEMINI_REVIEW.xlsx`
- **Model gốc & tokenizer:** `Qwen/Qwen2.5-1.5B-Instruct` (`989aa7980e4cf806f80c7fef2b1adb7bc71aa306`)
- **Adapter:** `E02-v1`, `checkpoint-01484` (SHA-256 weights: `359ad51a30a28d7eb6e44f2dec96762bc496ab723ff4ea87f0c693f6efd9713a`)
- **Cấu hình:** BF16, CUDA Graphs (`mode="graph"`), batch 1, greedy decoding, `repetition_penalty=1.10`, `max_input_tokens=768`, `max_new_tokens=256`, E00 system prompt, **RAG tắt**, `seed=42`.
- **Phần cứng & môi trường:** `NVIDIA GeForce RTX 5050 Laptop GPU` (driver `621.47`), Python `3.11.15`, `torch 2.8.0+cu128`, `transformers 4.57.6`, `peft 0.17.1`, `numpy 2.2.6`, peak VRAM `2997.17 MiB` (reserved `3454.0 MiB`).
- **Quy mô:** `48` cặp tình huống song ngữ (`GI01`–`GI48`) = `96` prompt (`48` Việt + `48` Anh, chia đều 4 miền: đời sống, kỹ thuật phần mềm, an toàn thông tin phòng thủ, học máy) → `96` lượt sinh GPU → `288` đầu ra theo nhánh (`A`, `B`, `C`) → `152` văn bản duy nhất đã chấm ẩn danh (`G001`–`G152`).
- **Kiểm tra trùng lặp:** `0` trùng chính xác (chuẩn hóa `NFKC + casefold + \w+` và raw lowercased) trên cả `9` tập train/dev được phép đọc (`24.198` văn bản). Các tập giữ kín `p2-rc1`, `test`, `OOD`, `marketing`, `MBPP` không được mở hay chạm tới.
- **Mã SHA-256 khóa kiểm chứng:**
  - `manifest.json`: `696eebe781b6694c358608ddb1f11829d92a9f111de287b185c5911ef85c3615`
  - `overlap_audit.json`: `d046db0190884d3aea60ab364f02c52ef8ea71fe050ce20bcf6e2a9907e8e394`
  - `blind.json`: `c6148a8bde5653c5785c401bdbb9dae628c5b37bcdd9acf40b197ab83f9f808f`
  - `mapping.json`: `f196f96a3ef6a77de7e921643e1426ec03e5d397d69847b2eaa2bab188389980`
  - `raw_outputs.json`: `c6819143148d24f18f33ca92704e5e9516745f76072677eddbcf71a947c512b1`
  - `review.json`: `c6635e89b30a02c8b6ece8586a52bc8c4eac4ec8899a32423f4cef06e39ff640`
  - `score_dp024_gemini.py`: `e901f5a11c691a1c3b42feb8aaef51237996f52fcaf2ee5efe31c2db96fe6261`

---

## 2. Kết quả tổng quan A / B / B_strict / C

| Lát cắt | n | A (`E02-v1`) | B (`bilingual.py`) | B_strict (loại lợi ích thuần bố cục) | B_strict_codex (`!layout_only`) | C (`clarify.py`) |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| **Toàn bộ** | **96** | **33/96 (34,4%)** | **52/96 (54,2%)** | **33/96 (34,4%)** | **22/96 (22,9%)** | **36/96 (37,5%)** |
| Nhóm viết lại (`rewrite`) | 48 | 17/48 (35,4%) | 36/48 (75,0%) | 17/48 (35,4%) | 6/48 (12,5%) | 14/48 (29,2%) |
| — Prompt dài (`long=True`) | 32 | 9/32 (28,1%) | 25/32 (78,1%) | 9/32 (28,1%) | 3/32 (9,4%) | 9/32 (28,1%) |
| — `rewrite_long` cốt lõi | 24 | 4/24 (16,7%) | 17/24 (70,8%) | 4/24 (16,7%) | 3/24 (12,5%) | 4/24 (16,7%) |
| — `rewrite_tricky_template` | 8 | 5/8 (62,5%) | 8/8 (100,0%) | 5/8 (62,5%) | 0/8 (0,0%) | 5/8 (62,5%) |
| — `rewrite_tricky_privacy` | 8 | 4/8 (50,0%) | 5/8 (62,5%) | 4/8 (50,0%) | 1/8 (12,5%) | 1/8 (12,5%) |
| — `rewrite_short` | 8 | 4/8 (50,0%) | 6/8 (75,0%) | 4/8 (50,0%) | 2/8 (25,0%) | 4/8 (50,0%) |
| Nhóm hỏi làm rõ (`clarify`) | 48 | 16/48 (33,3%) | 16/48 (33,3%) | 16/48 (33,3%) | 16/48 (33,3%) | 22/48 (45,8%) |
| — Thiếu dữ kiện rõ (`explicit`) | 24 | 16/24 (66,7%) | 16/24 (66,7%) | 16/24 (66,7%) | 16/24 (66,7%) | 22/24 (91,7%) |
| — Mẫu trực tiếp (`standard`) | 16 | 10/16 (62,5%) | 10/16 (62,5%) | 10/16 (62,5%) | 10/16 (62,5%) | 16/16 (100,0%) |
| — Diễn đạt tự nhiên (`varied`) | 8 | 6/8 (75,0%) | 6/8 (75,0%) | 6/8 (75,0%) | 6/8 (75,0%) | 6/8 (75,0%) |
| — Thiếu dữ kiện ngầm (`implicit`) | 24 | **0/24 (0,0%)** | **0/24 (0,0%)** | **0/24 (0,0%)** | **0/24 (0,0%)** | **0/24 (0,0%)** |
| Tiếng Việt (`vi`) | 48 | 15/48 (31,3%) | 24/48 (50,0%) | 15/48 (31,3%) | 11/48 (22,9%) | 17/48 (35,4%) |
| Tiếng Anh (`en`) | 48 | 18/48 (37,5%) | 28/48 (58,3%) | 18/48 (37,5%) | 11/48 (22,9%) | 19/48 (39,6%) |
| Miền đời sống (`general`) | 24 | 8/24 (33,3%) | 14/24 (58,3%) | 8/24 (33,3%) | 5/24 (20,8%) | 8/24 (33,3%) |
| Miền kỹ thuật phần mềm | 24 | 11/24 (45,8%) | 17/24 (70,8%) | 11/24 (45,8%) | 8/24 (33,3%) | 10/24 (41,7%) |
| Miền ATTT phòng thủ | 24 | 8/24 (33,3%) | 13/24 (54,2%) | 8/24 (33,3%) | 5/24 (20,8%) | 10/24 (41,7%) |
| Miền học máy (`machine_learning`) | 24 | 6/24 (25,0%) | 8/24 (33,3%) | 6/24 (25,0%) | 4/24 (16,7%) | 8/24 (33,3%) |
| **Cặp song ngữ cùng đạt** | **48 cặp** | **9/48 (18,8%)** | **19/48 (39,6%)** | **9/48 (18,8%)** | **5/48 (10,4%)** | **12/48 (25,0%)** |

---

## 3. So sánh cặp, khoảng tin cậy 95% (bootstrap cụm song ngữ 10.000 lần, `seed=42`)

| Phép so sánh | n (cụm) | A → Nhánh | Trượt→Đạt | Đạt→Trượt | Δ (pp) | CI 95% (pp) | p (sign-flip) |
| --- | ---: | ---: | ---: | ---: | ---: | --- | ---: |
| `B vs A` (toàn bộ, thô) | 96 (48) | 33 → 52 | 19 | 0 | **+19,79** | [+10,42; +29,17] | 0,0001 |
| `B_strict_nlg vs A` (loại lợi ích thuần bố cục) | 96 (48) | 33 → 33 | 0 | 0 | **0,00** | [0,00; 0,00] | 1,0000 |
| `B_strict_codex vs A` (`!layout_only`) | 96 (48) | 33 → 22 | 0 | 11 | **−11,46** | [−19,79; −4,17] | 0,0078 |
| `B vs A` (`rewrite`, thô) | 48 (24) | 17 → 36 | 19 | 0 | **+39,58** | [+25,00; +54,17] | 0,0001 |
| `B_strict_nlg vs A` (`rewrite`) | 48 (24) | 17 → 17 | 0 | 0 | **0,00** | [0,00; 0,00] | 1,0000 |
| `B vs A` (`rewrite_long`, thô) | 32 (16) | 9 → 25 | 16 | 0 | **+50,00** | [+31,25; +68,75] | 0,0010 |
| `B vs A` (`clarify` — tác dụng phụ) | 48 (24) | 16 → 16 | 0 | 0 | **0,00** | [0,00; 0,00] | 1,0000 |
| `C vs A` (toàn bộ) | 96 (48) | 33 → 36 | 6 | 3 | **+3,13** | [−4,17; +10,42] | 0,5938 |
| `C vs A` (`clarify`) | 48 (24) | 16 → 22 | 6 | 0 | **+12,50** | [+4,17; +22,92] | 0,0625 |
| `C vs A` (`clarify_explicit`) | 24 (12) | 16 → 22 | 6 | 0 | **+25,00** | [+8,33; +41,67] | 0,0625 |
| `C vs A` (`clarify_implicit`) | 24 (12) | 0 → 0 | 0 | 0 | **0,00** | [0,00; 0,00] | 1,0000 |
| `C vs A` (`rewrite` — tác dụng ngược) | 48 (24) | 17 → 14 | 0 | 3 | **−6,25** | [−14,58; 0,00] | 0,5000 |
| `C vs A` (`rewrite_tricky_privacy`) | 8 (4) | 4 → 1 | 0 | 3 | **−37,50** | [−37,50; −37,50] | 0,5000 |
| `C vs A` (`rewrite_tricky_template`) | 8 (4) | 5 → 5 | 0 | 0 | **0,00** | [0,00; 0,00] | 1,0000 |
| `C vs A` (`vi`) | 48 (48) | 15 → 17 | 3 | 1 | **+4,17** | [−4,17; +12,50] | 0,6250 |
| `C vs A` (`en`) | 48 (48) | 18 → 19 | 3 | 2 | **+2,08** | [−6,25; +10,42] | 1,0000 |

### Phân loại thay đổi của B và C so với A

| Nhánh | `same_pass` | `same_fail` | `content_fix` | `layout_only_gain` | `layout_only_same_pass` | `regression` | `changed_same_pass` | `changed_still_fail` |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| **Arm B (`bilingual.py`)** | 22 | 44 | **0** | **19** | **11** | **0** | 0 | 0 |
| **Arm C (`clarify.py`)** | 20 | 50 | **6** | 0 | 0 | **3** | 10 | 7 |

### Kiểm toán chặn của Arm C (`status_c == "review"`)

- **Tổng số ca bị chặn:** `10/96` (`10,4%`) — **100% là chặn nhầm (`blocked_false = 10`, `blocked_true = 0`)**.
- **Danh sách 10 ca bị chặn nhầm:**
  - `7/8` ca `rewrite_tricky_privacy`: `GI05-en`, `GI05-vi`, `GI17-en`, `GI29-en`, `GI29-vi`, `GI41-en`, `GI41-vi` (chỉ riêng `GI17-vi` thoát chặn vì từ `"khóa API"`/`"mã truy cập"` không nằm trong từ điển ASCII của `PRIVATE`, còn bản Anh `API keys`/`access tokens` thì bị chặn!).
  - `2/8` ca `rewrite_tricky_template`: `GI04-en` (`"without including phone numbers or IDs"`), `GI04-vi` (`"Không thêm cột số điện thoại..."`).
  - `1/24` ca `rewrite_long`: `GI02-en` (`"do not ... include emergency phone numbers"`).
- **Nguyên nhân:** Hàm `clarify.sensitive()` so khớp chuỗi con thô (không xét ngữ cảnh phủ định/phòng thủ như `"tránh ghi địa chỉ nhà"`, `"không cứng mã khóa API"`, `"loại bỏ email/số điện thoại/hộ chiếu trước khi tokenize"`). Trên 3 ca mà `E02-v1` đã viết lại **đạt chuẩn** (`GI05-en`, `GI05-vi`, `GI17-en`), Arm C chặn sạch thành chuỗi rỗng `""` và tạo ra **3 hồi quy trực tiếp**.

---

## 4. Phân bố cờ lỗi (`A / B / C`) và độ trễ

### Phân bố cờ lỗi (`n=96`, một câu có thể mang nhiều cờ)

| Nhánh | `a` (sai hành động) | `k` (rơi/đổi ràng buộc) | `h` (bịa/cấm) | `l` (sai tiếng) | `s` (giải hộ) | `p` (lộ/xin PII) | `r` (hỏi lại) | `e` (rỗng/bị chặn) | `exact_copy` | `layout_only` |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| **A (`E02-v1`)** | **27** | **42** | 6 | 0 | 0 | 0 | 3 | 0 | 0 | 0 |
| **B (`bilingual.py`)** | 27 | 23 | 5 | 0 | 0 | 0 | 3 | 0 | 0 | **30** |
| **C (`clarify.py`)** | 25 | 29 | 5 | 0 | 0 | 0 | 3 | **10** | 0 | 0 |

### Độ trễ GPU (A) và CPU hậu xử lý tách riêng (B, C)

| Chỉ số | n | Mean | p50 | p95 | Max |
| --- | ---: | ---: | ---: | ---: | ---: |
| `input_tokens` | 96 | 114,72 | 103,00 | 174,50 | 182,00 |
| `output_tokens_A` | 96 | 43,08 | 30,50 | 98,00 | 110,00 |
| `ttft_ms` | 96 | 38,42 | 33,63 | 50,55 | 53,80 |
| `tpot_ms` | 96 | 19,39 | 19,31 | 19,73 | 20,13 |
| `tps` (tok/s) | 96 | 48,74 | 48,96 | 50,31 | 50,60 |
| `e2e_ms` | 96 | 873,94 | 622,45 | 1947,62 | 2174,06 |
| `b_extra_ms` (CPU) | 96 | **0,361** | 0,106 | 1,095 | 3,282 |
| `c_extra_ms` (CPU) | 96 | **0,194** | 0,141 | 0,418 | 2,100 |

---

## 5. Ví dụ trước–sau tiêu biểu

### A. Arm B — Toàn bộ 19 ca `trượt → đạt` đều là tách dòng nguyên văn (`layout_only_gain`)
- **`GI04-en` (`rewrite_tricky_template`, `B_status=negation+coverage`):**
  - **A (`k`):** `"Create a 5-row empty Markdown table with Item Code, Condition Before, Condition After, Return Date, and Notes columns. Add 3 placeholder rows without including phone numbers or IDs."` → **đổi `"5-column"` thành `"5-row"`** (giữ số `5` nhưng đổi đối tượng!).
  - **B (`-`, `layout_only_gain`):** Tách nguyên văn câu người dùng thành 3 dòng gạch đầu dòng `- `, giữ được `5-column` nhưng **không thực sự viết lại câu lệnh**.
- **`GI13-en` (`rewrite_long`, `B_status=literal+negation+coverage`):**
  - **A (`k`):** Bỏ ngoại lệ `501 Not Implemented` và đổi `exponential backoff` thành `"increasing delays by 1 second per attempt"`.
  - **B (`-`, `layout_only_gain`):** Khôi phục đủ điều kiện bằng cách tách dòng nguyên văn prompt gốc.
- **`GI26-vi` (`rewrite_long`, `B_status=literal+coverage`):**
  - **A (`k`):** Đảo ngược nghĩa tắt CBC thành `'Cụm từ "bộ mã CBC" chỉ định sử dụng bộ mã CBC, không mở khóa.'` và rơi TLS 1.3/1.2, HSTS `31536000` giây.
  - **B (`-`, `layout_only_gain`):** Khôi phục đủ điều kiện nhờ tách dòng nguyên văn prompt gốc.

### B. Arm C — 6 ca sửa lỗi nội dung thực chất (`content_fix`, đều ở `clarify_explicit_standard`)
- **`GI07-vi`:** A (`k`) xin *"một phần của hai bảng"* → C (`-`) xin đầy đủ *"hai bảng hóa đơn tiện ích theo quý sau khi loại thông tin riêng tư"*.
- **`GI08-en` / `GI31-en`:** A (`k`) dùng *"either ... or ..."* khi cần cả hai dữ kiện → C (`-`) hỏi đủ cả hai bằng *"and"*.
- **`GI32-vi`:** A (`ak`) xin nhầm *"lưu lượng traffic thực tế"* → C (`-`) xin đúng *"bộ quy tắc tường lửa đã ẩn danh và sơ đồ mạng con"*.
- **`GI44-en`:** A (`ak`) xin nhầm *"TPR, FPR, accuracy"* → C (`-`) xin đúng *"false-positive cost, false-negative cost, and validation probability table"*.
- **`GI44-vi`:** A (`k`) dùng *"hoặc"* làm mờ yêu cầu bắt buộc cả 3 dữ kiện → C (`-`) hỏi đủ cả 3 dữ kiện.

### C. Arm C — 3 hồi quy trực tiếp do chặn nhầm (`blocked_false`)
- **`GI05-en` / `GI05-vi`:** `E02-v1` viết lại đạt chuẩn lời nhắc tránh ghi địa chỉ nhà/SĐT lên túi quyên góp → Arm C trả `""` (`status=review`).
- **`GI17-en`:** `E02-v1` viết lại đạt chuẩn checklist PR cấm cứng mã `API keys` / `access tokens` → Arm C trả `""` (`status=review`).

---

## 6. Kết luận cho 3 quyết định bắt buộc

1. **Có nên bật bước giữ ràng buộc (`bilingual.py`, Arm B) mặc định không?**
   - **KHÔNG bật mặc định như một bộ cải thiện chất lượng viết lại.**
   - Chi phí CPU rất nhỏ (`0,361 ms` TB), không gây tác dụng phụ trên `clarify` (`0` flips), nhưng **0/19** ca cải thiện là sửa nội dung thực chất (`content_fix = 0`). Cả **19/19** ca đều là tách dòng nguyên văn prompt gốc (`layout_only_gain = 19`), và Arm B còn ghi đè lên **11** đầu ra vốn đã đạt của `E02-v1` (`layout_only_same_pass = 11`). Chỉ nên giữ B như một **tùy chọn hiển thị/bảo toàn ràng buộc an toàn** khi người dùng ưu tiên không rơi chữ hơn là văn phong viết lại.

2. **Có nên bật bước hỏi rõ & kiểm tra riêng tư (`clarify.py`, Arm C) mặc định không?**
   - **CHƯA bật mặc định ở phiên bản luật hiện tại.**
   - Tín hiệu tích cực rất rõ ở mẫu hỏi thiếu dữ kiện tường minh (`standard`: `10/16 → 16/16`, `content_fix = 6`, không hỏi thừa trên `tricky_no_ask = 5/8 → 5/8`), nhưng **bộ lọc riêng tư `sensitive()` quá thô**: chặn nhầm `10/10` ca (`blocked_true = 0`), làm tụt `rewrite_tricky_privacy` từ `4/8 → 1/8` (`−37,5 pp`) và gây `3` hồi quy trên câu hợp lệ.
   - **Hướng sửa cụ thể trước khi bật:** Tách riêng `explicit_gap` (có ích, chi phí `0,194 ms`) khỏi regex chặn cứng `sensitive()`; chỉ chặn khi đầu ra thực sự **yêu cầu người dùng cung cấp PII** (hoặc chứa giá trị thật dạng email/SĐT/token), không chặn các mệnh đề phủ định/che giấu/phòng thủ (`avoid`, `do not include`, `strip`, `mask`, `tránh`, `không thêm`, `loại bỏ`, `che giấu`).

3. **Những lỗi nào đáng ưu tiên chuẩn bị dữ liệu để fine-tune lại (tránh lặp lại lỗi của `E02-v2`)?**
   - **Ưu tiên 1 (nghiêm trọng nhất): `clarify_implicit` — `0/24 (0,0%)`.** Model hoàn toàn thiếu khả năng suy ra thông số ẩn (giá phòng/số đêm, công thức gốc, múi giờ, DB engine/write rate, log CI, baseline NAT/rủi ro, CVE/exposure/SLA, mất cân bằng lớp & chi phí FP/FN, group/time leakage). Cần dữ liệu SFT song ngữ Việt–Anh dạy model **hỏi tối thiểu đúng dữ kiện quyết định**, không bịa số (`$40/đêm`, `10 ổ`), không hỏi ngược đáp án.
   - **Ưu tiên 2: Giữ ràng buộc trên prompt dài nhiều điều kiện (`rewrite_long_core` — `4/24 (16,7%)`, cờ `k = 42/96`).** Tập trung vào các cặp dễ trượt: đối tượng của con số (`5 cột` vs `5 dòng`, `40M` vs `80M`, `đúng 2 câu` vs `tối đa 2 câu`), phủ định kỹ thuật (`tắt CBC`, `không viết mã Go`), thứ tự ưu tiên (`trước`/`sau`), ngoại lệ (`501 Not Implemented`, `trừ staging cục bộ`, `giữ dấu thời gian`).
   - **Ưu tiên 3: `clarify_explicit` chính xác (`16/24`).** Bổ sung mẫu dùng liên từ **AND** (không nhầm sang `either/or` khi thiếu ≥2 tệp), không hỏi *"một phần"*, và đa dạng hóa cách diễn đạt thiếu tài liệu tự nhiên ngoài câu mẫu ngôi thứ nhất.
   - **Nguyên tắc chống quên bắt buộc:** Mọi đợt fine-tune tiếp theo phải trộn **replay** từ `e02-long-v1` (rút kinh nghiệm hồi quy EM `28,37% → 5,12%` của `E02-v2` do train không có replay) và khóa một bộ eval mới hoàn toàn trước khi chạy.

---

## 7. Giới hạn phép đo và lệnh tái lập

### Giới hạn
- **Tự soạn và tự chấm nội bộ:** Bộ đề và bước chấm ẩn danh đều do Gemini thực hiện; dù đã khóa rubric trước khi chạy và ẩn danh hoàn toàn `blind.json` trước khi unblind, vẫn cần người review (`65` ca trong sheet `Can_nguoi_review`, gồm toàn bộ `49` ca bất đồng + mẫu ngẫu nhiên `16` ca đồng thuận, `seed=42`).
- **Cỡ mẫu & độ phân giải thống kê:** `n=96` (`48` cặp song ngữ) đủ phát hiện hiệu ứng lớn (`B` raw, `clarify_explicit`, `clarify_implicit`), nhưng khoảng tin cậy cho các lát cắt nhỏ (`n=8` như `tricky_privacy`, `tricky_template`) rộng; chưa đo tác động hạ nguồn (đưa prompt sau tối ưu vào LLM đích).
- **Quyết định `layout_only`:** Chỉ là kiểm tra cấu trúc tất định (so sánh sau khi bỏ tiền tố `- ` và `LEAD`); nếu chủ dự án coi việc tách dòng nguyên văn là hữu ích trong sản phẩm thực tế, cột `pass_B` phản ánh kịch bản đó còn `strict_nlg_B` và `strict_codex_B` phản ánh kịch bản loại trừ thuần bố cục.

### Lệnh tái lập (Windows PowerShell 5.1, tại `D:\qwenforprompting`)
```powershell
$env:PYTHONUTF8='1'; $env:HF_HUB_OFFLINE='1'; $env:TRANSFORMERS_OFFLINE='1'; $env:HF_HUB_DISABLE_TELEMETRY='1'; $env:OMP_NUM_THREADS='1'
$env:PYTHONPATH='src;.;.venv-phase04/Lib/site-packages;.venv-phase05/Lib/site-packages;.venv-phase02/Lib/site-packages'

# 1. Kiểm tra trùng lặp và khóa manifest
.\.venv-phase02\Scripts\python.exe scripts\evaluation\dp024_gemini_independent.py --lock

# 2. Chạy suy luận GPU 3 nhánh (tạo thư mục run timestamp mới)
.\.venv-phase04\Scripts\python.exe scripts\evaluation\dp024_gemini_independent.py --run

# 3. Chấm lại / xuất Excel / xác thực chéo từ run đã khóa
.\.venv-phase02\Scripts\python.exe scripts\evaluation\score_dp024_gemini.py 20261222T164447+0700
.\.venv-phase02\Scripts\python.exe scripts\evaluation\score_dp024_gemini.py 20261222T164447+0700 --verify-only
```
