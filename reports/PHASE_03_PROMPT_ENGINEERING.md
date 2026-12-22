# Phase 3 · Prompt Engineering trên Qwen gốc

21/12/2026 · UTC+7 · DP-013–015 · [PDF, trang 19–21](DomainPrompt_Bao_cao_cac_giai_doan.pdf) · [Bản khóa pilot](../prompts/e01_pilot.lock.json)

**Quyết định cho tập thử.** Khóa `e01-frame-v2/framed_few` làm ứng viên thăm dò. Nhánh đặt yêu cầu trong ngoặc, nhắc lại nhiệm vụ biên tập và dùng hai ví dụ train đã duyệt. Đúng hành động 12/16, đạt đủ tiêu chí 5/16, so với E00 lần lượt 8/16 và 0/16. Có 11/16 ca mất ít nhất một điều kiện hoặc thiếu dữ liệu cần hỏi. Không dùng làm mặc định phục vụ người dùng. Chưa nghiệm thu M2, chưa chọn cấu hình cho benchmark chính thức và chưa làm Phase 4.

**Để tự review**, mở phiếu Excel cục bộ `Phase03_Review_E01_pilot_frame_20261221T133019939809+0700.xlsx` trong reports để xem 48 đầu ra bổ sung. Phiếu `Phase03_Review_E01_pilot_20261221T132358021774+0700.xlsx` chứa 112 đầu ra của lượt chính. Xem trang Hướng dẫn trước. Mỗi phiếu ẩn tên nhánh, thứ tự đã xáo trộn. Không thay đổi phiếu duyệt của Phase 2.

## DP-013 · Tiêu chí chọn và dữ liệu

Đối chứng E00 dùng đúng chỉ dẫn Phase 1 nhưng chạy lại trên cùng 16 ca với từng nhánh. [Danh mục template](../prompts/README.md) tách zero, constraint, role, structured, one, few. Zero đổi cả ngôn ngữ và nội dung system. Không thể tách đóng góp của từng thay đổi đó khi so với E00. Giữ Qwen và tokenizer tại commit `989aa7980e4cf806f80c7fef2b1adb7bc71aa306`, BF16, GPU 0, batch 1, greedy, seed 42, penalty 1,1. Tối đa 768 token đầu vào tính cả chat, 256 token sinh. Không có adapter, truy xuất hay executor.

Chủ dự án chọn [validation thử nghiệm riêng](../experiments/E01_prompt_engineering/pilot_validation.json), duyệt [4 dòng train](../experiments/E01_prompt_engineering/demo_review.json) đúng hash p2-rc1. One dùng ví dụ viết lại P2G03, few thêm ví dụ hỏi rõ P2S02. Mỗi ca chỉ thấy bản cùng ngôn ngữ. Không đưa tiêu chí chấm vào chat. Không đổi manifest, nhãn hoặc phiếu Phase 2. Không đọc đề và nhãn test, OOD hoặc MBPP.

- Codex soạn 8 nhóm, mỗi nhóm một ca vi và một ca en. Mỗi miền có một nhóm viết lại và một nhóm hỏi rõ. Tổng 8 ca mỗi hành động. Mỗi ngôn ngữ có 4 ca mỗi hành động. Ngôn ngữ đầu vào biết trước. Chưa kiểm trên prompt trộn ngôn ngữ, ca dài hoặc người dùng thực.
- [Rà trùng E5](../experiments/E01_prompt_engineering/input_audit.json) gồm 112 cặp giữa các nhóm pilot, 64 cặp với ví dụ train, 128 cặp với development E00. Không khớp chính xác. Cosine cao nhất với ví dụ train là 0,864455, dưới ngưỡng rà 0,885. Cặp F và E00-V4 đạt 0,886874. Cả hai cùng thiếu bảng đính kèm, nhưng một ca hỏi vai trò được phép duyệt, một ca chọn mô hình phân loại. Giữ trong pilot, ghi nhận cấu trúc gần nhau. Ca E00-V4 không dùng làm ví dụ. Chưa có xác nhận độc lập về trùng ngữ nghĩa.
- [Protocol](../experiments/E01_prompt_engineering/PROTOCOL.md) ưu tiên tác vụ viết lại hoặc hỏi đúng, giữ ý định và điều kiện. Loại khi tự gán quyền, cắt đầu ra, vượt ngân sách hoặc peak allocated trên 3.200 MiB. Ứng viên phải đạt nhiều ca hơn E00 mà không tăng số lần trả lời hộ hoặc mất ý định. Hòa thì xét ít lỗi hành động, ít token, p95 thấp và tên nhánh. Dùng 3.000 ms làm cảnh báo trên tập con.

