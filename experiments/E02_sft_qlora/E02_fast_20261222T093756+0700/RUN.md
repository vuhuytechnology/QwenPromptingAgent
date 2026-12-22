# E02 · E02_fast_20261222T093756+0700

DP-017, RQ2, 22/12/2026. Tiếp tục [lượt gốc](../E02_long_20261222T091429+0700/RUN.md) trên cùng máy, cùng môi trường và cùng dữ liệu nội bộ. Kế thừa toàn bộ thiết kế, tiêu chí chọn và giới hạn của lượt gốc. Nạp adapter, AdamW, trạng thái ngẫu nhiên và bộ đếm từ checkpoint ngay khi tạm dừng. Kiểm chữ ký gốc và lưu SHA-256 checkpoint cha, runner, config, dữ liệu, phiên bản và phần cứng trong attempt theo PID.

Thay đổi cách xử lý trên GPU theo yêu cầu tăng tốc. Giữ tập mẫu của mỗi bước, xếp theo độ dài bên trong bước, đệm phải, giữ nguyên nhãn assistant và EOS. Tính loss theo khối 256 token đích, chia cho tổng token đích trong bước. Validation dùng cùng cách tính, không dropout. Thứ tự dropout và làm tròn BF16 có thể thay đổi kết quả từng bước.

Đối chiếu loss với cách cũ trên hai mẫu train khi tắt dropout. Thử bốn cấu hình trên cùng bước train kế tiếp, mỗi cấu hình một lượt làm nóng và một lượt đo forward/backward, không cập nhật AdamW. Chọn thời gian đo thấp nhất trong các cấu hình có gradient hữu hạn và peak cấp phát tối đa 6.800 MiB. Khôi phục RNG trước khi train. Lưu kết quả tại benchmark.json, diễn biến tại metrics.jsonl và progress.json. Nếu hết VRAM khi train, xóa gradient dở và thử lại bước đó với một mẫu mỗi lượt.
