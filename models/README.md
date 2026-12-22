# Tài sản model

Ngày 20/12/2026 đã chuẩn bị Qwen gốc để chạy E00. Sao chép thêm trọng số Safetensors và ba tệp tokenizer từ bản cục bộ có sẵn, không sửa nguồn. Đã kiểm SHA-256 LFS cho trọng số và Git blob cho tám tệp còn lại, đối chiếu với [metadata Hub](metadata/qwen.json). [Biên bản xác minh](../experiments/E00_original_model/E00_verify_20261220T102619757732+0700/log.json) có kích thước và SHA-256 từng tệp, template, EOS, pad và revision. Phase 2 bổ sung tokenizer.json và model.safetensors của [E5](https://huggingface.co/intfloat/multilingual-e5-small/tree/614241f622f53c4eeff9890bdc4f31cfecc418b3) từ bản cục bộ đúng revision. Năm tệp dùng lúc chạy được [đối chiếu](../data/metadata/p2-rc1/leakage.json). Chỉ dò trùng trên CPU, không lưu vector hay lập index. BGE-M3 vẫn chỉ có metadata.

| Model | Commit | Vị trí | Giấy phép theo Hub |
|---|---|---|---|
| [Qwen/Qwen2.5-1.5B-Instruct](https://huggingface.co/Qwen/Qwen2.5-1.5B-Instruct) | `989aa7980e4cf806f80c7fef2b1adb7bc71aa306` | `base/Qwen2.5-1.5B-Instruct/` | Apache-2.0, có LICENSE |
| [intfloat/multilingual-e5-small](https://huggingface.co/intfloat/multilingual-e5-small) | `614241f622f53c4eeff9890bdc4f31cfecc418b3` | `embeddings/multilingual-e5-small/` | MIT, chỉ có khai báo trên card |
| [BAAI/bge-m3](https://huggingface.co/BAAI/bge-m3) | `5617a9f61b028005a4858fdac845db406aefb181` | `embeddings/bge-m3/` | MIT, chỉ có khai báo trên card |

Git bỏ qua các thư mục model tải về. [Manifest Phase 0](metadata/SHA256SUMS) chỉ gồm tài sản ban đầu. Khi khôi phục Qwen cho Phase 1, lấy đúng 9 tên trong mục `files` của biên bản xác minh qua `https://huggingface.co/{repo_id}/resolve/{commit}/{file}`. Bốn tệp bổ sung là model.safetensors, tokenizer.json, vocab.json và merges.txt. Lưu ở vị trí trong bảng, chạy lại `verify` theo [hướng dẫn](../docs/17_setup_guide.md). Không tải mã thực thi hoặc revision khác.

Trong Phase 4, lưu adapter riêng theo base revision, dataset hash, seed và run ID. `checkpoints/` dành cho trạng thái phục hồi tạm thời. Chỉ dùng `merged/` hoặc `quantized/` sau đánh giá sai khác và rà quyền phân phối. Giữ nguyên base để có thể gỡ adapter. Xem [quyết định chọn model](../docs/06_model_selection.md).
