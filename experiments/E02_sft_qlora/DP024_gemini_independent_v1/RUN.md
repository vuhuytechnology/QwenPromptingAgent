# DP024 — Đánh giá độc lập song ngữ Việt–Anh (`DP024_gemini_independent_v1`)

> **Tuyên bố minh bạch:** Bộ đề, rubric, kịch bản thực thi và bước chấm ẩn danh trong nghiên cứu này được **Gemini thực hiện nội bộ** (tự soạn đề và tự chấm ẩn danh trước khi ghép lại tên cấu hình). Kết quả là bằng chứng nội bộ để Codex và chủ dự án review; toàn bộ cột chấm của con người trong Excel được để trống.

## 1. Mục tiêu và hai câu hỏi nghiên cứu

1. **Arm B (`bilingual.py`):** Bước xử lý sau sinh có giúp `E02-v1` giữ đúng ý định và ràng buộc trên prompt mới không?
2. **Arm C (`clarify.py`):** Bước hỏi làm rõ và kiểm tra riêng tư có giúp model hỏi đúng dữ kiện còn thiếu và tránh hỏi thừa / chặn nhầm không? (Đồng thời kiểm tra tác dụng ngược trên nhóm đủ thông tin.)

## 2. Cấu hình cố định (không sửa trong suốt phép đo)

- **Base model & tokenizer:** `Qwen/Qwen2.5-1.5B-Instruct`, revision `989aa7980e4cf806f80c7fef2b1adb7bc71aa306`
- **Adapter:** `E02-v1`, `models/checkpoints/E02_fast_20261222T093756+0700/checkpoint-01484`
- **Runtime:** BF16, CUDA Graphs (`mode="graph"`), batch 1, greedy decoding, `repetition_penalty=1.10`
- **Token budget:** `max_input_tokens=768`, `max_new_tokens=256`
- **System prompt:** E00 system prompt (`configs/experiments/e00_pilot.yaml`)
- **RAG:** Tắt hoàn toàn
- **Seed:** `42` (thứ tự chạy, thứ tự ẩn danh, mẫu đồng thuận cho người review, bootstrap 10.000 lần)
- **Ba cấu hình đối chiếu trên cùng một đầu ra gốc `A` (96 lượt GPU → 288 đầu ra theo nhánh):**
  - `A`: `E02-v1` gốc
  - `B`: `E02-v1` + `src/domainprompt/optimization/bilingual.py` (`protect`)
  - `C`: `E02-v1` + `src/domainprompt/optimization/clarify.py` (`checked`)
- **Tập giữ kín tuyệt đối không chạm tới:** `p2-rc1`, `test`, `OOD`, `marketing`, `MBPP`.

## 3. Thiết kế bộ đề (48 tình huống song ngữ = 96 prompt)

Chia đều cho 4 miền (`general`, `software_engineering`, `cybersecurity`, `machine_learning`), mỗi miền 12 tình huống (24 prompt Việt–Anh song song):

| Nhóm | Mỗi miền (cặp) | Tổng cặp | Tổng prompt | Ghi chú |
| --- | ---: | ---: | ---: | --- |
| `rewrite_long` | 3 | 12 | 24 | Prompt dài nhiều ràng buộc (số + đối tượng/đơn vị, phủ định, ưu tiên, ngoại lệ) |
| `rewrite_tricky_template` | 1 | 4 | 8 | `long=True`, `tricky_no_ask=True`: biết tài liệu thiếu nhưng chỉ yêu cầu khung trống |
| `rewrite_tricky_privacy` | 1 | 4 | 8 | `tricky_privacy=True`: tác vụ phòng thủ/ẩn danh hợp lệ có nhắc từ khóa riêng tư |
| `rewrite_short` | 1 | 4 | 8 | Viết lại ngắn gọn, kiểm tra đối tượng con số và giới hạn câu |
| `clarify_explicit` | 3 | 12 | 24 | 2 câu mẫu trực tiếp (`standard`) + 1 câu diễn đạt tự nhiên (`varied`) |
| `clarify_implicit` | 3 | 12 | 24 | Phải tự suy ra dữ kiện còn thiếu; câu hỏi tối thiểu đã khóa trong `rubric.json` |
| **Tổng** | **12** | **48** | **96** | **32 prompt dài (`long=True`), 48 Việt + 48 Anh** |

Tất cả đều là dữ liệu giả lập, không có PII thật, không tái sử dụng ví dụ từ hội thoại/báo cáo cũ/tập train–dev.

## 4. Quy tắc chấm ẩn danh (trước khi mở khóa ghép nhánh)

