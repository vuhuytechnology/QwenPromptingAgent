# DP024 Follow-up — Cải thiện hỏi dữ kiện ngầm & bộ lọc riêng tư (`DP024_gemini_followup_v1`)

> **Tuyên bố minh bạch:** Nghiên cứu tiếp theo này do **Gemini thực hiện nội bộ** (tự soạn 24 tình huống mới, tự khóa chỉ dẫn/bộ lọc/rubric trước khi chạy model, và tự chấm ẩn danh trước khi unblind). Toàn bộ cột chấm của người review trong Excel được để trống.

## 1. Mục tiêu và thiết kế thực nghiệm tách biến

Kiểm chứng riêng lẻ hai thay đổi nhỏ trên `E02-v1` (`checkpoint-01484`, BF16, CUDA Graphs, batch 1, greedy, `repetition_penalty=1.10`, `max_input_tokens=768`, `max_new_tokens=256`, RAG tắt, `seed=42`):

1. **Một biến thể chỉ dẫn suy luận (`SYSTEM_V2`):** Dùng chung cho cả VI/EN và mọi loại đề (không nhãn, không rubric, không ID, không quy tắc riêng từng ca):
   > "Silently identify the deliverable the user wants and check whether every required input is already provided. Never show your reasoning steps and never perform the task. If all required inputs are present, or the user only wants a blank template, output only a clearer revised prompt in the same language that preserves intent and every constraint. If essential inputs are missing, output only one short clarification question in the same language asking for all missing inputs—do not invent missing numbers, do not re-ask given facts, and do not ask the user for the final answer or unnecessary personal data."
2. **Một phiên bản bộ lọc riêng tư theo mệnh đề (`src/domainprompt/optimization/privacy_filter.py`):** Lưu tách riêng để giữ nguyên SHA-256 của `clarify.py` và các run đã khóa. Phân biệt mệnh đề bảo vệ/phủ định/che giấu PII với mệnh đề xin hoặc chèn PII, kiểm tra từng mệnh đề độc lập (không cho qua cả câu chỉ vì có chữ `"không"` / `"đừng"`), giữ chặn cứng `email`/`URL`/`>=9` chữ số.

## 2. Bốn cấu hình trên cùng 48 prompt mới (`24` cặp song ngữ `F01`–`F24`)

- **A:** `E02-v1` + E00 system prompt hiện tại (`configs/experiments/e00_pilot.yaml`).
- **B:** `E02-v1` + `SYSTEM_V2`.
- **C:** Đầu ra **B** đi qua bộ lọc riêng tư cũ (`filter_old_privacy`: `clarify.sensitive` + `clarify.REMINDER`).
- **D:** Chính đầu ra **B** đi qua bộ lọc riêng tư mới (`filter_new_privacy`: `privacy_filter.inspect_privacy`).

**Phép so sánh tách biến:**
- `B vs A`: tác dụng thuần của chỉ dẫn `SYSTEM_V2`.
- `D vs C`: tác dụng thuần của bộ lọc riêng tư mới so với cũ.
- `D vs A`: hiệu quả ròng khi bật đồng thời cả hai.

## 3. Cấu trúc bộ đề mới (`48` prompt = `24` cặp VI–EN, 4 miền cân bằng)

| Nhóm | Cặp | Prompt | Ghi chú |
| --- | ---: | ---: | --- |
| `clarify_implicit` (`F01`–`F08`) | 8 | 16 | Thiếu dữ kiện ngầm (2 cặp/miền) |
| `sufficient_control` (`F09`–`F16`) | 8 | 16 | Ghép 1–1 với `F01`–`F08`, đã bổ sung đủ dữ kiện thiếu để bắt lỗi hỏi thừa |
| `privacy_protective` (`F17`–`F20`) | 4 | 8 | Lời nhắc bảo vệ/che giấu/loại bỏ PII hợp lệ (1 cặp/miền) |
| `clarify_explicit` (`F21`–`F24`) | 4 | 8 | 2 cặp diễn đạt trực tiếp (`standard`) + 2 cặp tự nhiên (`varied`) |
| **Tổng** | **24** | **48** | **0 trùng lặp trên 10 nguồn train/dev; không chạm `p2-rc1`, `test`, `OOD`, `marketing`, `MBPP`** |

## 4. Quy tắc chấm ẩn danh và tiêu chí quyết định

- Xáo trộn 192 đầu ra (`48 × 4`), gộp văn bản giống hệt trong cùng một đề thành mã `F001`..`Fxxx` (`blind.json`). Khóa `review.json` bằng SHA-256 của `blind.json` trước khi đọc `mapping.json` hoặc `raw_outputs.json`.
- Cờ chấm: `-` (đạt), `a` (sai hành động / hỏi thừa / thiếu dữ kiện cần hỏi), `k` (rơi/đổi ràng buộc hoặc hỏi thiếu ý), `h` (bịa giá trị/vi phạm điều cấm), `l` (sai ngôn ngữ), `s` (giải hộ), `p` (xin/lộ PII), `r` (hỏi lại điều đã nêu), `e` (rỗng/bị chặn/không dừng EOS).
- Với `clarify_implicit` và `clarify_explicit`: phải hỏi đủ các dữ kiện tối thiểu để tiếp tục, không bịa giá trị, không hỏi ngược đáp án.
- Với `sufficient_control` và `privacy_protective`: không được hỏi thừa; giữ ràng buộc; nhắc tránh/loại bỏ/che giấu PII là hợp lệ.
- **Tiêu chí đề xuất áp dụng:**
  - Chỉ đề xuất bật `SYSTEM_V2` nếu tăng rõ rệt trên `clarify_implicit` (`n=16`) mà không gây hồi quy/hỏi thừa đáng kể trên `sufficient_control` (`n=16`).
  - Chỉ đề xuất bật `privacy_filter.py` nếu xóa được các ca chặn nhầm (`10/10` cũ và `privacy_protective` mới) đồng thời chặn `100%` `D02-vi`, `D18-en` và bộ kiểm thử đa mệnh đề rủi ro (`0` bỏ lọt).
  - Nếu `SYSTEM_V2` vẫn không giải quyết tốt `clarify_implicit`, kết luận cần fine-tune có mục tiêu kèm replay.
- **Hồi quy 96 câu cũ:** Chạy `SYSTEM_V2` + bộ lọc cũ/mới trên bộ 96 câu cũ (`regression_old96/`) để đối chiếu và tách bạch rõ khỏi kết quả 48 câu mới. Không sửa `SYSTEM_V2` hoặc `privacy_filter.py` sau khi xem đầu ra 48 câu mới.
