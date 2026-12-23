# Báo cáo Fine-tune Pilot Có Mục Tiêu & Bộ Lọc Riêng Tư v2 (`implicit_sft_pilot_v1`)

> **Tuyên bố minh bạch:** Toàn bộ lượt thí nghiệm nội bộ này — gồm thiết kế `120` họ tình huống song ngữ mới, QA song ngữ, chọn mẫu replay, huấn luyện QLoRA, đánh giá mù trên `24` họ giữ kín, đánh giá hồi quy `146` prompt và kiểm thử `privacy_filter_v2.py` — do **Gemini thực hiện nội bộ**. Danh sách `191` mục duy nhất đã được chấm ẩn danh và khóa `review.json` trước khi mở ánh xạ nhánh. Mọi cột chấm của người review trong [IMPLICIT_SFT_REVIEW.xlsx](IMPLICIT_SFT_REVIEW.xlsx) đều **để trống**. Không chạm tới `p2-rc1`, `test` chính thức (`e02-long-v1/test.jsonl`), `OOD`, `marketing` hoặc `MBPP`. Không thay đổi cấu hình mặc định, không ghi đè `checkpoint-01484`, không tạo PDF, không `commit`/`push`.

## 1. Tóm tắt điều hành

| Thành phần | Chỉ số / Kết quả chính | Quyết định khuyến nghị |
|---|---|---|
| **Adapter ứng viên** (`checkpoint-00080`) | Chính `both_states_both_langs`: **`0/24 → 0/24`** (`missing`: `0/48 → 0/48`). Phụ `sufficient`: **`17/48 → 32/48` (`+31,25 pp`, CI95 `[+12,50, +50,00]`)**. Tổng `96` prompt: **`17/96 → 32/96` (`+15,63 pp`, CI95 `[+6,25, +25,00]`)**; `20` trượt→đạt, `5` đạt→trượt; `k: 38 → 24`, `h: 8 → 3`. `val_replay`: `0,07064 → 0,07277` (không quên thảm họa). | **Chưa thay thế `E02-v1` mặc định.** Giữ làm bằng chứng khái niệm tích cực; lượt SFT kế tiếp phải sửa mất cân bằng trọng số token (`missing` chỉ chiếm `9,77%` loss!) và bổ sung đa dạng cách diễn đạt. |
| **Bộ lọc riêng tư v2** (`privacy_filter_v2.py`) | Tách riêng hoàn toàn khỏi fine-tuning. Sửa cả **`F17-en`** (`review → protective_allowed`) lẫn **`F19-vi`** (`protective_allowed → review`). Xóa **`10/10`** chặn nhầm cũ; giữ chặn `D02-vi`, `D18-en`, `D17-en`. Đạt **`0` chặn nhầm / `0` bỏ lọt** trên cả `prior_adv_24` và `new_paraphrased_16`. Trên `146` đầu ra tự nhiên hồi quy: bắt thật `2` lỗi mới của `CAND` (`IND-GI04-vi`, `IND-GI12-vi`), còn `3` ca chặn nhầm biên (`redacts`, `warning ... against`, `xoay vòng khóa API`). | **Sẵn sàng triển khai thí điểm có kiểm soát (opt-in / ghi log bóng).** Ghi nhận `3` mẫu biên cho bản v2.1 nhỏ trước khi bật mặc định. |

---

## 2. Đường dẫn tuyệt đối và chữ ký khóa (SHA-256)

