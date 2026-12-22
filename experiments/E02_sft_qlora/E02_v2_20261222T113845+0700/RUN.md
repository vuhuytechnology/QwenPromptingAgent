# E02-v2 · DP-017/018 · Điều chỉnh sau pilot

Ngày 22/12/2026. Chủ dự án yêu cầu triển khai bước xử lý sau pilot, báo lại để review. RQ2 nội bộ, không thay base, adapter gốc, p2-rc1 hoặc các tập cũ. Không dùng test, OOD, MBPP, không mở Phase 5. Nhãn bổ sung do AI soạn, chưa có xác nhận độc lập của người.

Dùng checkpoint 1.484 làm điểm khởi đầu cho một lượt SFT bổ sung trên các tình huống mới và các nhãn train chỉnh có truy vết. Không lặp toàn bộ tập train. Chọn theo loss token đích trên tập validation bổ sung tách theo tình huống, so với checkpoint ban đầu trên cùng tập. Không dùng kết quả pilot để chọn bước. Lưu ở thư mục checkpoint riêng. Không tự kích hoạt bản mới.

Cố định nhóm Q–X trong fresh.json trước khi train, do Codex soạn riêng. So E02 với E02-v2 trên 16 ca mới, 32 ca hồi quy A–P và 16 control trung tính. Tái sử dụng đúng đầu ra E02 cũ của DP-018 trên A–P và control. Cùng system E00 hoặc trung tính, base BF16, seed 42, greedy, batch 1, 768 + 256 token, penalty 1,1. Giữ nguyên định nghĩa đạt của pilot. Chấm AI ẩn tên nhánh, ghi riêng phản hồi khớp nguyên văn lượt trước, so khớp control sau chuẩn hóa khoảng trắng ngoài cùng và quanh dấu phẩy. Chỉ so nội bộ, không có downstream. Đề mới do cùng người thiết kế theo nhóm lỗi đã biết, không đại diện lưu lượng thực tế. Giữ pilot, control và mọi bản dịch của chúng ngoài dữ liệu train.
