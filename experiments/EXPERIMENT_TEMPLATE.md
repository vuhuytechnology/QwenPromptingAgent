# Phiếu một lần chạy

Tạo bản riêng khi mở thí nghiệm. Khóa phần thiết kế trước khi đo để tránh chọn giả thuyết theo kết quả. Mỗi thay đổi về split, template, precision hoặc seed phải tạo run mới. Không điền giá trị dự đoán vào ô thực đo.

## Đăng ký trước

| Trường | Giá trị |
|---|---|
| Experiment ID E00–E06 và run ID | |
| RQ, giả thuyết, biến chính và đối chứng | |
| Base, tokenizer, adapter và revision | |
| Dataset version, split hash, n và group_id | |
| Corpus, encoder, index và k | |
| Cấu hình, hash, template, context và decoding | |
| Seed, revision mã, lock và phiên bản thư viện | |
| Phần cứng, hệ điều hành, driver, chế độ nguồn | |
| Executor, rubric, phép kiểm định và tiêu chí dừng | |
| Hướng dẫn tái lập, thư mục và thứ tự thao tác | |

## Đo và kết luận

| Trường | Giá trị thực tế |
|---|---|
| Thời điểm, trạng thái và lý do dừng | |
| Thời lượng huấn luyện (s) | |
| Inference latency p50/p95 (ms), số lần đo và warm-up | |
| Peak VRAM train/inference (MiB) | |
| Token, loss, retrieval, điểm từng tiêu chí | |
| Downstream, n, effect size, CI và p hiệu chỉnh | |
| Quan sát, lỗi và thay đổi ngoài dự kiến | |
| Giới hạn và nhiễu còn lại | |
| Kết luận theo RQ, điều kiện áp dụng | |
| Artifact, checksum và xác minh tái lập | |

Đính kèm số liệu đã loại PII và liên kết [nhật ký](EXPERIMENT_LOG.md). Nếu phép đo không áp dụng, ghi lý do sau chạy. Không dùng 0 thay cho dữ liệu thiếu.
