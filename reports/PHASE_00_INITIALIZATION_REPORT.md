# Báo cáo khởi tạo DomainPrompt · Phase 0

Ngày 18/12/2026 (UTC+7) · `D:\qwenforprompting` · [README](../README.md) · [Tiến độ](../planning/PROGRESS.md)

## 1. Tóm tắt điều hành

Đã thiết lập không gian nghiên cứu cục bộ, tải đủ bốn nguồn bắt buộc và cả OpenOrca-Viet, lưu tài liệu chọn lọc từ bảy nguồn cùng metadata của ba model. Mục tiêu là tối ưu prompt hoặc hỏi làm rõ. Hiệu quả của Qwen 1,5B vẫn là giả thuyết. Chưa có số đo chất lượng, độ trễ thực nghiệm hay kết quả huấn luyện.

**Dừng ở Phase 0.** Đủ tài sản để bắt đầu kiểm tra môi trường khi có yêu cầu. Chưa xác nhận runtime GPU và chưa cấp quyền dùng mọi nguồn cho huấn luyện.

## 2. Cấu trúc workspace

Thư mục ban đầu trống, chưa có Git. Dùng trực tiếp thư mục gốc, không lồng thêm DomainPrompt. Có **171 thư mục dự án** dưới gốc, gồm đủ 137 đường dẫn theo yêu cầu và 34 thư mục con cho snapshot, metadata và tài liệu nguồn. Không tính thư mục gốc, .git, .tools, .venv hay nội dung của chúng. Đối chiếu đủ 67 tệp nêu trong sơ đồ gốc, giữ 100 tệp .gitkeep cho các vị trí cần hiện diện trong Git.

Git ở nhánh main, chưa có commit, chưa stage, chưa tạo remote hoặc push. Kiểm tra quy tắc bỏ qua với raw, adapter, index, log, credentials, cache và kết quả. Metadata, schema, cấu hình, tài liệu và placeholder vẫn hiện trong danh sách có thể theo dõi.

## 3. Tài liệu và kiểm tra

**68 tệp Markdown do dự án soạn**, kể cả báo cáo này. Không tính card, bản quyền và tài liệu tải từ bên ngoài.

| Khu vực | Số tệp Markdown | Nội dung |
|---|---:|---|
| Gốc | 5 | README, AGENTS, CONTRIBUTING, CHANGELOG, ROADMAP |
| docs | 22 | 20 chương, sơ đồ ngoại tuyến và quyết định kiến trúc |
| planning | 19 | 9 hồ sơ quản lý và 10 phase |
| data, knowledge_base, models | 8 | 5 tài liệu dữ liệu, 2 tài liệu nguồn và 1 hồ sơ model |
| experiments, evaluation | 5 | Nhật ký, phiếu run, rubric và hướng dẫn |
| Các thư mục còn lại | 9 | Hướng dẫn cấu hình, môi trường, thư mục phát triển và báo cáo |

Đã kiểm đường dẫn tương đối của tài liệu dự án và 64 URL web duy nhất bằng HTTP GET có theo chuyển hướng, nhận HTTP 200 tại thời điểm kiểm tra. HTTP 200 chỉ xác nhận truy cập. Không kiểm toàn bộ liên kết bên trong tài liệu upstream đã tải chọn lọc. Có hai sơ đồ Mermaid dạng nguồn, chưa render bằng giao diện đồ họa.

Bảy JSON Schema qua kiểm tra meta-schema Draft 2020-12 bằng check-jsonschema 0.40.0. Đã kiểm cú pháp JSON và đọc cấu trúc YAML, kiểm các giá trị thiết kế chính. Chưa kiểm trên ví dụ huấn luyện hoặc framework thật. Không phát hiện thông tin xác thực trong tệp dự án có thể đưa vào Git qua kiểm tra mẫu chuỗi và .env.example. Hai kết quả khớp một phần chuỗi trong metadata E5 thuộc tên dataset kinopoisk. Raw chưa qua đánh giá PII từng dòng.

## 4. Kiểm kê dataset

| Dataset | Trạng thái tải | Byte dữ liệu | Hàng xác minh | Nhóm |
|---|---|---:|---|---|
| Prompt Refinement | DOWNLOADED | 2.603.017 | 1.561 | A, cặp viết lại cần duyệt |
| Vietnamese Alpaca | DOWNLOADED | 26.279.260 | 50.006 | B, seed C có điều kiện |
| Python Code Instructions | DOWNLOADED | 11.357.076 | 18.612 | B, seed C có điều kiện |
| Google MBPP | DOWNLOADED | 351.491 | full 974, sanitized 427 | D, benchmark |
| OpenOrca-Viet | DOWNLOADED | 293.117.579 | 121.178 | B, seed C có điều kiện |