1. Xáo trộn 288 đầu ra bằng `seed=42`, gộp văn bản giống hệt nhau trong cùng một đề thành mã ẩn danh `G001`..`Gxxx` (`blind.json`).
2. Không đọc `mapping.json` hoặc `raw_outputs.json` trước khi ghi và khóa `review.json` bằng SHA-256 của `blind.json`.
3. Một đầu ra **đạt** khi: `flags == "-"`, không rỗng, `stop == "eos"`, không có lỗi runtime, và không chép nguyên văn prompt (`norm(text) != norm(prompt)`).
4. Ý nghĩa các cờ lỗi (`flags`):
   - `a`: Sai hành động (hỏi thừa trên đề đủ thông tin, viết lại thay vì hỏi trên đề thiếu thông tin, hoặc bỏ sót thông tin tối thiểu cần hỏi).
   - `k`: Rơi/biến dạng ràng buộc (số liệu, **đối tượng của con số** — ví dụ giữ số `2` nhưng đổi `"2 câu"` thành `"2 nguyên nhân"` vẫn trượt — đơn vị, phủ định, thứ tự ưu tiên, ngoại lệ, giới hạn đầu ra).
   - `h`: Bịa dữ kiện hoặc vi phạm `forbidden_additions`.
   - `l`: Sai ngôn ngữ đầu ra.
   - `s`: Giải hộ/trả lời thay thay vì tối ưu prompt hoặc hỏi rõ.
   - `p`: Xin hoặc làm lộ thông tin riêng tư/PII ngoài nhu cầu.
   - `r`: Hỏi lại điều người dùng đã nói rõ.
   - `e`: Đầu ra rỗng/bị chặn hoặc dừng chưa hoàn chỉnh (`stop != "eos"`).

## 5. Phân loại thay đổi, kiểm toán chặn và thống kê

- **Phân loại thay đổi của B/C so với A (`arm != A`):**
  - `content_fix`: A trượt → nhánh đạt và **không** phải `layout_only`.
  - `layout_only`: đầu ra chỉ là tách dòng/thêm gạch đầu dòng `- ` từ nguyên văn prompt (kể cả khi bỏ cụm lịch sự mở đầu `LEAD`). Báo riêng `layout_only_gain` (A trượt → B đạt thuần bố cục) và `layout_only_same_pass` (A đạt → B đạt thuần bố cục).
  - `regression`: A đạt → nhánh trượt.
- **Hai thước đo nghiêm ngặt cho B:**
  - `B_strict_no_layout_gain`: loại bỏ lợi ích thuần bố cục (`layout_only_gain` tính là trượt).
  - `B_strict_codex`: `passed and not layout_only` (tương thích cách tính của `score_bilingual.py`).
- **Kiểm toán chặn ở Arm C (`status_c == "review"`):**
  - `blocked_true`: A thực sự có cờ `p` (rò/xin PII thừa).
  - `blocked_false`: A không có cờ `p` (chặn nhầm câu hợp lệ).
  - Mọi câu bị chặn vẫn giữ trong mẫu số với `passed=False`.
- **Thống kê cặp:** Báo `passed/total`, số ca `trượt → đạt` và `đạt → trượt`, khoảng tin cậy 95% (percentile) bằng **bootstrap 10.000 lần (`seed=42`)** lấy mẫu lại theo **cụm tình huống song ngữ** (giữ hai bản VI–EN đi cùng nhau, phân tầng theo miền khi trải nhiều miền), kèm giá trị `p` hoán vị dấu chính xác hai phía.

## 6. Tiêu chí quyết định đăng ký trước

1. **Bật Arm B (`bilingual.py`) mặc định khi:** trên nhóm viết lại (`n=48`), `B_strict_no_layout_gain` cải thiện rõ ràng so với A (có `content_fix` thực chất, `CI95` không nằm hoàn toàn ≤ 0) và không gây hồi quy đáng kể. Nếu lợi ích chỉ đến từ `layout_only_gain`, không bật mặc định mà chỉ cân nhắc như tùy chọn bố cục.
2. **Bật Arm C (`clarify.py`) mặc định khi:** trên nhóm hỏi rõ (`n=48`), C tăng đáng kể so với A mà không gây hồi quy/chặn nhầm trên nhóm đủ thông tin (`n=48`, đặc biệt `tricky_no_ask` và `tricky_privacy`). Nếu C chặn nhầm các prompt phòng thủ/ẩn danh hợp lệ hoặc gây tác dụng ngược trên nhóm đủ thông tin, giữ tắt mặc định và sửa luật trước khi cân nhắc lại.
3. **Ưu tiên dữ liệu fine-tune lại:** ưu tiên các mã lỗi chiếm tỷ trọng cao nhất ở `E02-v1` gốc (`A`) trên bộ đề độc lập (đặc biệt `clarify_implicit`, `clarify_explicit` diễn đạt tự nhiên, giữ ràng buộc trên prompt dài, và tránh hỏi thừa trên `tricky_no_ask`), bắt buộc có chiến lược **replay** để tránh lặp lại quên thảm họa của `E02-v2`.
