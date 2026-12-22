# E02 · Độ trễ suy luận trên máy cục bộ

Checkpoint 36 · NVIDIA GeForce RTX 5050 Laptop GPU · BF16 + LoRA · batch 1.
Mỗi chế độ có 16 request đã làm nóng. Giá trị trong ô là trung bình / p50 / p95. TPS gộp dùng tổng token chia tổng giây E2E.

| Chế độ | TTFT ms | TPOT ms | TPS gộp | E2E ms | Khớp generate |
|---|---:|---:|---:|---:|---:|
| generate | 107.44 / 104.21 / 149.69 | 76.84 / 77.41 / 83.40 | 12.68 | 5066.82 / 2989.63 / 11342.65 | 16/16 |
| decode_graph | 107.59 / 107.96 / 128.49 | 19.22 / 19.18 / 19.53 | 47.82 | 1343.55 / 802.38 / 2957.57 | 14/16 |

Chế độ đã chọn **generate** theo E2E trung bình thấp nhất trong các nhánh khớp chuỗi token và EOS với generate trên toàn bộ mẫu.
Đây là phép đo nội bộ, không đánh giá chất lượng trên test. Xem RUN.md ở thư mục cha để biết cách đo và giới hạn.

Thời gian nạp 8.65 giây. Thiết lập các chế độ (giây) {'decode_graph': 2.3792990000001737}.
