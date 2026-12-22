# 08 · Chiến lược dữ liệu

## Đơn vị và nguồn

Đơn vị nghiên cứu là một **ý định** với ràng buộc, ngôn ngữ, miền và hành động mong đợi. Một nhóm có thể chứa nhiều phiên bản dịch hoặc paraphrase. Dữ liệu gốc giữ nguyên. Chỉ một nguồn hiện có cặp viết lại trực tiếp. Các cặp instruction–response không được dùng làm nhãn tối ưu. Xem [registry](../data/DATASET_REGISTRY.md) và [rá soát quyền](../data/DATA_LICENSES.md).

## Bản chờ duyệt p2-rc1

Ngày 20/12/2026, Codex soạn cục bộ 44 nhóm độc lập theo thiết kế. Mỗi nhóm có một cặp yêu cầu Việt và Anh, cùng ý định và cùng split. Gán cố định theo nhóm từ trước khi dò trùng. Train có 8 nhóm mỗi miền, validation và test mỗi tập 1 nhóm mỗi miền. Marketing có tệp OOD riêng. Không đưa cặp E00 hoặc câu trả lời upstream vào nhãn. Quyền hiện tại chỉ dành cho rà soát nội bộ. Xem [báo cáo](../reports/PHASE_02_DATASET_REPORT.md).

Quy tắc soạn nhãn phiên bản 1. Giữ nguyên ngôn ngữ, ý định, con số, phủ định và định dạng. Viết lại khi có thể thực hiện, hỏi đúng thông tin quyết định khi thiếu. Không trả lời hộ, gắn vai trò tùy tiện hay bổ sung mục tiêu. Ghi chú ý định và tiêu chí cho người rà dùng tiếng Việt ở cả hai ngôn ngữ. Mức easy áp dụng cho mục tiêu đơn giản, medium cho nhiều điều kiện hoặc kiến thức chuyên ngành, hard cho ràng buộc tương tác hoặc nhiều biến phụ thuộc. Chờ người chấm xác nhận.

Quét PII và dấu hiệu marketing trên bản soạn, so chuẩn hóa NFKC, chữ thường và token chữ/số, Jaccard trên bộ ba ký tự và cosine E5 song ngữ. Dùng ngưỡng sàng lọc trong [cấu hình](../configs/datasets/phase02.yaml), không tự ra quyết định theo điểm. Giữ riêng file tham chiếu. Nếu người duyệt xác nhận trùng, hợp nhất cả thành phần liên thông, ưu tiên giữ tập kín và loại các họ hàng khỏi train. Lập phiên bản mới với hash mới, giữ nguyên bản này.

## Quy trình và điều kiện nghiệm thu

1. **Data Collection và Data Provenance.** Đăng ký chủ nguồn, URL, commit, SHA-256, split gốc, quyền sử dụng và ID dòng. Cách ly bản không rõ quyền. Lưu ID cha cho mọi biến thể.
2. **Data Cleaning.** Trên bản dẫn xuất, kiểm encoding, rỗng, PII, lỗi ngôn ngữ, câu trả lời trá hình, mất phủ định và thay đổi con số. Giữ lý do loại để kiểm toán. Bảo toàn dấu tiếng Việt và khoảng trắng có nghĩa trong mã.
3. **Data Deduplication và Data Leakage Prevention.** So hash chuẩn hóa, fingerprint từ vựng và láng giềng đa ngôn ngữ trên tất cả nguồn kể cả MBPP. Hiệu chỉnh ngưỡng trên cặp do người duyệt gán nhãn độc lập. Gộp liên thông theo ý định, bản dịch, template và task_id. Xem thủ công cặp sát ngưỡng. Ưu tiên giữ test, loại họ hàng khỏi train, few-shot và index.
4. **Chia theo nhóm.** Tách marketing hoàn toàn trước tuyển mẫu, kiểm cả nội dung marketing ẩn trong general. Giữ OOD riêng khỏi train, validation, teacher, ví dụ và retrieval. Đóng băng test trước điều chỉnh. Tỷ lệ in-domain dự kiến 80/10/10 theo nhóm nếu đủ mẫu. Không chia lại benchmark upstream.
5. **Synthetic Data Generation và Teacher-Student Learning.** Chỉ dùng seed được cấp quyền ở train. Teacher tạo bản viết lại hoặc câu hỏi. Ghi model, phiên bản chỉ dẫn, nguồn, chi phí và quyết định người duyệt. Không đưa response gốc vào nhãn. Đối chiếu thủ công theo miền để hạn chế truyền lỗi teacher.
6. **Dataset Balancing và Dataset Versioning.** Theo dõi miền × vi/en × độ khó × hành động. Cân bằng train bằng lấy mẫu theo nhóm, công bố phân phối thật của test. Mỗi lần đổi quy tắc tạo revision mới với hash manifest, seed, tiêu chí loại và báo cáo trùng.

## Hợp đồng dữ liệu

| Loại | Đầu vào và đích | Điều kiện |
|---|---|---|
| Raw prompt → optimized | [Mô tả gốc](../data/schemas/raw_prompt.schema.json) → [nhãn có nguồn](../data/schemas/optimized_prompt.schema.json) | Khi phải hỏi, optimized_prompt là null và có câu hỏi cùng thông tin thiếu. Khi viết lại, không có câu hỏi. |
| SFT | [Ba lượt](../data/schemas/sft_dataset.schema.json), target rewrite hoặc clarify | parent_id truy về mẫu đã duyệt. Chỉ tính loss trên đích assistant. |
| DPO | [Prompt chung, hai completion](../data/schemas/preference_dataset.schema.json) | Chosen và rejected khác nhau, người duyệt nêu lý do. Không chọn theo độ dài. |
| RAG | [Tài liệu nguồn](../data/schemas/knowledge_document.schema.json), đoạn tham chiếu theo revision | Tách tri thức, chỉ thị và quyền retrieval. Không nạp test hoặc đáp án. |
| Evaluation và OOD | [Ca có group_id](../data/schemas/evaluation_dataset.schema.json) | Chỉ bộ chấm thấy tiêu chí, reference và relevance labels. Marketing chỉ ở ood. |
| Kết quả | [Một lần chạy](../data/schemas/experiment_result.schema.json) | Chỉ ghi khi có phép đo, dùng null cho đại lượng không áp dụng. |

### Minh họa cấu trúc trong tài liệu, không phải mẫu huấn luyện

```json
{
  "messages": [
    {"role": "system", "content": "Prompt optimization instructions"},
    {"role": "user", "content": "Original prompt and retrieved context"},
    {"role": "assistant", "content": "Optimized prompt"}
  ]
}
```

Tương lai render bằng chat template đúng revision. Nếu target là clarify, lượt cuối chỉ chứa câu hỏi cần thiết. Chỉ serialize context có thể lấy tại inference, có giới hạn và dấu phân cách. Không gửi nhãn user_intent do người chấm gán, điểm chất lượng, câu trả lời hay thông tin teacher cho model. Chuẩn hóa ngày theo RFC 3339 và kiểm format khi bật validator.

**Nghiệm thu.** Toàn bộ bản xuất hợp schema, nguồn được duyệt, không có nhóm trùng đã biết xuyên split, công khai số lượng bị loại và tỷ lệ từng ô. Schema không tự phát hiện rò rỉ hay kiểm chứng quyền. Xem [Self-Instruct và JSON Schema](19_references.md).
