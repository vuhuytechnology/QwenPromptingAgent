# Ranh giới mã nguồn tương lai

Phase 0 chỉ có cấu trúc thư mục. core quản lý hợp đồng, data và preprocessing xử lý bản dẫn xuất, classification dành cho routing, prompting xây chỉ dẫn. training và inference giữ trách nhiệm tách biệt.

retrieval cung cấp đoạn có nguồn, optimization điều phối, validation kiểm ràng buộc, evaluation đo độc lập. api và utils chỉ mở khi có nhu cầu. Không đặt logic ML trong giao diện. Xem [kiến trúc](../docs/05_system_architecture.md).
