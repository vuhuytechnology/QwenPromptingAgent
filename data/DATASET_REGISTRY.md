# Danh mục dataset

**22/12/2026 · e02-long-v1.** [Bản chia](splits/e02-long-v1/manifest.json) từ long-v2-qa1-applied. Chủ dự án yêu cầu huấn luyện nội bộ. SFT dùng 23.742 mẫu train, theo dõi loss trên 2.968 mẫu validation, giữ kín 2.968 mẫu test. [Hồ sơ chia tập và giới hạn](../reports/PHASE_04_E02_START.md). Các quyết định khác giữ nguyên.

Ngày tải 2026-12-18. Trạng thái bên dưới phản ánh bản sao tại máy. Mỗi tên nguồn dẫn tới trang gốc, liên kết metadata chứa revision đầy đủ, đường dẫn, mục đích, cột, số byte và SHA-256 từng tệp.

| Repository | Nhóm | Định dạng · ngôn ngữ | Dữ liệu (byte) | Split upstream và số hàng | Trạng thái | Hồ sơ |
|---|---|---|---:|---|---|---|
| [Kamran-56/prompt-refinement-dataset](https://huggingface.co/datasets/Kamran-56/prompt-refinement-dataset) | A | CSV · en | 2.603.017 | default · train 1561 | DOWNLOADED | [eee6f97d](metadata/prompt_refinement.json) |
| [bkai-foundation-models/vi-alpaca](https://huggingface.co/datasets/bkai-foundation-models/vi-alpaca) | B → C | Parquet · vi | 26.279.260 | default · train 50006 | DOWNLOADED | [77fd8f94](metadata/vietnamese_alpaca.json) |
| [iamtarun/python_code_instructions_18k_alpaca](https://huggingface.co/datasets/iamtarun/python_code_instructions_18k_alpaca) | B → C | Parquet · en, Python | 11.357.076 | default · train 18612 | DOWNLOADED | [7cae181e](metadata/python_instructions.json) |
| [google-research-datasets/mbpp](https://huggingface.co/datasets/google-research-datasets/mbpp) | D | Parquet · en, Python | 351.491 | full · train 374, validation 90, test 500, prompt 10 / sanitized · train 120, validation 43, test 257, prompt 7 | DOWNLOADED | [4bb6404f](metadata/mbpp.json) |
| [vilm/OpenOrca-Viet](https://huggingface.co/datasets/vilm/OpenOrca-Viet) | B → C | JSONL · vi | 293.117.579 | default · train 121178 | DOWNLOADED | [91f1597f](metadata/openorca_vi.json) |

## Bộ ứng viên p2-rc1 · 20/12/2026

[Manifest](metadata/p2-rc1/manifest.json) · [phân bố](metadata/p2-rc1/distribution.csv) · [kiểm quyền](DATA_LICENSES.md) · [cách kiểm lại](../reports/PHASE_02_DATASET_REPORT.md). Bản soạn nội bộ gồm 44 nhóm × 2 ngôn ngữ. Không lấy mẫu từ năm nguồn upstream. Tệp cục bộ chưa duyệt chỉ được giữ ngoài Git. `configs/datasets/sources.yaml` mô tả kho upstream, `configs/datasets/phase02.yaml` mô tả riêng bản ứng viên. Không có bản split nào được duyệt để huấn luyện.

## Vai trò và điều kiện

- **A** là cặp tối ưu trực tiếp, cần kiểm ý định trước khi duyệt.
- **B** là instruction–response. **C** là vai trò seed có thể có sau rà quyền, chỉ lấy yêu cầu để tạo nhãn mới ở giai đoạn sau. Chưa chuyển đổi nguồn B nào.
- **D** dành riêng cho đánh giá. MBPP full 974 và sanitized 427 hàng, không cộng thành số nhiệm vụ duy nhất.
- **E** là [tài liệu truy xuất](../knowledge_base/SOURCE_REGISTRY.md). Không trộn đoạn tài liệu với nhãn assistant.

| Nguồn | Cột gốc | Dùng cho | Điểm cần kiểm |
|---|---|---|---|
| Prompt Refinement | default · input, output | Đánh giá cặp prompt gốc và prompt viết lại trước SFT. | Card ghi 4.349, thực đếm 1.561. Có thể thêm persona, điều kiện hoặc mục tiêu không có trong input. |
| Vietnamese Alpaca | default · instruction, input, output | Ứng viên seed tiếng Việt từ instruction và input. | Nhãn do GPT tạo có thể lỗi giọng điệu, lặp ý hoặc thiên lệch. |
| Python Code Instructions | default · instruction, input, output, prompt | Tìm yêu cầu kỹ thuật phần mềm khi được phép. | Cột prompt có thể chứa đáp án. Kiểm nhiễm MBPP và nguồn mã kế thừa. |
| Google MBPP | full · task_id, text, code, test_list, test_setup_code, challenge_test_list / sanitized · source_file, task_id, prompt, code, test_imports, test_list | Benchmark downstream Python, chỉ dùng test đã chọn trước. | full và sanitized có thể trùng task_id, test coverage hữu hạn. Mã và test không đáng tin. |
| OpenOrca-Viet | default · instruction, input, output | Seed bổ sung cho độ phủ tiếng Việt sau rà soát. | Bản dịch vi-FLAN có thể lệch nghĩa. Nhãn từ nhiều teacher và nhiều nguồn. |

Ngôn ngữ theo mô tả nguồn, chưa xác minh từng bản ghi. Hai nguồn chưa rõ license có trạng thái quyền [LICENSE_REVIEW_REQUIRED](DATA_LICENSES.md). Tên split train của nguồn không đồng nghĩa với quyền dùng trong SFT.