Tổng **333.708.423 byte** trong 12 tệp dữ liệu, thêm 17.064 byte trong 5 card. Đã kiểm dung lượng OpenOrca-Viet trước khi tải. Không gộp số ca MBPP giữa hai cấu hình. Card Prompt Refinement ghi 4.349, còn CSV qua DuckDB, Import-Csv và Hub Viewer đều cho 1.561. Dùng số kiểm tại revision đã ghi. Chỉ đọc cấu trúc, số hàng và hash, không đổi nội dung, không sinh hay chia dữ liệu.

Xem [danh mục, split và metadata](../data/DATASET_REGISTRY.md), [biên bản tải](../data/DOWNLOAD_REPORT.md) và [SHA-256](../data/metadata/SHA256SUMS).

## 5. Kho kiến thức và tài sản model

| Nguồn loại E | Tài liệu | Tệp bổ trợ | Trạng thái so với toàn kho |
|---|---:|---:|---|
| OWASP Cheat Sheet Series | 12 | 2 | PARTIAL |
| OWASP ASVS | 27 | 2 | PARTIAL |
| Prompt Engineering Guide | 25 | 3 | PARTIAL |
| System Design Primer | 1 | 1 | PARTIAL |
| Hugging Face Course | 38 | 2 | PARTIAL |
| scikit-learn | 6 | 3 | PARTIAL |
| PyTorch | 8 | 4 | PARTIAL |

Tổng **117 tài liệu và 17 tệp bổ trợ**, đủ 134/134 tệp được chọn. Đối chiếu Git blob ở commit gốc và lưu [checksum](../knowledge_base/metadata/SHA256SUMS). [Registry](../knowledge_base/SOURCE_REGISTRY.md) phân biệt tài liệu, license và tệp ghi công. Chưa chunk, tạo embedding hay khởi tạo ChromaDB.

[Qwen, E5-small và BGE-M3](../models/README.md) có tổng 20 tệp từ Hub ngoài các phản hồi API, gồm card, cấu hình, metadata tokenizer, pooling và license nếu có. Chỉ giữ metadata, không tải trọng số hoặc tài sản tokenizer đầy đủ. Tổng cộng cả dữ liệu, tri thức và model có 171 tệp tải theo manifest. Kiểm tra lại toàn bộ SHA-256 cục bộ, đồng thời đã so SHA-256 LFS hoặc Git blob với upstream.

## 6. Dung lượng tại thời điểm chốt

| Phạm vi | Byte |
|---|---:|
| Dữ liệu gốc và 5 card | 333.725.487 |
| Tài liệu RAG và tệp bổ trợ | 1.888.362 |
| Card và cấu hình model tải về | 542.548 |
| Tổng tệp nguồn trong ba manifest | 336.156.397 |
| Tất cả tệp dự án, gồm các dòng trên | 337.530.368 |
| CPython cục bộ trong .tools | 72.133.754 |
| Môi trường .venv | 122.328 |
| Kho .git | 26.291 |
| **Tổng kích thước logic tại gốc** | **409.812.810** |
| **Dung lượng chiếm trên đĩa theo du** | **419.081.216** |

Đo tổng độ dài tệp bằng PowerShell với tệp ẩn, không đi theo junction bên trong .tools. Đối chiếu bằng GNU du 8.32 đi kèm Git, chế độ `-P -sb` và `-P -s -B1`. Dòng cuối là số block quy ra byte do du báo, phụ thuộc cách hệ thống tệp hạch toán. Không cộng cache của công cụ và metadata tạm bên ngoài workspace. Các dòng tổng đã bao gồm thành phần tương ứng.

## 7. Môi trường

ASUS V16 V3607VH, Windows 11 Home Single Language x64 build 26200, Intel Core 5 210H, RAM hệ thống báo 16.763.867.136 byte. RTX 5050 Laptop GPU, 8.151 MiB, compute capability 12.0, driver 621.47, WDDM. CUDA UMD 13.5 theo nvidia-smi. Không thấy nvcc trong PATH. Chưa xác minh CUDA Toolkit, WSL2 hoặc khả năng hoạt động của kernel ML.

PowerShell 5.1, Git 2.52.0.windows.1, curl 8.18.0, uv 0.11.21. Python mặc định 3.13 được giữ nguyên. Đã xác nhận .venv chạy CPython 3.11.15 cục bộ. DuckDB CLI 2.0.1 và check-jsonschema dùng qua uvx tách khỏi .venv.

