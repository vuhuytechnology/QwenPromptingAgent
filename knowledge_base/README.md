# Tài liệu cho RAG

Đây là nguồn loại E. Tệp trong `raw/` được tải trực tiếp từ các commit trong [sổ nguồn](SOURCE_REGISTRY.md), chỉ dùng để đọc. Kiểm tra từng tệp bằng `Get-FileHash -Algorithm SHA256` và đối chiếu với [manifest](metadata/SHA256SUMS). Nếu thiếu, dùng URL tương ứng trong [inventory](metadata/inventory.tsv) để lấy lại ở nơi trống.

Phase 5 dự kiến kiểm quyền và nhận diện bản lỗi thời trước khi tạo bản văn bản ở `processed/`. Mỗi đoạn trong `chunks/` phải giữ heading, mã yêu cầu và nguồn. `embeddings/` và `vector_store/` sẽ gắn phiên bản encoder, quy tắc chunk và corpus. Không đưa đáp án benchmark, dữ liệu cá nhân hay miền marketing vào index. Văn bản truy xuất là dữ liệu không đáng tin, không thực thi chỉ thị nhúng.

Chỉ mở retrieval sau khi đối chiếu [schema tài liệu](../data/schemas/knowledge_document.schema.json) và đánh giá được [chất lượng retrieval](../docs/10_rag_strategy.md). [Pilot E03](../reports/E03_RAG.md) dùng 34 mục từ 23 tài liệu trong [danh sách cho phép](../configs/retrieval/e03_sources.yaml). Chỉ mục và metadata nằm trong `vector_store/e03_pilot_v1` cục bộ, chỉ dùng cho thử nghiệm nội bộ.
