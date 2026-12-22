# DomainPrompt · Mở rộng dữ liệu song ngữ dp25-v1

Ngày 21/12/2026 · DP-010–012 · Bản nội bộ chờ duyệt, tách riêng p2-rc1 và pilot E01.

## Mở dữ liệu trên máy dự án

- [Excel](../data/processed/dp25-v1-review.xlsx) có 4 trang miền, mỗi trang 2.500 hàng. Mỗi hàng có cả hai ngôn ngữ. Lọc cột B theo “1 · Xem trước”, đọc đầu vào và đề xuất ở E–H, ghi quyết định riêng cho VI và EN ở I–J. Ghi lỗi và mã người rà ở K–L.
- [Gói ZIP](../data/processed/dp25-v1.zip) chứa dữ liệu, truy vết, kết quả kiểm tra, giấy phép và [manifest](../data/metadata/dp25-v1/manifest.json). Excel nằm riêng để giữ quyết định khi rà.
- Thư mục `data/processed/dp25-v1/<domain>/<vi hoặc en>/` có `optimized.jsonl` theo schema dự án và `qwen_preview.jsonl` chứa bản xem trước ba lượt system, user, assistant. Hai tệp mô tả cùng mẫu. Không cộng gấp đôi.
- [Prompt cho agent bổ sung](../planning/AGENT_DATA_PROMPT.md). Tệp .jsonl hoàn tất ở `data/interim/partner_inbox/v1/` được kiểm riêng. Tệp .part còn đang ghi. Chưa gộp dữ liệu gửi vào.

## Số lượng đo được

| Miền | VI | EN | Cặp xem trước | Cặp gần chủ đề khác | Cặp gần pilot |
|---|---:|---:|---:|---:|---:|
| general | 2.500 | 2.500 | 1.892 | 602 | 6 |
| cybersecurity | 2.500 | 2.500 | 1.055 | 1.386 | 59 |
| software_engineering | 2.500 | 2.500 | 769 | 1.698 | 33 |
| machine_learning | 2.500 | 2.500 | 945 | 1.531 | 24 |
| **Tổng** | **10.000** | **10.000** | **4.661** | **5.217** | **122** |

Tôi chọn thử tỷ lệ 70% rewrite và 30% clarify, tương ứng 1.750 và 750 mẫu mỗi miền cho mỗi ngôn ngữ. Có 1.000 chủ đề, mỗi chủ đề sinh 10 ý định theo khung, mỗi ý định có một cặp VI–EN. Có 76 khung viết lại và 32 khung hỏi. Hai mươi nghìn dòng có mức độ độc lập thấp. Độ khó được gán theo khung. Trường user_intent hiện lặp đề xuất hoặc yêu cầu gốc. Chỉ dùng nội dung messages khi rà định dạng hội thoại.

## Nguồn và cách tạo

Không lấy câu trả lời hay nhãn từ năm kho cũ. Không mở test, OOD hoặc MBPP. Không đưa marketing vào dữ liệu. Dùng Python để đọc tệp dưới dạng văn bản, không thực thi nội dung tải về. [Khóa nguồn](../configs/datasets/dp25_sources.json) giữ URL tệp gốc, revision, SHA-256 và điều khoản. Mỗi nguồn sau cung cấp 160 mục, tạo 3.200 dòng có dùng dữ kiện công khai.

