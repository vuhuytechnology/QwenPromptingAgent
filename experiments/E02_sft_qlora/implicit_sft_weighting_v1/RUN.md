# Thí nghiệm có đối chứng trọng số loss (`implicit_sft_weighting_v1`)

> **Tuyên bố minh bạch:** Toàn bộ lượt thí nghiệm này (rà soát pháp y `48` prompt thiếu của pilot trước, thiết kế `24` họ tình huống mới, huấn luyện QLoRA có trọng số, chấm mù `A/B/C` và kiểm hồi quy `242` prompt) do **Gemini thực hiện nội bộ**. Toàn bộ cột chấm của người review trong Excel được để trống.

## 1. Câu hỏi nghiên cứu và thiết kế đối chứng

- **Câu hỏi:** Chỉ tăng trọng số loss cho token trả lời của nhóm `missing` mới (lên ~`25%` tổng trọng số token đích toàn tập) có giúp Qwen hỏi đúng dữ kiện còn thiếu **và** giữ được khả năng viết lại prompt đã đủ dữ kiện hay không?
- **Ba nhánh đối chứng trên cùng `96` prompt giữ kín mới (`WGT001`–`WGT024`):**
  - **A.** `E02-v1` (`models/checkpoints/E02_fast_20261222T093756+0700/checkpoint-01484`) — mặc định hiện tại.
  - **B.** `implicit_sft_pilot_v1` (`models/checkpoints/implicit_sft_pilot_v1_20261222T171418+0700/checkpoint-00080`) — đối chứng cách train cũ (`w=1,0`).
  - **C.** Adapter mới của lượt này — **thay đổi duy nhất là trọng số loss của nhóm `missing`**.
- **Biến giữ cố định tuyệt đối giữa B và C:** khởi tạo từ `checkpoint-01484`, cùng `640` mẫu `implicit_sft_pilot_v1/data/train_mixed.jsonl`, cùng thứ tự lấy mẫu `torch.randperm(640, seed=42)`, cùng replay, cùng LoRA (`r=16, alpha=32, dropout=0.05`), `lr=5e-5`, warmup `8` bước, cosine decay, `effective_batch=8`, `max_rows=4`, `max_padded_tokens=2560`, `head_chunk=256`, `max_grad_norm=1.0`, `weight_decay=0.0`, `epochs=1` (`80` bước), `seed=42` và đúng system prompt mặc định `E02-v1` (`configs/experiments/e00_pilot.yaml`).

## 2. Phân tích mẫu số loss thực tế trong trainer cũ

Đọc từ `scripts/training/implicit_sft_pilot.py` và `src/domainprompt/training/batched.py`:

- Trong mỗi optimizer step `s = 1..80`, một batch gồm `8` mẫu $B_s$ được chia thành các microbatch qua `groups(data, batch_ids, max_rows=4, max_padded_tokens=2560)`.
- `eval_loss()` tính **tổng số token đích hợp lệ (gồm EOS) trên toàn bộ optimizer step** $D_s = \sum_{i \in B_s} T_i$, rồi truyền `D_s` làm mẫu số chung cho mọi microbatch trong step đó (`F.cross_entropy(..., reduction="sum") / denominator`).
- Do đó, trọng số hiệu dụng của nhóm $g$ **ở từng step** không bằng đúng tỷ trọng toàn tập `9,77%` mà thay đổi theo thành phần `8` mẫu của từng step:
  - **Số token đích toàn tập (`640` mẫu, gồm EOS):** `missing = 4.204` (`9,7672%`), `sufficient = 5.844` (`13,5774%`), `replay = 32.994` (`76,6554%`), tổng `43.042`.
  - **Trọng số hiệu dụng theo step khi chưa gán trọng số (`w=1,0`, `80` step, `seed=42`):**
    - `missing`: TB **`12,2971%`**, trung vị `10,1145%`, min `0,0000%`, max `65,1961%` (`8/80` step không có mẫu `missing` nào).
    - `sufficient`: TB `15,1071%`, trung vị `12,7628%`, min `0,0000%`, max `57,2993%`.
    - `replay`: TB `72,5958%`, trung vị `78,1308%`, min `0,0000%`, max `94,1957%`.

## 3. Công thức, hệ số cố định và tỷ trọng mục tiêu

Chỉ đặt hệ số cho nhóm `missing` mới; giữ nguyên `w_sufficient = 1,0` và `w_replay = 1,0`:

$$w_{\text{missing}}^{\text{exact}} = \frac{T_{\text{sufficient}} + T_{\text{replay}}}{3 \cdot T_{\text{missing}}} = \frac{5844 + 32994}{3 \times 4204} = 3{,}079448$$