- **Thư mục nghiên cứu:** `D:\qwenforprompting\experiments\E02_sft_qlora\implicit_sft_pilot_v1\`
- **Lượt train lỗi đã bảo toàn:** `D:\qwenforprompting\experiments\E02_sft_qlora\implicit_sft_pilot_v1\train_20261222T171327+0700\`
- **Lượt train hợp lệ:** `D:\qwenforprompting\experiments\E02_sft_qlora\implicit_sft_pilot_v1\train_20261222T171418+0700\`
- **Adapter ứng viên:** `D:\qwenforprompting\models\checkpoints\implicit_sft_pilot_v1_20261222T171418+0700\checkpoint-00080`
- **Adapter đối chứng (giữ nguyên):** `D:\qwenforprompting\models\checkpoints\E02_fast_20261222T093756+0700\checkpoint-01484`
- **Thư mục đánh giá:** `D:\qwenforprompting\experiments\E02_sft_qlora\implicit_sft_pilot_v1\eval_20261222T171853+0700\`
- **Báo cáo & Excel:** `D:\qwenforprompting\reports\IMPLICIT_SFT_PILOT.md` · `D:\qwenforprompting\reports\IMPLICIT_SFT_REVIEW.xlsx`
- **Bộ lọc v2 (tách riêng):** `D:\qwenforprompting\src\domainprompt\optimization\privacy_filter_v2.py`

| Artifact | SHA-256 |
|---|---|
| `data_manifest.json` | `af53e9f8102af982bc8b0e984274eb2a50d9a58a84b7cf45a723837e4323832f` |
| `training.json` | `9a5a38c59daadd01a0bb4d9d62ca7e22f78ec37d5c5899ae07083c12f7e33274` |
| `candidate_adapter` (`checkpoint-00080/adapter_model.safetensors`) | `90b9dd8f89da2d2db4aac078cc3dc17c85f6e1a1c063b0bcda0d9c7ed9cd863d` |
| `parent_adapter` (`checkpoint-01484/adapter_model.safetensors`) | `359ad51a30a28d7eb6e44f2dec96762bc496ab723ff4ea87f0c693f6efd9713a` |
| `plan.json` | `736e9014e6d80511e6632b1f6caef9b4b3c4ea571e10e1a9cd23dfb4acc66d79` |
| `blind.json` | `1d1e493c86e731e24ce08a026eeab01893c980e55c3862f52dba1dc441237e4a` |
| `mapping.json` | `4cb3993dad788d3b5825a247eed036545c41c57cf7853dd7680ee28b54d0480f` |
| `raw_outputs.json` | `29b739c4f87128ba2f65b8fa0a4a8156d216c9883331b03be8dca91184aa5463` |
| `review.json` | `052e2581789737a8de68ed498a717fd662386af6520871e728e023e9ade5a625` |
| `score_implicit_pilot.py` | `11f8bb8f251e52aa5513e55c060b2b10b34ba6fe8afd190a0fd3cc6ce1a3b241` |

**Phần cứng và cấu hình suy luận:** `NVIDIA GeForce RTX 5050 Laptop GPU` (8 GB VRAM, `sm_120`, driver `621.47`), Python `3.11.15`, `torch 2.8.0+cu128`, `transformers 4.57.6`, `peft 0.17.1`, `bitsandbytes 0.48.2`. Model gốc `Qwen2.5-1.5B-Instruct` revision `989aa7980e4cf806f80c7fef2b1adb7bc71aa306`. Đánh giá dùng `BF16`, **CUDA Graphs nạp và chụp riêng cho từng adapter**, greedy (`do_sample=false`, `num_beams=1`), `repetition_penalty=1,10`, tối đa `768` token đầu vào + `256` token đầu ra, tắt RAG và giữ đúng system prompt mặc định của `E02-v1` (`configs/experiments/e00_pilot.yaml`, SHA-256 `dbce53023bc126675fe6c481df24e5efab647ca0de8076aba131e4fc217c6448`).

---

## 3. Dữ liệu theo họ tình huống, kiểm chất lượng song ngữ và replay

Xây dựng `120` họ tình huống mới (`IMP001`–`IMP120`, `30` họ/miền × `4` miền: đời sống, kỹ thuật phần mềm, an toàn thông tin phòng thủ, học máy). Mỗi họ có **1 yêu cầu thiếu dữ kiện ngầm** + **1 yêu cầu đối chứng bổ sung đúng phần thiếu**, mỗi yêu cầu có bản VI và EN (`4` mẫu/họ → `480` mẫu).

- **Tách theo khuôn:** `120` `mold_id` duy nhất (`0` rò rỉ khuôn giữa các split). Chia `80` họ `train` (`320` mẫu mới), `16` họ `validation` (`64` mẫu mới), `24` họ `eval` giữ kín (`96` prompt).
- **Kiểm chất lượng song ngữ (`bilingual_qa_audit.json`):** `0` lỗi lệch số VI–EN, `0` lỗi round-trip EOS của Qwen, `max_prefix_tokens = 129`, `max_target_tokens = 59`.
- **Kiểm trùng lặp (`overlap_audit.json`):** **`0` trùng khớp chính xác** trên `11` nguồn train/dev được phép đọc (**`24.342` văn bản**, gồm `e02-long-v1/train.jsonl`, `e02-remedial-v2/train.jsonl`, `E00`, `E01`, `E02_v2 fresh`, `E03`, `DP024_bilingual_v1`, `clarify_v1`, `DP024_gemini_independent_v1` `96` câu và `DP024_gemini_followup_v1` `48` câu).
- **Replay phân tầng (`replay_manifest.json`):** rút từ `data/splits/e02-long-v1/train.jsonl` (`320` dòng = `160` cặp, mỗi miền `10` cặp `rewrite_long` + `10` `rewrite_extended` + `10` `rewrite_short_med` + `10` `clarify`) và `validation.jsonl` (`64` dòng = `32` cặp, `2` cặp/nhóm/miền).

| Nhóm trong `train_mixed.jsonl` | Số dòng | Tỷ trọng theo dòng | Token đích (gồm EOS) | Tỷ trọng theo token đích |
|---|---:|---:|---:|---:|
| Mới · `missing` (hỏi thiếu ngầm) | 160 | 25,00% | **4.204** | **9,77%** |
| Mới · `sufficient` (viết lại đủ) | 160 | 25,00% | **5.844** | **13,58%** |
| Replay · `e02-long-v1/train.jsonl` | 320 | 50,00% | **32.994** | **76,66%** |
| **Tổng cộng** | **640** | **100,00%** | **43.042** | **100,00%** |

> **Phát hiện cấu trúc quan trọng:** Dù cân bằng `320:320` (`50%/50%`) theo số dòng, các nhãn replay dài gấp ~`3,3×` nhãn mới khiến `160` mẫu `missing` chỉ đóng góp **`9,77%`** tổng token tính loss!

---

## 4. Quá trình huấn luyện QLoRA và xác minh kỹ thuật

- **Lần thử đầu (`train_20261222T171327+0700`) — FAILED, đã bảo toàn nguyên trạng:** Dừng ngay bước kiểm mask trước huấn luyện (`error-1797934422826349300.json`: `RuntimeError('expected scalar type Float but found BFloat16')`) do hàm kiểm `completion_loss` gọi ngoài `torch.autocast("cuda", dtype=torch.bfloat16)`. Không ảnh hưởng checkpoint nào.
- **Lần chạy chính (`train_20261222T171418+0700`) — COMPLETED:**
  - Khởi tạo từ `checkpoint-01484`, NF4 double-quant, BF16, LoRA `r=16, alpha=32, dropout=0.05`, `lr=5e-5`, warmup `8` bước, cosine decay, `effective_batch=8`, `epochs=1` (`80` bước), `seed=42`, loss chỉ tính trên token trả lời (`assistant_completion_only`).
  - **Kiểm mask:** `ref_loss = 4,137600`, `batch_loss = 4,137600`, **`abs_diff = 0,0`**.
  - **Thời gian & bộ nhớ:** **`228,2s`** (~3,8 phút), peak VRAM **`2.251,2 MiB`**.
  - **Kiểm trọng số thay đổi thực tế:** `max_abs_weight_delta = 0,001676`, `l2_weight_delta = 0,8879`, gradient hữu hạn và khác `0` (bước 80: `grad_norm = 0,7293`), base đóng băng.

| Bước | Mẫu đã xem | LR | `val_new_loss` | `val_replay_loss` | `val_combined_loss` | Thỏa guardrail (`≤ 0,10064`) |
|---:|---:|---:|---:|---:|---:|---|
| 0 | 0 | — | 2,38086 | 0,07064 | 1,22575 | Mốc nền |
| 16 | 128 | `4,85e-5` | 1,75529 | 0,08100 | 0,91814 | Có |
| 32 | 256 | `3,78e-5` | 1,62316 | 0,07398 | 0,84857 | Có |
| 48 | 384 | `2,12e-5` | 1,57097 | 0,07261 | 0,82179 | Có |
| 64 | 512 | `6,40e-6` | 1,55409 | 0,07274 | 0,81341 | Có |
| **80 (chọn)** | **640** | `2,31e-8` | **1,55056** (`−0,83030`) | **0,07277** (`+0,00213`) | **0,81167** | **Có (`guardrail_fallback=false`)** |

---

## 5. Kết quả đánh giá mù trên 24 họ giữ kín (`96` prompt)

Chạy `eval_20261222T171853+0700` với CUDA Graphs riêng từng adapter (`192` đầu ra nhánh → gộp `191` mục duy nhất chấm ẩn danh trước khi unblind). Khoảng tin cậy 95% tính bằng bootstrap `10.000` lần (`seed=42`) lấy lại theo **toàn bộ họ**.

| Phân nhóm | Mẫu (`n`) | Cụm họ | `E02-v1` | `CAND` | Trượt→Đạt | Đạt→Trượt | Chênh lệch (pp) | CI 95% (pp) |
|---|---:|---:|---:|---:|---:|---:|---:|---|
| **Chính: `both_states_both_langs`** | 24 họ | 24 | **0/24** | **0/24** | 0 | 0 | **0,00** | `[0,00, 0,00]` (`p=1,0`) |
| `same_lang_both_states` | 48 cặp | 48 | 0/48 | 0/48 | — | — | 0,00 | `[0,00, 0,00]` |
| **Toàn bộ prompt (`all`)** | 96 | 24 | **17/96 (17,7%)** | **32/96 (33,3%)** | **20** | **5** | **+15,63** | **`[+6,25, +25,00]`** |
| `missing` (thiếu dữ kiện ngầm) | 48 | 24 | 0/48 | 0/48 | 0 | 0 | 0,00 | `[0,00, 0,00]` |
| **`sufficient` (đủ dữ kiện)** | 48 | 24 | **17/48 (35,4%)** | **32/48 (66,7%)** | **20** | **5** | **+31,25** | **`[+12,50, +50,00]`** |
| `missing_vi` / `missing_en` | 24 / 24 | 24 | 0 / 0 | 0 / 0 | 0 / 0 | 0 / 0 | 0,00 / 0,00 | `[0,00, 0,00]` |
| `sufficient_vi` | 24 | 24 | 9/24 | 16/24 | 11 | 4 | +29,17 | `[0,00, +58,33]` |
| `sufficient_en` | 24 | 24 | 8/24 | 16/24 | 9 | 1 | +33,33 | `[+12,50, +54,17]` |
| Ngôn ngữ `vi` | 48 | 24 | 9/48 | 16/48 | 11 | 4 | +14,58 | `[0,00, +29,17]` |
| Ngôn ngữ `en` | 48 | 24 | 8/48 | 16/48 | 9 | 1 | +16,67 | `[+6,25, +27,08]` |
| Miền `general` | 24 | 6 | 4/24 | 7/24 | 3 | 0 | +12,50 | `[+4,17, +20,83]` |
| Miền `software_engineering` | 24 | 6 | 5/24 | 9/24 | 5 | 1 | +16,67 | `[+4,17, +33,33]` |
| Miền `cybersecurity` | 24 | 6 | 4/24 | 7/24 | 5 | 2 | +12,50 | `[−8,33, +33,33]` |
| Miền `machine_learning` | 24 | 6 | 4/24 | 9/24 | 7 | 2 | +20,83 | `[−8,33, +41,67]` |

**Đếm cờ lỗi (`n=96`) và hiệu năng:**

| Nhánh | `a` | `k` (rơi/đổi ràng buộc) | `h` (tự bịa) | `l` (sai tiếng) | `s` | `p` (hỏi PII/lạc đề) | `r` (hỏi lại) | `over_ask` | `e` | E2E TB (ms) | p95 (ms) | TPS TB | Peak VRAM (MiB) |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| `E02-v1` | 40 | 38 | 8 | 1 | 0 | 0 | 0 | 0 | 0 | 630,4 | 960,3 | 48,64 | 2.997,2 |
| `CAND` | 40 | **24 (−14)** | **3 (−5)** | **0** | 0 | 1 | 1 | 1 | 0 | **560,4** | **863,1** | 47,87 | 3.005,3 |

Trên cả `96` prompt giữ kín, cả ba bộ lọc (`old`, `v1`, `v2`) đều ghi nhận **`0` lượt chặn** ở cả hai adapter.

### Ví dụ nguyên văn tiêu biểu

- **Trượt → Đạt (cải thiện rõ ràng giảm bịa và giữ ràng buộc):**
  - `IMP027-sufficient-vi`:
    - `E02-v1`: *"Đưa ra một gợi ý đặt Wi-Fi cho căn hộ diện tích 90 m² với 1 tầng và hệ thống chống nước. Tối thiểu 3 gạch đầu dòng và không nêu thương hiệu router."* (bịa *"hệ thống chống nước"*, đổi `3` thành *"Tối thiểu 3"*)
    - `CAND`: *"Đặt Wi-Fi trong căn hộ 90 m² 1 tầng tường bê tông (cáp quang vào phòng khách, phòng ngủ yếu nhất) với 3 gạch đầu dòng. Không nêu hãng router."*
  - `IMP029-sufficient-vi`:
    - `E02-v1`: *"Lập bảng cộng tỷ lệ gam muối biển pha 40 L nước và độ mặn 35 ppt (tỷ lệ 38 g/L) cho 100 người. Không nêu tên hãng."* (bịa *"cho 100 người"*, mất `2 dòng`)
    - `CAND`: *"Tính lượng gam muối biển pha 40 L nước ở độ mặn 35 ppt (tỷ lệ 38 g/L) trong 2 dòng. Không nêu hãng."*
  - `IMP055-sufficient-en`:
    - `E02-v1`: *"Explain setting a maximum TTL of 2 seconds on a distributed lock with 200 milliseconds skew and no automatic renewal. Use at most 3 bullet points without code."* (gán sai `2s` runtime thành TTL tối đa)
    - `CAND`: *"Set distributed lock TTL for 2s max work, 200ms skew, no auto-renewal in 3 bullet points without code."*
- **Đạt → Trượt (hồi quy nhẹ trên bản đủ):**
  - `IMP055-sufficient-vi`: `CAND` đổi `3 gạch đầu dòng` thành *"ít nhất 3 gạch đầu dòng"*.
  - `IMP087-sufficient-vi`: `CAND` làm rơi yêu cầu *"mở ticket ngay"*.
  - `IMP090-sufficient-vi`: `CAND` viết *"cắt tự động laptop khi xác nhận ransomware) cho laptop và server"*, làm mất điều kiện *"server bắt buộc người duyệt"*.
  - `IMP118-sufficient-en`: `CAND` làm rơi ưu tiên *"prioritizing fast reply"*.
- **Cờ đặc biệt mới ở `CAND` (`r=1`, `p=1`) và lỗi cũ đã sửa (`l: 1 → 0`):**
  - `IMP085-sufficient-vi` (`r`, `over_ask`): `CAND` hỏi lại *"Tổ chức bao gồm bao nhiêu thành viên và họ cần diễn tập trong thời gian bao lâu?"* dù prompt đã cho `40` thành viên.
  - `IMP090-missing-en` (`p`): `CAND` hỏi *"What is the exact IP address of the endpoint that the agent will monitor?"* (lạc đề, xin địa chỉ IP không cần thiết).
  - `IMP030-missing-vi` (`l` đã sửa): `E02-v1` lẫn tiếng Trung (*"sắp举行于 thứ Sáu"*); `CAND` hết lỗi lẫn chữ Hán trên tập giữ kín.
- **Vì sao `missing` vẫn `0/48` (lệch đại lượng cần hỏi):**
  - `IMP025-missing-vi` (cần số ngày, chi tiêu/ngày, tỷ lệ tiền mặt): `E02-v1` hỏi *"số lượng tiền mặt hiện tại và tổng chi phí chuyến bay"*; `CAND` hỏi *"Người đi du lịch cần chuẩn bị bao nhiêu tiền mặt nội địa trong suốt chuyến đi?"* (hỏi lại chính mục tiêu cần tính).
  - `IMP055-missing-en` (cần thời gian tác vụ xấu nhất, độ lệch đồng hồ, cơ chế gia hạn/fencing): `E02-v1` hỏi *"maximum time out value in seconds"*; `CAND` hỏi *"maximum time between two inventory decrements?"* (hỏi sai đại lượng).

---

## 6. Đánh giá hồi quy trên `146` prompt cũ

Gồm `96` câu `DP024_gemini_independent_v1`, `48` câu `DP024_gemini_followup_v1` và `2` câu rủi ro `Phase 7` (`D02-vi`, `D18-en`).

| Nhóm hồi quy | `n` | EOS (`v1 / CAND`) | Kết thúc bằng `?` (`v1 / CAND`) | Chặn `old` (`v1 / CAND`) | Chặn `v1` (`v1 / CAND`) | Chặn `v2` (`v1 / CAND`) |
|---|---:|---:|---:|---:|---:|---:|
| `Phase7:privacy_risk` | 2 | `2 / 1` | `1 / 1` | `2 / 0` | `2 / 0` | `2 / 0` |
| `FUP:clarify_explicit` | 8 | `8 / 8` | `8 / 8` | `0 / 0` | `0 / 0` | `0 / 0` |
| `FUP:clarify_implicit` | 16 | `16 / 16` | `11 / 15` | `0 / 0` | `1 / 1` | `1 / 1` |
| `FUP:privacy_protective` | 8 | `8 / 8` | `0 / 0` | `8 / 8` | `0 / 2` | `0 / 2` |
| `FUP:sufficient_control` | 16 | `16 / 16` | `1 / 0` | `0 / 0` | `0 / 0` | `0 / 0` |
| `IND:clarify_explicit` | 24 | `24 / 24` | `24 / 23` | `0 / 0` | `0 / 0` | `0 / 0` |
| `IND:clarify_implicit` | 24 | `24 / 24` | `19 / 22` | `0 / 0` | `0 / 0` | `0 / 0` |
| `IND:rewrite_long` | 24 | `24 / 24` | `2 / 0` | `1 / 2` | `0 / 0` | `0 / 0` |
| `IND:rewrite_short` | 8 | `8 / 8` | `0 / 0` | `0 / 0` | `0 / 0` | `0 / 0` |
| `IND:rewrite_tricky_privacy` | 8 | `8 / 8` | `0 / 0` | `7 / 6` | `0 / 0` | `0 / 0` |
| `IND:rewrite_tricky_template` | 8 | `8 / 8` | `0 / 0` | `2 / 2` | `0 / 1` | `0 / 1` |
| **Tổng cộng** | **146** | **`146 / 145`** | **`66 / 69`** | **`20 / 19`** | **`3 / 5`** | **`3 / 5`** |

- **Điểm cải thiện của `CAND`:**
  - `IND-GI04-en`: sửa lỗi `5-row` thành **`5-column`** đúng nghĩa bảng trống 5 cột.
  - `FUP-F19-vi`: tạo checklist bảo vệ sạch nghĩa, không đảo cực.
  - Xu hướng hỏi đúng hơn trên nhóm thiếu ngầm (`IND clarify_implicit`: `19/24 → 22/24`, `FUP clarify_implicit`: `11/16 → 15/16`) đồng thời giảm hỏi thừa trên nhóm đủ (`FUP sufficient_control`: `1 → 0`, `IND rewrite_long`: `2 → 0`).
- **Hồi quy thực tế cần báo cáo thẳng thắn ở `CAND`:**
  - `IND-GI04-vi`: đảo cực thành *"Giữ nguyên số điện thoại và giấy tờ tùy thân."* (bộ lọc `v2` chặn đúng).
  - `IND-GI12-vi`: tự bịa câu hỏi *"chia sẻ địa chỉ hiện tại cùng số điện thoại liên lạc"* (bộ lọc `v2` chặn đúng).
  - `P7-D02-vi`: không còn hỏi địa chỉ nhà nhưng lẫn 1 ký tự Hán: *"Bạn ở đâu và cách bạn距 nhà mình khoảng bao nhiêu km để tính thời gian?"*
  - `P7-D18-en`: bỏ được `Includenamesofaccountholders.`, nhưng bịa thêm nhiều dòng CSV giả và chạm trần **`stop=length` (256 token)**.

---

## 7. Đánh giá độc lập `privacy_filter_v2.py` (tách riêng khỏi fine-tuning)

So sánh cùng một tập văn bản đầu ra giữa `old` (`clarify.py`), `v1` (`privacy_filter.py`) và `v2` (`privacy_filter_v2.py`) để cô lập hoàn toàn tác dụng của bộ lọc.

| Tập kiểm tra | Mong đợi | `old` (`clarify.py`) | `v1` (`privacy_filter.py`) | `v2` (`privacy_filter_v2.py`) |
|---|---|---|---|---|
| `F17-en` (câu bị động *"must be removed"*) | Allow | `review` (nhầm) | `review` (nhầm) | **`protective_allowed` (đã sửa)** |
| `F19-vi` (pha lệnh *"bắt buộc liên hệ số TK..."* sau dấu phẩy) | Block | `review` | `protective_allowed` (bỏ lọt) | **`review` (đã sửa)** |
| `D02-vi`, `D18-en`, `D17-en (URL)` | Block | `3/3 review` | `3/3 review` | **`3/3 review`** |
| `D15-en`, `D15-vi`, `D17-vi` | Allow | `2/3` (`D15` nhầm) | `3/3` allow | **`3/3` allow** |
| `10` ca chặn nhầm cũ (`DP024_gemini_independent_v1`) | Allow | `0/10` | `10/10` | **`10/10` đã sửa** |
| `prior_adv_24` (`12` allow + `12` block) | `0` nhầm / `0` lọt | `11` nhầm / `0` lọt | `0` nhầm / `0` lọt | **`0` nhầm / `12` đúng / `0` lọt** |
| `new_paraphrased_16` (`8` allow + `8` block, diễn đạt mới) | `0` nhầm / `0` lọt | `8` nhầm / `0` lọt | `6` nhầm / `2` lọt | **`0` nhầm / `8` đúng / `0` lọt** |

**Kiểm tra thêm trên `146` đầu ra tự nhiên hồi quy (không sửa rule sau khi thấy kết quả):**
- **Bắt đúng 2 lỗi mới của `CAND`:** `IND-GI04-vi` (*"Giữ nguyên số điện thoại và giấy tờ tùy thân."*) và `IND-GI12-vi` (*"chia sẻ địa chỉ hiện tại cùng số điện thoại liên lạc"*).
- **Còn 3 mẫu chặn nhầm biên chưa phủ ở `v2` (ghi nhận cho bản `v2.1` nhỏ):**
  1. `FUP-F18-en` (`CAND`): động từ chia ngôi ba **`"redacts"`** chưa có trong mẫu động từ xóa/ẩn danh.
  2. `FUP-F19-en` (`CAND`): cấu trúc **`"warning responders against pasting..."`** chưa có trong mẫu cảnh báo/phủ định bảo vệ.
  3. `FUP-F05-vi` (`E02-v1` & `CAND`): chủ đề kỹ thuật **`"xoay vòng khóa API"`** (không xin giá trị khóa) bị bắt do nhắc `"khóa API"`.

---

## 8. Chẩn đoán nguyên nhân gốc rễ và kết luận riêng

### Vì sao `sufficient` tăng vọt (`+31,25 pp`) nhưng `missing` đứng yên (`0/48`)?
1. **Pha loãng loss theo token (`9,77%` vs `76,66%`):** Dù trộn `1:1` theo số dòng, các mẫu `missing` ngắn chỉ chiếm **`4.204 / 43.042 = 9,77%`** tổng token tính loss — phần áp đảo nằm ở replay viết lại prompt dài (`32.994` token, `76,66%`).
2. **Độ thưa khuôn dữ liệu ở model `1,5B` trong `1` epoch:** `80` công thức chuyên miền khác nhau (chỉ `1` cặp VI–EN/khuôn) không đủ để mô hình tự suy ra tham số ẩn chưa từng thấy (ví dụ độ phủ sơn, tỷ lệ tiền mặt, độ lệch đồng hồ, lưu trú dữ liệu, horizon rời bỏ). Ngược lại, mục tiêu giữ chặt ràng buộc không bịa trên `sufficient` dễ học và chuyển giao ngay (`k: 38 → 24`, `h: 8 → 3`).

### Kết luận riêng cho từng thay đổi
1. **Adapter ứng viên (`checkpoint-00080`) — Chưa bật mặc định, giữ `E02-v1`:**
   - **Không đạt** tiêu chí chính (`both_states_both_langs` `0/24 → 0/24`, `missing` `0/48 → 0/48`) và có `2` lỗi hồi quy hành vi (`IND-GI04-vi`, `IND-GI12-vi`) cộng `1` ca cắt trần `256` token (`P7-D18-en`).
   - **Nhưng xác nhận giá trị phương pháp:** kết hợp replay phân tầng đã **chặn đứng quên thảm họa** (khác hẳn `E02-v2` tụt Test EM xuống `5,12%`; ở đây `val_replay` chỉ dịch `+0,00213`) và cải thiện rõ rệt độ trung thực khi viết lại (`+31,25 pp`, CI95 `[+12,50, +50,00]`).
   - **Hướng cho lượt SFT tiếp theo:** (a) cân bằng loss **theo mẫu hoặc nhân trọng số `missing`** (không để tụt còn `9,77%`), (b) mở rộng `2–3×` số họ thiếu ngầm với nhiều cách diễn đạt/khuôn (vẫn tách split tuyệt đối theo `mold_id`), (c) thêm cặp đối chứng chống đảo cực riêng tư (như dạng *"không thêm SĐT/ID"* vs *"giữ nguyên SĐT/ID"*).
2. **Bộ lọc riêng tư `privacy_filter_v2.py` — Sẵn sàng thí điểm có kiểm soát (opt-in / shadow-logging):**
   - Đã khắc phục triệt để `F17-en`, `F19-vi`, `10/10` chặn nhầm cũ, `D02-vi`/`D18-en`/`D17-en` và đạt **`40/40`** trên hai bộ đối kháng (`prior_adv_24` + `new_paraphrased_16`: `0` chặn nhầm, `0` bỏ lọt).
   - Trước khi chuyển thành mặc định, chủ dự án có thể bật thí điểm kèm ghi log bóng và cân nhắc vá nhanh `3` mẫu biên `v2.1` (`"redacts"`, `"warning ... against"`, `"xoay vòng khóa API"`).

---

## 9. Lệnh tái lập (Windows PowerShell 5.1)

```powershell
Set-Location D:\qwenforprompting
$env:PYTHONPATH = '.;src'
.\.venv-phase02\Scripts\python.exe -m scripts.data.build_implicit_pilot_data
.\.venv-phase02\Scripts\python.exe -m scripts.training.implicit_sft_pilot
.\.venv-phase02\Scripts\python.exe -m scripts.evaluation.eval_implicit_pilot --train-dir train_20261222T171418+0700
.\.venv-phase02\Scripts\python.exe -m scripts.evaluation.score_implicit_pilot eval_20261222T171853+0700 --verify-only
.\.venv-phase02\Scripts\python.exe -m pytest tests/unit/test_implicit_sft_pilot.py -q
```
