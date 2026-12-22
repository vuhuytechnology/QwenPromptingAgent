# E02 · Ảnh hưởng của phạt lặp trên validation

Ngày 22/12/2026. Đối chiếu trên cùng 2.968 mẫu validation e02-long-v1 cho từng phiên bản. Mỗi bước đều có tiền tố nhãn đúng. Dùng hai cột điểm đã lưu trước và sau phạt lặp. Giữ nguyên cấu hình 1,1. Không chạy lại mô hình hoặc đọc nội dung test.

| Bản | Nhóm | n | Khớp ở 1,1 | Khớp ở 1,0 | Thêm khi bỏ phạt | Mất khi bỏ phạt | Chênh lệch (điểm %) | Khoảng 95% |
|---|---|---:|---:|---:|---:|---:|---:|---:|
| v1 | Tổng | 2968 | 890 | 1028 | 232 | 94 | +4,65 | +3,44 đến +5,86 |
| v1 | Viết lại | 2082 | 699 | 780 | 159 | 78 | +3,89 | +2,40 đến +5,43 |
| v1 | Hỏi rõ | 886 | 191 | 248 | 73 | 16 | +6,43 | +4,35 đến +8,70 |
| v2 | Tổng | 2968 | 169 | 191 | 74 | 52 | +0,74 | -0,04 đến +1,52 |
| v2 | Viết lại | 2082 | 143 | 157 | 59 | 45 | +0,67 | -0,39 đến +1,72 |
| v2 | Hỏi rõ | 886 | 26 | 34 | 15 | 7 | +0,90 | -0,22 đến +1,98 |

Trên v1, bỏ phạt làm tăng số mẫu khớp từ 890 lên 1.028 nhưng cũng làm 94 mẫu đang khớp chuyển thành trượt. Mức tăng về khớp nhãn chưa đủ để kết luận đầu ra tự sinh bớt lỗi hay không lặp câu.

Đây là phân tích bổ sung sau khi xem kết quả. Bootstrap 10.000 lần với seed 42 trên các block trong từng miền, giữ cả hai ngôn ngữ. Các khoảng mang tính mô tả. Tổng và từng hành động được lấy mẫu riêng.

[Kết quả chính](E02_HOLDOUT.md) · [Mã tái tính](../scripts/evaluation/validation_penalty.py) · [Nguồn điểm](../experiments/E02_sft_qlora/E02_holdout_20261222T125610+0700/status.json).