Chốt trước **một hệ số cố định duy nhất** `w_missing = 3.08` (không quét nhiều hệ số trên tập đánh giá). Chuẩn hóa mỗi optimizer step bằng **tổng trọng số token hợp lệ trong cả optimizer step** $W_s = \sum_{i \in B_s} w_i T_i$:

$$\mathcal{L}_s = \frac{1}{W_s} \sum_{i \in B_s} w_i \sum_{t=1}^{T_i} \mathrm{CE}(\text{logits}_{i,t}, y_{i,t})$$

- **Tỷ trọng token đích có trọng số khi `w_missing = 3,08`:**
  - **Toàn tập:** `missing = 25,0034%`, `sufficient = 11,2848%`, `replay = 63,7118%`.
  - **Hiệu dụng theo step (`80` step, `seed=42`):** `missing` TB **`26,6181%`** (trung vị `25,7379%`, min `0,0000%`, max `85,2280%`), `sufficient` TB `12,2123%`, `replay` TB `61,1696%`.

## 4. Kiểm thử bắt buộc trước khi huấn luyện

1. **CPU unit tests (`tests/unit/test_weighted_batched.py`):**
   - Mọi hệ số bằng `1,0` tái tạo đúng `batched.batch_loss` cả giá trị loss lẫn toàn bộ gradient (`abs_diff <= 1e-6`).
   - Chia một batch thành các microbatch (toàn batch vs `2` microbatch vs `6` microbatch `1` mẫu) với `w_missing = 3.08` và mẫu số chung $W_s$ cho cùng tổng loss và gradient (`abs_diff <= 1e-6`).
2. **Kiểm tra GPU trước vòng train:** mask check `completion_loss` vs `weighted_batch_loss(w=1)` trong `autocast(bfloat16)` (`<= 5e-3`), tương đương `w=1` vs `batched.batch_loss` (`<= 1e-4`), bất biến chia microbatch với `[3.08, 1.0]` (`<= 1e-4`).
3. **Trong và sau train:** gradient hữu hạn khác `0`, base đóng băng, trọng số thay đổi thực tế (`max_abs_delta > 0`, `l2_delta > 0`), SHA-256 khác cả `checkpoint-01484` lẫn `checkpoint-00080`, nạp lại checkpoint được chọn chạy forward hữu hạn.

## 5. Quy tắc chọn checkpoint (chỉ dùng validation)

Đánh giá không trọng số ở các bước `0, 16, 32, 48, 64, 80` trên cùng `new_val.jsonl` (`64` mẫu, ghi thêm chẩn đoán `val_new_missing_loss` và `val_new_sufficient_loss`) và `replay_val.jsonl` (`64` mẫu). Giữ nguyên quy tắc từ pilot trước: chọn bước khác `0` có `val_combined_loss = 0.5 * val_new_loss + 0.5 * val_replay_loss` thấp nhất **thỏa** `val_replay_loss <= step0_val_replay_loss + 0.03`.

## 6. Đánh giá mù `A/B/C` và hồi quy

- **Bộ đánh giá mới (`WGT001`–`WGT024`, `96` prompt):** `24` họ hoàn toàn mới (`6`/miền × `4` miền), `0` trùng khuôn với `120` họ pilot cũ và `0` trùng văn bản chính xác với `12` nguồn được phép đọc.
- **Cấu hình suy luận:** BF16, greedy, `repetition_penalty=1,10`, tối đa `768 + 256` token, RAG tắt, CUDA Graphs nạp và chụp riêng cho từng adapter (`A`, `B`, `C`), chấm đầu ra **trước** bộ lọc riêng tư hoặc bước định dạng.
- **Phép so chính:** `C − B` (đo tác dụng thuần của tăng trọng số loss). **Phép so ròng:** `C − A` (so với mặc định `E02-v1`). Khoảng tin cậy 95% bằng bootstrap `10.000` lần (`seed=42`) lấy mẫu lại theo toàn bộ họ (`n=24`).
- **Hồi quy (`242` prompt):** `96` prompt pilot cũ + `146` prompt `IND/FUP/P7`, áp dụng bộ lọc riêng tư `privacy_filter_v2.py` đã khóa.
- **Giữ kín tuyệt đối:** `p2-rc1`, `test` chính thức (`e02-long-v1/test.jsonl`), `OOD`, `marketing`, `MBPP`.
- **Nếu cả B và C đạt `0/48` hỏi đủ trên `WGT`:** báo cáo trung thực kết quả âm kèm lỗi chiếm đa số và dừng lượt này; giữ nguyên `E02-v1` mặc định.
