# Danh mục nguồn kiến thức

Chụp ngày **2026-12-18** theo giờ Bangkok. Mỗi dòng có trạng thái **PARTIAL** vì chọn lọc tài liệu trong repository. Tất cả tệp trong phạm vi đã chọn đều **DOWNLOADED**. Revision cố định bên dưới là commit GitHub, có thể khác bản stable hiển thị trên web.

| Nguồn và miền | Giấy phép | Revision | Định dạng × tài liệu | Mục đích | Đường dẫn từ gốc | Trạng thái |
|---|---|---|---|---|---|---|
| [OWASP Cheat Sheet Series](https://github.com/OWASP/CheatSheetSeries) · Cybersecurity | CC BY-SA 4.0 | `6cd86047a32bb846a14979906475462cecd7cb7e` | MD × 12 | Bảo vệ log, xác thực, kiểm tra input và chống prompt injection | `knowledge_base/raw/cybersecurity/owasp_cheatsheets/` | PARTIAL |
| [OWASP ASVS](https://github.com/OWASP/ASVS) · Cybersecurity | CC BY-SA 4.0 | `55c2dab2cbfc9b80c8e838c114febf3b9dea733d` | MD × 27 | Ràng buộc kiểm chứng được theo mã yêu cầu ASVS | `knowledge_base/raw/cybersecurity/owasp_asvs/` | PARTIAL |
| [Prompt Engineering Guide](https://github.com/dair-ai/Prompt-Engineering-Guide) · Prompt Engineering | MIT | `57673726396dd94acb23bdb1e67f27c78ee85a8e` | MDX × 25 | Tra cứu nguyên tắc và biến thể prompting | `knowledge_base/raw/prompt_engineering/dair/` | PARTIAL |
| [System Design Primer](https://github.com/donnemartin/system-design-primer) · Software Engineering | CC BY 4.0 | `ae9bbd7b02d90b9866215de185217d33f39ab733` | MD × 1 | Phân biệt throughput, latency, availability và trade-off | `knowledge_base/raw/software_engineering/system-design-primer/` | PARTIAL |
| [Hugging Face Course](https://github.com/huggingface/course) · Machine Learning | Apache-2.0 | `8b893f0ede6c781045692a7f892f25a0c92b4805` | MDX × 38 | Đối chiếu thuật ngữ tokenization và kiến trúc Transformer Việt–Anh | `knowledge_base/raw/machine_learning/course/` | PARTIAL |
| [scikit-learn](https://github.com/scikit-learn/scikit-learn) · Machine Learning | BSD-3-Clause | `e7c796bbf0d8111fe0d21c821e8124dad3aff606` | RST × 6 | Cảnh báo leakage, preprocessing và chọn metric | `knowledge_base/raw/machine_learning/scikit-learn/` | PARTIAL |
| [PyTorch](https://github.com/pytorch/pytorch) · Machine Learning | BSD-3-Clause và NOTICE | `edb2853e67e495475385e25f9136ced52ea74f44` | MD × 8 | Tra cứu giới hạn CUDA, AMP và tái lập | `knowledge_base/raw/machine_learning/pytorch/` | PARTIAL |

## Phạm vi và ghi công

- **OWASP Cheat Sheet Series**. 12 cheat sheet phòng thủ, gồm secure AI và supply chain. Kèm `LICENSE.md`, `README.md`.
- **OWASP ASVS**. Toàn bộ Markdown tại 5.0/en, gồm trang tác giả và phụ lục. Kèm `LICENSE.md`, `README.md`.
- **Prompt Engineering Guide**. Introduction và Techniques tiếng Anh. Kèm `CITATION.cff`, `LICENSE.md`, `README.md`.
- **System Design Primer**. README tiếng Anh của Donne Martin. Kèm `LICENSE.txt`.
- **Hugging Face Course**. Chương 1–2 tiếng Việt và tiếng Anh. Kèm `LICENSE`, `README.md`.
- **scikit-learn**. Common pitfalls, compose, cross-validation, model evaluation, pipeline, preprocessing. Kèm `CITATION.cff`, `COPYING`, `README.rst`.
- **PyTorch**. Accelerator, AMP, CUDA, optim và 4 ghi chú về số học, CUDA, serialization, randomness. Kèm `CITATION.cff`, `LICENSE`, `NOTICE`, `README.md`.

117 tệp nội dung và 17 tệp bổ trợ. Một tài liệu là một tệp nguồn, kể cả phụ lục, chưa đánh giá mức liên quan. README của Primer chính là tài liệu. README giới thiệu của sáu nguồn kia thuộc nhóm bổ trợ. Tổng 1.888.362 byte. Không tải ảnh, site, ví dụ thực thi hoặc mã repository. MDX và RST được giữ dạng văn bản, không build. Liên kết tương đối đến tệp ngoài phạm vi có thể thiếu.

[Danh sách tệp](metadata/inventory.tsv) ghi URL cố định, Git blob và số byte. [SHA-256](metadata/SHA256SUMS) dùng đường dẫn từ gốc. Tra cứu thêm [scikit-learn stable](https://scikit-learn.org/stable/) và [PyTorch docs](https://pytorch.org/docs/). Xác nhận đúng phiên bản trước khi trích dẫn hướng dẫn cài đặt.

Khi chia sẻ lại, giữ ghi công, đường dẫn, giấy phép và thông báo thay đổi. Xem điều kiện [CC BY](https://creativecommons.org/licenses/by/4.0/) và [CC BY-SA](https://creativecommons.org/licenses/by-sa/4.0/) cho bản phái sinh, giữ các thông báo MIT, Apache và BSD đi kèm. Rà soát riêng tài sản bên thứ ba, tách nghĩa vụ từng nguồn trước khi xuất corpus.
