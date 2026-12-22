# Sổ rà soát quyền sử dụng

Kiểm tra ngày 2026-12-18 dựa trên README nguyên bản, trường cardData và danh sách tệp đã lưu tại [metadata](metadata/hub/). Không nguồn nào trong năm kho có tệp LICENSE riêng ở revision này. Lưu nguyên card cùng bản tải. Đây là kiểm kê bằng chứng ban đầu, chưa phê duyệt phân phối hoặc huấn luyện.

| Nguồn | Khai báo | Điều kiện cần rà soát trước khi dùng |
|---|---|---|
| [Prompt Refinement](https://huggingface.co/datasets/Kamran-56/prompt-refinement-dataset/blob/eee6f97d95befce812ff0ef646981f8340c6f891/README.md) | MIT | Giữ thông báo bản quyền và MIT nếu sử dụng lại. Rà quyền nội dung và sai lệch card. |
| [Vietnamese Alpaca](https://huggingface.co/datasets/bkai-foundation-models/vi-alpaca/blob/77fd8f9466d6354ea4ce48a7bd722cee1bf6f5c5/README.md) | LICENSE_REVIEW_REQUIRED | Không thấy license trên card, API và danh sách tệp. Cần xác nhận quyền từ chủ nguồn và điều khoản teacher trước khi dùng. |
| [Python Code Instructions](https://huggingface.co/datasets/iamtarun/python_code_instructions_18k_alpaca/blob/7cae181e29701a8663a07a3ea43c8e105b663ba1/README.md) | LICENSE_REVIEW_REQUIRED | Không thấy license. Rà quyền iamtarun và sahil2801/code_instructions_120k, không suy diễn quyền từ tên Alpaca. |
| [Google MBPP](https://huggingface.co/datasets/google-research-datasets/mbpp/blob/4bb6404fdc6cacfda99d4ac4205087b89d32030c/README.md) | CC-BY-4.0 | Ghi công, dẫn license, đánh dấu thay đổi. Giữ mọi split ngoài SFT, few-shot và RAG. |
| [OpenOrca-Viet](https://huggingface.co/datasets/vilm/OpenOrca-Viet/blob/91f1597f80c59f42ac868fb03dec9518c3008c3f/README.md) | Apache-2.0 | Giữ license, thông báo và ghi thay đổi. Rà riêng quyền vi-FLAN và điều kiện đầu ra teacher. |

Đối chiếu [MIT](https://opensource.org/license/mit), [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/) và [Apache-2.0](https://www.apache.org/licenses/LICENSE-2.0). Ghi người duyệt, bằng chứng, phiên bản, mục đích và phạm vi phân phối trước khi bật cờ sử dụng. Nếu chưa đủ bằng chứng, cách ly khỏi SFT, sinh nhãn và bản phát hành. Kiểm tra riêng PII, quyền của nội dung bên thứ ba và sự phù hợp của output teacher. Không kế thừa license của một nguồn tương tự.

Việc tải công khai và đối chiếu checksum chỉ xác nhận tính sẵn có và toàn vẹn. Xem [quy trình an toàn](../docs/16_ethics_and_safety.md) và [quyền của tài liệu RAG](../knowledge_base/SOURCE_REGISTRY.md).

## Quyết định tuyển mẫu ngày 20/12/2026

[Manifest p2-rc1](metadata/p2-rc1/manifest.json) ghi từng revision, số hàng và lý do cách ly. Đối chiếu card đã ghim ở trên và các khai báo công khai của [Prompt Refinement](https://huggingface.co/datasets/Kamran-56/prompt-refinement-dataset), [MBPP](https://huggingface.co/datasets/google-research-datasets/mbpp) và [OpenOrca-Viet](https://huggingface.co/datasets/vilm/OpenOrca-Viet). Cả năm cờ huấn luyện vẫn tắt. Người duyệt độc lập chưa được ghi nhận.

- Prompt Refinement mô tả đầu vào từ một kho chấm prompt chưa định danh rõ và đầu ra sinh bằng Llama 3.1 qua Groq. Chỉ kiểm toán đầu vào cục bộ, không lấy mẫu hay nhãn. Chờ xác minh nguồn gốc, quyền nội dung và sai lệch số lượng.
- Vietnamese Alpaca và Python Code Instructions chỉ được đối chiếu byte và metadata. OpenOrca-Viet chờ xác minh vi-FLAN và điều kiện đầu ra teacher. Không đưa ba kho này vào bộ dò ngữ nghĩa.
- [MBPP của Google Research](https://huggingface.co/datasets/google-research-datasets/mbpp/tree/4bb6404fdc6cacfda99d4ac4205087b89d32030c) giữ nguyên split và nội dung. Chỉ đối chiếu task_id và câu hỏi cục bộ, xuất thống kê và mã nghi trùng. Không dùng mã lời giải hoặc bộ test.
- DomainPrompt/local-bilingual-drafts do OpenAI Codex soạn cho lần rà này theo [hướng dẫn](../docs/08_dataset_strategy.md). Không gọi thêm API teacher. Không có số liệu chi phí phiên. `LicenseRef-InternalReviewOnly` ghi phạm vi nội bộ đang xét. Chưa cấp phép huấn luyện, phân phối hoặc đánh giá. Chờ duyệt PII, phạm vi và nguồn trên từng nhóm. Cần tách riêng tác giả và người duyệt.
