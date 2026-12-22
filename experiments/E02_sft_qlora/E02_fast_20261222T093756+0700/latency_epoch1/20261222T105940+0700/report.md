# E02 · Độ trễ suy luận trên máy cục bộ

Checkpoint 1484 · NVIDIA GeForce RTX 5050 Laptop GPU · BF16 + LoRA · batch 1.
Mỗi chế độ có 16 request đã làm nóng. Giá trị trong ô là trung bình / p50 / p95. TPS gộp dùng tổng token chia tổng giây E2E.

| Chế độ | TTFT ms | TPOT ms | TPS gộp | E2E ms | Khớp generate |
|---|---:|---:|---:|---:|---:|
| generate | 129.20 / 121.35 / 347.53 | 103.69 / 106.12 / 156.08 | 10.79 | 4319.58 / 3696.05 / 12641.87 | 16/16 |
| eager | 119.75 / 123.07 / 172.81 | 95.20 / 102.67 / 133.53 | 12.53 | 3720.64 / 3495.61 / 8297.40 | 16/16 |
| graph | 62.68 / 57.45 / 106.34 | 19.48 / 19.66 / 20.46 | 47.80 | 975.45 / 697.88 / 3431.80 | 16/16 |

Chế độ đã chọn **graph** theo E2E trung bình thấp nhất trong các nhánh khớp chuỗi token và EOS với generate trên toàn bộ mẫu.
Đây là phép đo nội bộ, không đánh giá chất lượng trên test. Xem RUN.md ở thư mục cha để biết cách đo và giới hạn.

Thời gian nạp 9.41 giây. Thiết lập các chế độ (giây) {'generate': 0.000960299999860581, 'eager': 0.025948400000743277, 'graph': 3.9065999000004012}.
