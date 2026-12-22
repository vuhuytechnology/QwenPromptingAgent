# 05 · Kiến trúc đề xuất

## Ranh giới trách nhiệm

Một quy trình cục bộ có giao diện dữ liệu rõ ràng giúp thay đổi đúng một thành phần mỗi lần. Phase 0 chỉ xác định hợp đồng. Không có dịch vụ đang chạy. Với MVP, người dùng chọn miền hoặc giữ chế độ chung. Phân loại tự động là hạng mục sau MVP.

```mermaid
flowchart TD
  U[Yêu cầu và miền tùy chọn] --> V[Lọc dữ liệu nhạy cảm và ghi ràng buộc]
  V --> I[Nhận diện ý định và phần thiếu]
  I -->|Thiếu dữ kiện quyết định| Q[Hỏi làm rõ]
  I -->|Đủ dữ kiện| P[Chuẩn bị prompt]
  I -->|Bật RAG| R[Tra nguồn đã duyệt]
  K[(Corpus có phiên bản)] --> R
  R -->|Bằng chứng kèm định danh| P
  P --> M[Qwen và adapter tùy chọn]
  M --> G[Kiểm tra ý định, nguồn và định dạng]
  G -->|Đạt| O[Prompt để người dùng duyệt]
  G -->|Còn mơ hồ| Q
  G -->|Không an toàn| H[Dừng và chuyển người xem xét]
  O -. Chỉ trong benchmark .-> B[Downstream model cố định]
```

## Giao tiếp và lỗi

- Input đi qua validation, giữ bản gốc riêng. Ý định, ràng buộc và thông tin thiếu là dữ liệu có cấu trúc. Không đưa nhãn tham chiếu của tập test vào prompt.
- Retrieval nhận query đã giảm thông tin riêng tư. Đầu ra gồm đoạn, locator, revision và score. Nếu không có bằng chứng thích hợp, ghi lý do và quay về chế độ không context hoặc hỏi lại.
- Prompting cô lập chỉ thị hệ thống khỏi văn bản người dùng và trích dẫn. Inference dùng cùng tokenizer với SFT. Validation chặn câu trả lời trực tiếp, vượt ngân sách hoặc thay đổi điều kiện. Không tự lặp vô hạn.
- Benchmark đọc kết quả sau khi người chấm đã được che tên biến thể. Tracking lưu ID, cấu hình và số đo thay vì prompt nhạy cảm.

**Đánh đổi.** Các bước tách biệt giúp ablation và điều tra lỗi, nhưng nhiều lần gọi model gây tăng latency. Ưu tiên một lượt sinh. Chỉ cân nhắc tách API khi có nhu cầu đo được.

Bàn giao [luồng ngoại tuyến](diagrams/offline.md) và [quyết định kiến trúc](decisions/0001-local-first.md). Nghiệm thu tương lai khi tắt được adapter và retrieval độc lập, mỗi nhánh lỗi có trạng thái rõ, truy được nguồn của từng đoạn và downstream không nằm trong luồng phục vụ. Xem [hợp đồng dữ liệu](08_dataset_strategy.md).
