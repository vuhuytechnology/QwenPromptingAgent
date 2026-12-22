# Hợp đồng JSON Schema

Bảy schema Draft 2020-12 mô tả từng bản ghi tương lai. raw_prompt là dạng logic chuẩn hóa, khác định dạng nguyên bản trên Hub. Không áp schema này trực tiếp để sửa raw.

Mọi tệp cần qua kiểm tra meta-schema. Khi có dữ liệu được duyệt, bật kiểm format, xác minh khác biệt chosen/rejected, liên kết parent_id, license và group_id ngoài validator. Xem [quy tắc chuyển đổi](../../docs/08_dataset_strategy.md).
