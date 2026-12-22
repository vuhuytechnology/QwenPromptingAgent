# E02 · Độ trễ suy luận trên máy cục bộ

Checkpoint 36 · NVIDIA GeForce RTX 5050 Laptop GPU · BF16 + LoRA · batch 1.
Mỗi chế độ có 16 request đã làm nóng. Giá trị trong ô là trung bình / p50 / p95. TPS gộp dùng tổng token chia tổng giây E2E.

| Chế độ | TTFT ms | TPOT ms | TPS gộp | E2E ms | Khớp generate |
|---|---:|---:|---:|---:|---:|
| generate | 107.44 / 104.21 / 149.69 | 76.84 / 77.41 / 83.40 | 12.68 | 5066.82 / 2989.63 / 11342.65 | 16/16 |
| eager | 97.29 / 102.38 / 125.25 | 72.15 / 69.23 / 90.57 | 14.11 | 4553.51 / 2644.42 / 10994.87 | 14/16 |
| graph | 60.81 / 56.38 / 102.38 | 18.99 / 19.04 / 20.19 | 49.88 | 1287.98 / 707.22 / 2946.04 | 14/16 |

Chế độ đã chọn **generate** theo E2E trung bình thấp nhất trong các nhánh khớp chuỗi token và EOS với generate trên toàn bộ mẫu.
Đây là phép đo nội bộ, không đánh giá chất lượng trên test. Xem RUN.md ở thư mục cha để biết cách đo và giới hạn.

Thời gian nạp 9.20 giây. Thiết lập các chế độ (giây) {'generate': 0.00011869999980262946, 'eager': 0.016845299998749397, 'graph': 3.291113999999652}.