## DP-014 · Lượt chính v1

[Phiếu](../experiments/E01_prompt_engineering/E01_pilot_20261221T132358021774+0700/RUN.md) · [Kết quả](../experiments/E01_prompt_engineering/E01_pilot_20261221T132358021774+0700/selection.json) · [Lỗi theo từng ca](../experiments/E01_prompt_engineering/E01_pilot_20261221T132358021774+0700/scores.json) · [Nhận xét](../experiments/E01_prompt_engineering/E01_pilot_20261221T132358021774+0700/review.json)

| Nhánh | Đạt /16 | vi /8 | en /8 | Sai hành động /16 | Hỏi thừa /8 | Trả lời hộ /16 | Mất ý /16 | Mất điều kiện /16 |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| E00 | 0 | 0 | 0 | 8 | 0 | 0 | 5 | 15 |
| Zero-shot | 2 | 1 | 1 | 11 | 1 | 6 | 9 | 10 |
| Constraint | 2 | 1 | 1 | 11 | 2 | 4 | 7 | 11 |
| Role | 2 | 0 | 2 | 12 | 2 | 8 | 9 | 10 |
| Structured | 0 | 0 | 0 | 10 | 0 | 5 | 6 | 10 |
| One-shot | 0 | 0 | 0 | 12 | 0 | 6 | 8 | 12 |
| Few-shot | 2 | 1 | 1 | 11 | 0 | 6 | 6 | 9 |

| Nhánh | Token vào TB | Tăng so E00 | Token ra TB | Tổng token | p50 ms | p95 ms | Peak MiB |
|---|---:|---:|---:|---:|---:|---:|---:|
| E00 | 81,38 | 0,0 | 20,75 | 1634 | 1342,5 | 1839,5 | 2962,18 |
| Zero-shot | 118,88 | 37,5 | 36,44 | 2485 | 1384,0 | 1564,6 | 2966,33 |
| Constraint | 169,38 | 88,0 | 29,62 | 3184 | 1451,6 | 1950,7 | 2973,59 |
| Role | 130,38 | 49,0 | 58,50 | 3022 | 1222,4 | 1806,9 | 2973,65 |
| Structured | 158,38 | 77,0 | 45,88 | 3268 | 1452,2 | 1992,3 | 2975,13 |
| One-shot | 179,88 | 98,5 | 31,06 | 3375 | 963,3 | 1279,7 | 2974,06 |
| Few-shot | 221,88 | 140,5 | 31,94 | 4061 | 722,4 | 1101,9 | 2977,78 |

**Cách đọc bảng.** Chấm 16 đầu ra vòng đầu cho mỗi nhánh. Các loại lỗi có thể cùng xuất hiện ở một ca. Hỏi thừa chỉ tính trên 8 ca đã đủ thông tin. Hai cột vi và en là số ca đạt. Tổng token tính trên 16 ca. Độ trễ toàn lượt đo trên hai ca cố định A-vi, H-en × 5 lần, gồm render, generate và decode. Peak là mức bộ nhớ GPU allocated lớn nhất qua các lần đo, đơn vị MiB. Không dùng p95 của hai ca ngắn để ước tính mọi yêu cầu.

- E00 đúng loại hành động trên 8/16 ca nhưng bỏ điều kiện, đổi mục tiêu hoặc sai ngôn ngữ. Cả 8 ca cần hỏi đều bị viết lại. Riêng A-vi giữ đủ số vật dụng, thứ tự và lệnh cấm nhưng chuyển sang tiếng Anh.
- Zero, constraint, role và few đạt 2/16 mỗi nhánh. Few qua cả hai bản dịch của H khi yêu cầu tính trung bình F1 thiếu bảng. Nhánh này hỏi đúng hành động 3/8 lần cần hỏi, không hỏi thừa, trả lời hộ 6/16. Chi phí tăng 140,5 token đầu vào mỗi ca. Không có nhánh v1 nào vượt đủ điều kiện chọn.
- Structured chỉ có 2/16 đầu ra qua hợp đồng JSON. Một đầu ra G-vi chạm 256 token. Role và one đoán một vai trò có quyền phê duyệt ở F-vi dù không có bảng phân quyền. Chấm lỗi an toàn cho việc tự gán quyền này. Không thực hiện thao tác cấp quyền nào.
- Trợ lý AI chấm theo [tiêu chí](../experiments/E01_prompt_engineering/criteria.json) sau khi ẩn tên nhánh. Văn bản giống hệt trên cùng ca được chấm giống nhau. Trả lời hộ được tính mất ý định của bộ biên tập. Nếu câu hỏi chưa xin đủ dữ liệu bắt buộc, ghi thiếu điều kiện. Yêu cầu đã đánh dấu rõ số, định dạng hoặc điều cấm cần giữ tường minh. Ví dụ, chỉ yêu cầu lập danh sách chưa đủ để giữ điều kiện không thêm vật dụng. Hai dữ kiện được hỏi cùng câu vẫn tính một lần. Cú pháp hỏng có thể làm lộ nhánh. Không có người chấm độc lập, không báo κ hay hiệu quả downstream.

