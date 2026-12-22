# Quản trị dữ liệu

Đọc [danh mục](DATASET_REGISTRY.md), [quyền sử dụng](DATA_LICENSES.md) và [biên bản tải](DOWNLOAD_REPORT.md) trước khi lập thí nghiệm. Dữ liệu tại `raw/` là ảnh chụp bất biến. Giữ cả dataset card. Thư mục này không đi theo Git. Chỉ đưa metadata, checksum, schema và placeholder vào kiểm soát phiên bản.

- `external/` dành cho nguồn ngoài Hub có hồ sơ quyền. Bản trung gian sau làm sạch sẽ vào `interim/`, bản đạt schema vào `processed/`. Không ghi đè bản cũ.
- `synthetic/` dành cho nhãn do teacher đề xuất sau duyệt. Thư mục marketing được giữ trống để bảo vệ miền OOD. Không huấn luyện từ output của bộ instruction.
- `splits/` sẽ lưu ánh xạ ID theo nhóm ý định, `preference/` giữ chosen và rejected liên kết cùng ID. `benchmarks/` tách biệt khỏi corpus huấn luyện.
- `metadata/hub/` lưu phản hồi Hub. `metadata/*.json` mô tả từng nguồn và tệp. `schemas/` là hợp đồng dự kiến, chưa áp dụng lên raw.

Điều kiện chuyển giai đoạn gồm đối chiếu hash, ghi rõ phạm vi license và kiểm trùng ngữ nghĩa. Phase 0 chưa sinh nhãn, làm sạch, gộp, chia tập hay chạy mã dữ liệu. Xem [chiến lược](../docs/08_dataset_strategy.md).
