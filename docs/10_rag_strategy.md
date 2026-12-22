# 10 · Chiến lược Retrieval-Augmented Generation

## Khi nào cần truy xuất

SFT dạy cách sử dụng hoặc từ chối thông tin. RAG cung cấp tri thức cập nhật từ tài liệu có phiên bản, giúp truy nguyên thuật ngữ. Retrieval có thể tăng độ trễ, lấn chỗ ràng buộc hoặc đưa vào hướng dẫn không phù hợp. Chỉ thêm nội dung liên quan trực tiếp tới yêu cầu.

## Quy trình dự kiến Phase 5

1. **Document Ingestion.** Lọc [sổ nguồn](../knowledge_base/SOURCE_REGISTRY.md) theo giấy phép, revision, ngôn ngữ, độ tin cậy và phiên bản kỹ thuật. Đọc MDX/RST như văn bản bất hoạt. Gắn ID, URL, locator, checksum, quyền và ngày. Cách ly PII, đáp án benchmark và chỉ thị đáng ngờ.
2. **Document Chunking.** Tách theo heading hoặc mã ASVS, giữ đơn vị nghĩa và ngoại lệ cùng nhau. Khởi đầu 192 token E5, overlap 32. So với 128 và 256 trên development. Tránh đếm hai đoạn overlap là hai bằng chứng độc lập.
3. **Embeddings.** Dùng E5-small trên CPU nếu phù hợp. Thêm `query: ` và `passage: `, mean pooling có attention mask, chuẩn hóa L2. Kiểm 512 token gồm prefix. Khi đổi encoder, tạo index mới, không trộn vector khác không gian.
4. **Semantic Search và Vector Databases.** So cosine = (q·d)/(‖q‖‖d‖) với vector khác 0. Khi chuẩn hóa, dot product cho cùng thứ tự. ChromaDB cục bộ lưu metadata và lọc miền. FAISS là phương án so tốc độ, cần tự quản mapping tài liệu. Kiểm chiều của distance và similarity.
5. **Domain Routing và Top-K Retrieval.** MVP dùng miền do người chọn hoặc tìm trong nguồn chung. So k = 1, 3, 5, mặc định giả thuyết 3. Hiệu chỉnh ngưỡng từ chối trên validation có cả query không đáp án. OOD chính không có corpus marketing.
6. **Context Injection.** Khử đoạn trùng, ưu tiên bằng chứng đúng phiên bản, chèn tối đa 320 token Qwen trong tổng 768 token input. Đếm lại sau render vì tokenizer khác nhau. Giữ yêu cầu gốc trước. Khi xung đột, hỏi phiên bản hoặc bỏ đoạn, không chọn theo phỏng đoán.
7. **Nâng cao.** Hybrid Search có thể hợp thứ hạng lexical BM25 với dense để bắt mã tiêu chuẩn. Reranking chấm lại cặp query–đoạn bằng cross-encoder. Cả hai phải chứng minh lợi ích riêng trước chi phí mới.

## Retrieval Evaluation

Gán relevance theo query–đoạn trên snapshot đóng băng, tách query không có bằng chứng. Đo Precision@k, Recall@k, mức liên quan phần thực sự chèn và tỉ lệ từ chối đúng. Đối chiếu no-context, retrieved và oracle context trên cùng câu để tách lỗi tìm kiếm và lỗi sử dụng. Oracle chỉ dùng chẩn đoán, không tham gia tính kết quả phục vụ.

Bàn giao manifest index, nhãn liên quan, báo cáo recall song ngữ và delta downstream E03/E00, E04/E02. Chỉ nghiệm thu khi truy được nguồn từng đoạn, loại dữ liệu cấm, đo được fallback và phục hồi snapshot. Pilot riêng đã dùng [FAISS CPU](decisions/0002-e03-faiss.md) và khóa k = 1, ngưỡng 0,825. [Kết quả](../reports/E03_RAG.md) chỉ đo truy xuất và viết lại, chưa đo downstream. Xem [cấu hình](../configs/retrieval/local.yaml), [P10–12](19_references.md) và [đánh giá](11_evaluation_methodology.md).