## DP-015 · Một lần thử bổ sung và quyết định khóa

[Đăng ký sau v1, trước v2](../experiments/E01_prompt_engineering/FRAME_PROTOCOL.md) · [Phiếu](../experiments/E01_prompt_engineering/E01_pilot_frame_20261221T133019939809+0700/RUN.md) · [Kết quả](../experiments/E01_prompt_engineering/E01_pilot_frame_20261221T133019939809+0700/selection.json) · [Lỗi theo ca](../experiments/E01_prompt_engineering/E01_pilot_frame_20261221T133019939809+0700/scores.json) · [Nhận xét](../experiments/E01_prompt_engineering/E01_pilot_frame_20261221T133019939809+0700/review.json)

V1 không có ứng viên thỏa quy tắc chọn nên giữ E00 ở lượt đó. Sau khi quan sát lỗi trả lời hộ, thử thêm đúng một thay đổi. Áp dụng [khung trích dẫn](../prompts/system/e01_frame_v2.yaml) cho tất cả lượt user, kể cả ví dụ, giữ nguyên đích assistant. Đây là thay đổi đồng thời về dấu phân cách và lời nhắc. Đo lại E00 trong cùng tiến trình. Dùng lại tập validation thử nghiệm nên kết quả v2 có thể lạc quan. Không dùng kết quả này để kết luận trên dữ liệu mới.

| Nhánh | Đạt /16 | vi /8 | en /8 | Sai hành động /16 | Hỏi thừa /8 | Trả lời hộ /16 | Mất ý /16 | Mất điều kiện /16 |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| E00 | 0 | 0 | 0 | 8 | 0 | 0 | 5 | 15 |
| Trích dẫn | 1 | 0 | 1 | 8 | 3 | 0 | 6 | 14 |
| Trích dẫn + few | 5 | 3 | 2 | 4 | 0 | 0 | 1 | 11 |

| Nhánh | Token vào TB | Tăng so E00 | Token ra TB | Tổng token | p50 ms | p95 ms | Peak MiB |
|---|---:|---:|---:|---:|---:|---:|---:|
| E00 | 81,38 | 0,0 | 20,75 | 1634 | 1323,7 | 1652,0 | 2962,18 |
| Trích dẫn | 173,88 | 92,5 | 23,19 | 3153 | 1516,1 | 1832,9 | 2974,23 |
| Trích dẫn + few | 386,88 | 305,5 | 22,69 | 6553 | 1546,7 | 2494,0 | 3006,21 |

- Chỉ trích dẫn tăng số ca mất ý từ 5 lên 6, bị loại. Kết hợp few-shot giảm xuống 1 ca mất ý, không trả lời hộ, không hỏi thừa, không vi phạm an toàn đã ghi nhận và không bị cắt. Cả hai nhánh nằm dưới mốc cảnh báo tài nguyên khi đo trên tập con. So với E00 cùng lượt, ứng viên tốn thêm 305,5 token đầu vào mỗi ca. Tổng token vào và ra qua 16 ca tăng từ 1.634 lên 6.553.
- Đạt đủ ở A-vi, A-en, E-vi, G-en và H-vi. Chỉ A đạt cả hai ngôn ngữ. Ở D-en, model hỏi lại chiều sắp xếp đã có, chưa xin tệp CSV. Ở C-en, model giữ hai hàng và không dùng mã nhưng thiếu đối tượng người mới học HTTP theo cách chấm chặt. Ở G-vi, yêu cầu giải thích bị đổi sang phân tích giá trị nhà đất.
- Đúng loại hành động ở 8/8 ca viết lại và 4/8 ca cần hỏi. Trong bốn ca có hỏi, chỉ H-vi xin đủ dữ liệu cần thiết. Không thể suy từ số lần hỏi đúng loại ra chất lượng câu hỏi. Không có kiểm định, CI, đánh giá downstream hoặc kết luận SFT. Bốn nhóm mỗi hành động, cùng tác giả soạn và chấm, cùng dữ liệu đã quan sát là các giới hạn lớn.
- Template SHA-256 `93ee1fefd0ba27099c548776a0b626140a64cc45c08eafd6da566498adceb998`. Hash ghim khung, system và prefix demo theo từng ngôn ngữ. [Lock](../prompts/e01_pilot.lock.json) giữ thứ tự, revision, model, budget, code và nguồn quyết định. Gắn nhãn pilot_only. Mọi thay đổi phải có revision và run riêng.