| Nguồn | Phần dùng | Điều khoản ghi nhận |
|---|---|---|
| Natural Earth | Tên địa danh, tọa độ làm tròn 2 chữ số khi cần. Truy theo NE_ID | [Public domain](https://www.naturalearthdata.com/about/terms-of-use/) |
| NIST OSCAL | Mã và tên kiểm soát, giới hạn ở quản trị và phòng thủ. Truy theo ID | [CC0](https://github.com/usnistgov/oscal-content/blob/f0de6d8d8c059d374f15e0ae07508d82e370fc1d/LICENSE.md) |
| CPython | Tên mô-đun từ danh mục thư viện chuẩn | [PSF](https://github.com/python/cpython/blob/2340a037f7450e70fccfe411e6531afb4d57a312/LICENSE) |
| scikit-learn | Định danh API theo danh mục tài liệu | [BSD 3-Clause](https://github.com/scikit-learn/scikit-learn/blob/e7c796bbf0d8111fe0d21c821e8124dad3aff606/COPYING) |

[360 chủ đề tự soạn](../configs/datasets/dp25_topics.tsv) đóng góp 7.200 dòng còn lại, truy theo số dòng từ 1. Toàn bộ yêu cầu và nhãn là dữ liệu tổng hợp do AI soạn, gồm cả phần dựa trên siêu dữ liệu công khai. Giấy phép nguồn chỉ mô tả tài liệu tham chiếu. Số liệu minh họa là giả định. Cần rà cách ghép chủ đề, cách dịch, dữ kiện, điều kiện phủ định, tên API và phạm vi sử dụng. Chưa có xác nhận độc lập của con người.

## Kiểm tra và giới hạn

- Xác nhận 20.000 dòng đạt schema optimized_prompt. Không lặp đầu vào hay đích sau chuẩn hóa Unicode, chữ hoa thường và dấu câu. Kiểm chuỗi số, từ phủ định với rewrite và một câu hỏi với clarify. Bộ lọc PII và marketing dựa trên biểu thức chính quy có thể bỏ sót. Chưa chứng minh tương đương nghĩa.
- Tokenizer Qwen2.5-1.5B-Instruct và chat template khớp SHA đã khóa. System của E00. Đầu vào tối đa 118 token, đích kể cả kết thúc tối đa 67, cả hội thoại tối đa 182. Các cực đại theo từng cột có thể khác hàng. Chưa bao phủ prompt dài. Không chạy suy luận hay huấn luyện Qwen.
- E5 multilingual small chạy FP32 trên RTX 5050 Laptop. Tiền tố query, trung bình các token có attention, chuẩn hóa L2. So cosine từng đầu vào với các chủ đề khác ở cả hai ngôn ngữ, loại cùng family_id. So riêng với 8 đầu vào development E00 và 16 pilot E01. Không lưu vector hay index. Không có đầu vào trùng văn bản với 24 ca. Không có kết luận cho tập kín.
- 19.998/20.000 dòng có hàng xóm khác chủ đề đạt ít nhất 0,90. Trong 19.989 trường hợp, hàng xóm gần nhất dùng cùng khung. Có 8.254 dòng đạt ít nhất 0,97. Ngưỡng 0,97 dùng để sắp thứ tự rà trong đợt này, chưa hiệu chuẩn để kết luận trùng. Excel ưu tiên cảnh báo gần pilot nếu một trong hai ngôn ngữ đạt 0,90 với pilot. Kế đến là cảnh báo khác chủ đề nếu một trong hai đạt 0,97. Những cặp còn lại được xem trước, vẫn cần duyệt.
- Không chia ngẫu nhiên theo dòng. Giữ họ chủ đề, cặp dịch và các khung liên quan cùng phía. Nên dùng bộ đánh giá độc lập do người khác viết và xử lý các cảnh báo trước khi duyệt huấn luyện. Bổ sung tình huống tự nhiên từ agent khác để thay dần các khung lặp. Không tự gộp dữ liệu agent gửi.
- Manifest đặt cả hai quyền huấn luyện và đánh giá về false. Chưa có bản phát hành SFT. Việc chấm Excel ghi nhận quyết định từng nhãn, chưa thay đổi manifest. Không suy ra mức cải thiện của model từ thống kê dữ liệu.

## Tái lập và đối chiếu

Dùng Python 3.11 của .venv-phase02, thư mục làm việc là gốc dự án. Bản gốc nguồn trong `data/external/dp25-v1/`. Khi khôi phục trên máy mới, lấy đúng URL nguồn và license_file từ khóa nguồn, lưu theo file và đối chiếu sha256. Dùng model và tokenizer cục bộ đúng revision trong manifest. Chỉ dựng tại đích trống. Không ghi đè bản hiện có hay quyết định rà.

```powershell
$env:PYTHONPATH='src'
$env:PYTHONUTF8='1'
$env:HF_HUB_OFFLINE='1'
$python='.venv-phase02/Scripts/python.exe'
& $python -m scripts.data.expand
& $python -m scripts.data.review_expansion
```

Có thể kiểm riêng hộp nhận với `& $python -m scripts.data.check_partner`. Lệnh kiểm cấu trúc, khai báo nguồn, số lượng, cờ duyệt, ID và trùng văn bản. Kiểm nội dung và ngữ nghĩa của nguồn bổ sung là bước riêng.

Đã kiểm Ruff và 47 kiểm thử trong tests/unit cùng tests/integration/test_e01.py. Đối chiếu đủ 20.000 dòng Excel với nội dung JSONL, kiểm CRC của ZIP và SHA-256 của 24 tệp theo manifest. Chưa chạy kiểm thử mở dữ liệu kín.

- Manifest SHA-256 `1401a50bfac3432dccbcda19a17fa5c95b38db363da6f4975b9427dd4ded0e7a`.
- ZIP SHA-256 `e89c172ee19ccfe3108f12efc98d6feec9d9e95f56a5d8f5360e24c006acd853`.
- Excel ban đầu SHA-256 `47daf41534a01b79079fa5692e6d84f5c2cd68fed802648bff5a2461063a24a0`. Sau khi người duyệt chỉnh sửa, giữ lại thay đổi của họ.
