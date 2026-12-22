# Biên bản tải và xác minh · 2026-12-18

Đã kiểm tra 5 repository công khai qua Hub API kèm thông tin blob. Dùng curl lấy từng tệp theo commit, giữ đường dẫn upstream. Không tải .gitattributes vì chỉ cấu hình Git của kho nguồn. Với OpenOrca-Viet đã kiểm trước 293.117.579 byte dữ liệu, 1.284 byte README và 2.363 byte .gitattributes, tổng 293.121.226 byte dưới 2 GB. Không cần cắt shard.

| Tệp tính từ data/raw/ | Byte | SHA-256 cục bộ |
|---|---:|---|
| `prompt_refinement/README.md` | 4073 | `a747391cc00871544f6681dc8c76e9ee6df5aca0c760534e8411aad131535af5` |
| `prompt_refinement/prompt-refinement-dataset.csv` | 2603017 | `2e34f90b2f71faa0e886281a320823c151285241100d14a79abf416e16a7167f` |
| `vietnamese_alpaca/README.md` | 1744 | `914a39e5115b60803bc0f6ba82c50ae9166d2d514c8d6a3344b1f12b91b8ffdc` |
| `vietnamese_alpaca/data/train-00000-of-00001-b0855b79e84114ca.parquet` | 26279260 | `329f8bbab53602f7153c4480fbf6bd607f07498546644b33e97e6a37d35f71e8` |
| `python_instructions/README.md` | 905 | `67b0c539cf751e23fb918f750e4fd6cc0de198ed925e3c399c954fa059de90d3` |
| `python_instructions/data/train-00000-of-00001-8b6e212f3e1ece96.parquet` | 11357076 | `bbc6fa528fcc17a845e863da8652bc02c2523373cd8cc0b9af1ffb374e9ae378` |
| `mbpp/README.md` | 9058 | `6377d5c76ba46b9e650daa6d5eb592e671c9b15586e39f23f50ed9bf2ac54cf6` |
| `mbpp/full/prompt-00000-of-00001.parquet` | 7878 | `a053e4bb85ceb77430ae80592addb4ca4dc6ba087592f9e04537800ee88b7431` |
| `mbpp/full/test-00000-of-00001.parquet` | 115824 | `566fd53060ffba5766dace1d1e2f4c38906781526de222b0dfbdbc325b696c77` |
| `mbpp/full/train-00000-of-00001.parquet` | 87223 | `09d125ca31edacb7800be8c67c45abff618faf0214ff551291817d06bdb914ae` |
| `mbpp/full/validation-00000-of-00001.parquet` | 25144 | `3f0ec060987432d99fe8fb409d31e6c67445b208a01741c5583517c80a10fe80` |
| `mbpp/sanitized/prompt-00000-of-00001.parquet` | 6717 | `73c623309b7b5d65fd5661204b35f779f8e66301aa9832d1ad4b8fc3b21151fd` |
| `mbpp/sanitized/test-00000-of-00001.parquet` | 60864 | `e9e9efa2c0d59ef5e55537a9d126b8f875d5ac010a8d75628d76824884e15850` |
| `mbpp/sanitized/train-00000-of-00001.parquet` | 33854 | `d95f8ad6d2fff08fe4826122d6e3e31f75716825d0c5c340d297aca5e9e0de0e` |
| `mbpp/sanitized/validation-00000-of-00001.parquet` | 13987 | `27e065fcab3c863959933328a7fdbf404e1bcb5464b1be6fe0dcd9530e420204` |
| `openorca_vi/OpenOrca-Viet.jsonl` | 293117579 | `a7948628e08e7255e5f9587bcf0e775b9d55672c2dd2fe40e8cfb78bb217afaa` |
| `openorca_vi/README.md` | 1284 | `efa65d0a4d0a9213dd19f32715a1928f9338808d75fc5e905ab2b146b153ed5d` |

**Kết quả.** DOWNLOADED cho 5 nguồn, 12 payload với tổng 333.708.423 byte và 5 card với 17.064 byte. Tất cả đúng kích thước. Đối chiếu 11 LFS bằng SHA-256 của Hub, CSV và 5 card bằng Git blob SHA-1 qua `git hash-object --no-filters`. Dùng `Get-FileHash -Algorithm SHA256` cho mọi tệp, lưu [manifest](metadata/SHA256SUMS) theo đường dẫn từ gốc.

**Đếm chỉ đọc.** DuckDB CLI 2.0.1 đọc footer Parquet từng tệp, schema, số hàng CSV và JSONL. Import-Csv kiểm tra độc lập CSV có dòng nhiều hàng. [Hub Viewer của CSV](metadata/hub/prompt_refinement.viewer.json) xác nhận 1.561, khác 4.349 trên card. [Viewer JSONL](metadata/hub/openorca_vi.viewer.json) và bộ đếm cục bộ cùng cho 121.178. Số hàng chưa qua dedup, chưa đánh giá chất lượng. Xem [cột và split](DATASET_REGISTRY.md).

Để tái lập, chọn URL cố định trong hồ sơ từng nguồn, dùng curl tải vào vị trí trống, so byte và hash trước khi chấp nhận. Nếu lệch, giữ bản gốc, đánh dấu FAILED và kiểm tra commit. PARTIAL dùng cho tập con, DEFERRED cho nguồn hoãn, LICENSE_REVIEW_REQUIRED ghi riêng tại [sổ quyền](DATA_LICENSES.md). Không chạy mã từ Hub hay mã trong MBPP.