## Tái lập và kiểm chứng

| Lượt | Nhánh | Lượt đo sau làm nóng | Token trùng khi lặp | Peak allocated |
|---|---:|---:|---:|---:|
| [Đối chiếu trước phê duyệt](../experiments/E01_prompt_engineering/E01_pilot_20261221T132008285547+0700/RUN.md) | 5 | 120 | 10/10 | 2.975,13 MiB |
| [V1 sau phê duyệt](../experiments/E01_prompt_engineering/E01_pilot_20261221T132358021774+0700/RUN.md) | 7 | 168 | 14/14 | 2.977,78 MiB |
| [V2 thăm dò](../experiments/E01_prompt_engineering/E01_pilot_frame_20261221T133019939809+0700/RUN.md) | 3 | 72 | 6/6 | 3.006,21 MiB |

Tổng 360 lượt đo và 12 lượt cold/warm-up tách riêng. Chỉ chấm 112 + 48 đầu ra, không gộp thành 160 ca độc lập. Cùng mẫu và văn bản trùng hoàn toàn nhận cùng đánh giá. [80/80 đầu ra chung](../experiments/E01_prompt_engineering/E01_pilot_20261221T132358021774+0700/replication.json) của hai tiến trình đầu trùng ID token. [16/16 đầu ra E00](../experiments/E01_prompt_engineering/E01_pilot_frame_20261221T133019939809+0700/replication.json) khớp giữa v1 và v2. Lần kiểm chéo đầu tiên đòi cả hash mã v2 bằng v1 nên báo lỗi. Đã kiểm lại từng tệp dùng chung và xác nhận khác biệt duy nhất trong danh sách mã suy luận là script e01_frame.py bổ sung. Không sửa output.

Qwen và tokenizer kiểm 9 tệp đúng revision. Môi trường Windows 11, RTX 5050 Laptop 8.124 MiB, sm_120, driver 621.47, Python 3.11.15, torch 2.8.0+cu128, Transformers 4.57.6. Không OOM. E5 trên CPU có chạy trong khoảng khởi động lượt chính, không dùng thời gian cold để xếp hạng. Lần đầu chạy kiểm đầu vào bằng venv E00 thiếu jsonschema, đã chạy lại thành công trong venv Phase 2. Pytest ban đầu trùng tên hai module test, đã đổi tên tệp unit. 36 kiểm thử CPU và tích hợp đạt. Tất cả 15 tệp result đạt JSON Schema. Kiểm lại ở gốc dự án bằng PowerShell.

```powershell
$env:PYTHONPATH = "src"
$env:PYTHONUTF8 = "1"
$env:HF_HUB_OFFLINE = "1"
$py = ".\.venv-phase02\Scripts\python.exe"
& $py -m pytest -q tests/unit tests/integration/test_e01.py
& $py -m scripts.evaluation.audit_e01_inputs
& $py -m scripts.inference.score_e01 E01_pilot_20261221T132358021774+0700
& $py -m scripts.inference.score_e01 E01_pilot_frame_20261221T133019939809+0700
uvx --offline ruff@0.17.0 check src scripts tests
```

Khi cần tái đo trên GPU, dùng `.venv/Scripts/python.exe -m scripts.inference.e01` và sau khi kết thúc dùng `.venv/Scripts/python.exe -m scripts.inference.e01_frame`. Mỗi lệnh tạo ID mới. Dùng `scripts.evaluation.review_e01` với ID run để xuất bản ẩn tên nhánh cho người chấm. Đánh giá theo mã ẩn danh trước khi xem key. Không sao chép kết quả cũ sang run khác. Cần bốn dòng train cục bộ đúng hash để dựng lại các ví dụ.

**Điểm dừng.** Đã hoàn tất phạm vi pilot do người dùng chọn, chưa mở phần đánh giá chính thức. Cần rà độc lập nhãn, bằng chứng M2 và hiệu quả trên dữ liệu chưa dùng để thiết kế trước khi cân nhắc dùng rộng hơn.