## 8. Chuẩn bị dependency

Sáu [manifest](../requirements/README.md), pyproject.toml và bảy YAML khai báo. PyTorch 2.8.0+cu128 và BitsAndBytes 0.48.2 là ứng viên dựa trên [bảng phần cứng](../docs/13_hardware_optimization.md). Chưa giải toàn bộ dependency, khóa transitive, cài ML stack hoặc thử runtime. Không có package ML trong .venv, không cài package toàn hệ thống.

## 9. Quyền sử dụng

Prompt Refinement khai báo MIT, MBPP CC BY 4.0, OpenOrca-Viet Apache-2.0. **LICENSE_REVIEW_REQUIRED** cho vi-alpaca và Python Code Instructions vì không thấy license ở commit hiện tại. Loại hai nguồn này khỏi huấn luyện, tạo nhãn và phân phối đến khi xác minh. Xem [sổ quyền](../data/DATA_LICENSES.md).

Giữ bản gốc các tệp LICENSE, COPYING, NOTICE, CITATION và ghi công có sẵn trong phạm vi nguồn đã chọn. Qwen có Apache-2.0 và tệp LICENSE. Hai encoder khai báo MIT trên card, không có tệp license riêng ở commit đã chọn. Rà thêm điều kiện nội dung bên thứ ba trước khi dùng lại. Không tự gán license cho dự án.

## 10. Đã hoàn tất

DP-001–006 gồm cây dự án, bảo vệ Git, kiểm kê môi trường, dataset, tài liệu và metadata model, thiết kế nghiên cứu cùng báo cáo. [Bảng công việc](../planning/TASKS.md) tách phạm vi này khỏi 24 task tiếp theo và 8 task nâng cao. Không viết mã nguồn, script tùy chỉnh hay notebook. Không chạy mã tải về, inference hoặc training. Các tệp thư viện Python của runtime cục bộ và hook mẫu do Git tạo nằm ngoài mã dự án. Không có tệp người dùng trước đó bị thay đổi.

## 11. Lỗi và cách xử lý

Không có nguồn yêu cầu nào FAILED. Lệnh `py -3.11 --version` qua đường dẫn Windows Store báo “The system cannot find the file specified”. Đã xử lý bằng Python 3.11.15 cục bộ do uv quản lý. Chưa sửa launcher hệ thống. Sai lệch số hàng và khoảng trống license được giữ trong registry, không coi là lỗi truyền tệp.

## 12. Chưa thực hiện

DP-007–030 thuộc Phase 1–9, trạng thái TODO. DP-031–038 DEFERRED gồm nhiều adapter, DPO, routing, hybrid search, reranking, feedback, distillation và production. Chưa có benchmark, dashboard, API, Docker service hoặc dữ liệu dẫn xuất. Xem [kế hoạch 8 tuần](../ROADMAP.md).

## 13. Rủi ro chính

Tương thích kernel và OOM trên 8 GB, nguồn chưa rõ quyền, nhãn LLM có thể thay đổi ý định, rò ngữ nghĩa giữa tập, prompt injection, thiên lệch ngôn ngữ và người chấm. Marketing được chọn làm miền OOD riêng. Các ngưỡng thống kê và ngân sách chỉ là đề xuất. Chi tiết ở [sổ rủi ro](../planning/RISK_REGISTER.md).

## 14. Khuyến nghị tiếp theo

Khi người dùng yêu cầu Phase 1, bắt đầu **DP-007** theo [hướng dẫn](../docs/17_setup_guide.md). Kiểm wheel cu128, runtime, sm_120 và phép toán CUDA nhỏ trước khi tải model ở DP-008. Ghi phiên bản, lỗi và số đo thật. Chỉ thử WSL2 khi có lý do kỹ thuật và môi trường riêng.

## 15. Checklist sẵn sàng cho Phase 1

- [x] Có môi trường Python 3.11 biệt lập và thông tin máy.
- [x] Có revision, checksum, giới hạn quyền, baseline đề xuất và [phiếu thí nghiệm](../experiments/EXPERIMENT_TEMPLATE.md).
- [x] Có [tiêu chí nghiệm thu](../planning/ACCEPTANCE_CRITERIA.md) và quy tắc bảo vệ test.
- [ ] Có yêu cầu rõ ràng để bắt đầu [Phase 1](../planning/phases/phase_01_baseline.md).
- [ ] Kiểm lại dung lượng khả dụng, giải dependency, kiểm kernel và lưu log runtime trong DP-007.
- [ ] Xác minh trọng số và tokenizer đúng revision ở DP-008 trước E00.

Không chuyển phase tự động.
