# Luồng nghiên cứu ngoại tuyến dự kiến

```mermaid
flowchart LR
  A[Raw và checksum] --> B[Rà quyền, PII và họ ý định]
  B --> C[Train đã duyệt]
  B --> D[Validation]
  B --> T[Test và OOD niêm phong]
  C --> S[SFT một adapter]
  K[Nguồn tài liệu] --> F[Rà quyền, loại giao với test]
  F --> I[Index có phiên bản]
  S --> V[Chọn cấu hình trên validation]
  I --> V
  D --> V
  V --> L[Khóa cấu hình và rubric]
  L --> E[Đánh giá ghép cặp]
  T --> E
  E --> R[Báo cáo hiệu ứng và chi phí]
```

Kiểm giao trước khi niêm phong do người quản lý tập đánh giá thực hiện, chỉ chuyển ID cần loại cho người huấn luyện. Không dùng kết quả test để chỉnh adapter. Nếu phát hiện trùng sau mở test, ghi sự cố, đóng băng run và thiết kế phiên bản benchmark khác. Xem [kiến trúc](../05_system_architecture.md).
