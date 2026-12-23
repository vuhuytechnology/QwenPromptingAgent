# Implicit SFT Pilot v1 (`implicit_sft_pilot_v1`)

> **Tuyên bố minh bạch:** Lượt fine-tune pilot này (120 họ tình huống song ngữ mới, QA song ngữ, chọn lọc replay, huấn luyện QLoRA, chấm ẩn danh trên 24 họ giữ kín và đánh giá hồi quy) do **Gemini thực hiện nội bộ**. Toàn bộ cột chấm của người review trong Excel được để trống.

## 1. Giả thuyết và thiết kế đối chứng

- **Giả thuyết:** Tiếp tục QLoRA từ `E02-v1` (`checkpoint-01484`) tối đa **1 epoch** trên `80` họ tình huống thiếu/đủ song ngữ mới (`320` mẫu) trộn `1:1` với `320` mẫu replay phân tầng từ `data/splits/e02-long-v1/train.jsonl` (`640` mẫu tổng) sẽ cải thiện rõ rệt khả năng hỏi đủ dữ kiện ngầm **và** giữ nguyên khả năng viết lại không hỏi thừa trên bản đủ lẫn prompt dài/hỏi rõ cũ (không lặp lại quên thảm họa của `E02-v2`).
- **Đối chứng:** `E02-v1` (`checkpoint-01484`, giữ nguyên tuyệt đối, không ghi đè).
- **System prompt:** Dùng **đúng system prompt mặc định của `E02-v1`** (`configs/experiments/e00_pilot.yaml`) cho cả hai nhánh để cô lập tác dụng thuần của adapter.

## 2. Cấu hình, ngân sách GPU và seed

- **Phần cứng:** `NVIDIA GeForce RTX 5050 Laptop GPU` (8 GB VRAM, `sm_120`, peak VRAM `< 8 GB`, thời gian train `< 10 phút`).
- **Huấn luyện QLoRA:** NF4 double-quant, BF16 compute, LoRA `r=16`, `alpha=32`, `dropout=0.05`, target `[q_proj, k_proj, v_proj, o_proj]` (`4.358.144` tham số trainable), khởi tạo từ trọng số `checkpoint-01484`, AdamW (`weight_decay=0.0`, `lr=5e-5`, `warmup_steps=8`, cosine decay, `max_grad_norm=1.0`), `effective_batch=8`, `max_rows=4`, `max_padded_tokens=2560`, `head_chunk=256`, `epochs=1` (`80` bước), `seed=42`, loss chỉ tính trên token trả lời (`assistant_completion_only`).
- **Kiểm tra bắt buộc trước/sau train:** (1) đối chiếu `batch_loss` với `completion_loss` (`<= 1e-3`) xác minh mask đúng, (2) gradient hữu hạn và khác 0, base đóng băng (`grad is None`), (3) trọng số adapter thay đổi thực sự (`max_abs_delta > 0`, `l2_delta > 0`, SHA-256 khác `checkpoint-01484`).
- **Đánh giá suy luận:** BF16, greedy, `repetition_penalty=1.10`, `max_input_tokens=768`, `max_new_tokens=256`, RAG tắt, nạp và chụp **CUDA Graphs riêng** cho từng adapter.

## 3. Phân chia dữ liệu và quy tắc chọn checkpoint

- **120 họ mới (`IMP001`–`IMP120`, 30 họ/miền × 4 miền, 4 mẫu/họ = `480` mẫu):**
  - `train`: `80` họ (`20`/miền = `320` mẫu mới) + `320` mẫu replay phân tầng (`e02-long-v1/train.jsonl`) → `640` mẫu.
  - `validation`: `16` họ (`4`/miền = `64` mẫu mới) + `64` mẫu replay phân tầng (`e02-long-v1/validation.jsonl`) → `128` mẫu.
  - `eval` (giữ kín, chỉ mở 1 lần sau khi chọn xong checkpoint): `24` họ (`6`/miền = `96` prompt).
  - Tách theo toàn bộ họ và `mold_id` (không rò rỉ khuôn). Không dùng bất kỳ câu nào trong bộ 96 câu và 48 câu Gemini trước đây làm mẫu huấn luyện.
- **Tập giữ kín tuyệt đối không chạm tới:** `p2-rc1`, `test` (`e02-long-v1/test.jsonl` / test chính thức), `OOD`, `marketing`, `MBPP`.
- **Quy tắc chọn checkpoint (chỉ dùng validation):** đánh giá ở các bước `0, 16, 32, 48, 64, 80`. Chọn checkpoint khác `0` có `val_combined_loss = 0.5 * val_new_loss + 0.5 * val_replay_loss` nhỏ nhất **thỏa điều kiện** `val_replay_loss <= step0_val_replay_loss + 0.03`. Nếu mọi bước đều vượt ngưỡng `+0.03`, ghi cảnh báo rõ ràng và chọn bước có `val_combined_loss` nhỏ nhất để báo cáo minh bạch.

## 4. Rubric và chỉ số chấm ẩn danh

- **Chỉ số chính:** `both_states_both_langs` (`n=24` họ): số họ mà cả **4/4** prompt (`missing-vi`, `missing-en`, `sufficient-vi`, `sufficient-en`) đều đạt.
- **Chỉ số phụ:** `same_lang_both_states` (`n=48` cặp), `missing_passed` (`n=48`), `sufficient_passed` (`n=48`), `over_ask_sufficient` (`n=48`), cờ `r` (hỏi lại dữ kiện đã cho), `h` (tự bịa giá trị), `k` (rơi/đổi ràng buộc), `l` (sai tiếng), `s` (giải hộ), `p` (lộ/xin PII), `e` (rỗng/không dừng EOS). Chấp nhận câu hỏi tương đương nghĩa hoặc xin một tài liệu/bảng chứa đủ thông tin cần thiết.
- **Khoảng tin cậy 95%:** bootstrap `10.000` lần (`seed=42`) lấy mẫu lại theo **toàn bộ họ** (giữ đủ 4 mẫu của mỗi họ cùng nhau, phân tầng theo miền).
- **Bộ lọc riêng tư v2 (`src/domainprompt/optimization/privacy_filter_v2.py`):** tách riêng hoàn toàn khỏi `clarify.py` và `privacy_filter.py` để đánh giá độc lập tác dụng của bộ lọc khỏi tác dụng của fine-tuning.
