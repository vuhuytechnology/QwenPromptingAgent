# Bàn giao Gemini Neon · Chốt điểm validation và test E02

Dự án DomainPrompt tại D:\qwenforprompting. Ngày 22/12/2026 UTC+7. Chủ dự án yêu cầu “đánh giá trên test và validate đi, còn chờ gì nữa, trả cho tôi con số cuối cùng” rồi chuyển phần thực thi sang Gemini.

**Trạng thái khi bàn giao**. Đã đăng ký [phiếu đo](../experiments/E02_sft_qlora/E02_holdout_20261222T125610+0700/RUN.md). Chưa viết runner mới, chưa mở nội dung test, chưa chạy đánh giá toàn tập, chưa có điểm cuối. Không có tiến trình GPU cần nối tiếp. Đã kiểm manifest và chỉ mục assignment, đủ 32 tổ hợp cho lấy mẫu mỗi tập. Không dùng số pilot 9/16 làm điểm test.

## Việc cần làm

1. Đọc AGENTS.md, README.md, planning/PROGRESS.md, planning/TASKS.md, [báo cáo v2](../reports/E02_V2.md) và phiếu đo. Lệnh mới của chủ dự án cho phép đo nội bộ validation và test **e02-long-v1**, giữ riêng quyền huấn luyện và đánh giá. Không sửa manifest có trạng thái sealed ban đầu. Không chạm p2-rc1, OOD, marketing, MBPP, raw. Không huấn luyện tiếp, không dùng test chọn phiên bản, không tải dữ liệu hay mô hình lên dịch vụ ngoài. Không tự commit.
2. Tạo runner riêng trong scripts/evaluation/ và kiểm bằng fixture nhỏ trước khi đọc test. Không nới điều kiện của loader huấn luyện. Thư mục đầu ra dùng chung là `experiments/E02_sft_qlora/E02_holdout_20261222T125610+0700/`. Giữ RUN.md bất biến. Ghi trạng thái khi mở test lần đầu và sau mỗi phần. Nếu lỗi, lưu nguyên nhân và nối các phần còn thiếu, tránh tính lại các phần đã hoàn thành.
3. Chạy đúng hai checkpoint dưới đây trên validation trước rồi test, mỗi tập đủ 2.968 mẫu, tổng 11.872 lượt chấm theo nhãn. Tự sinh riêng 64 mẫu mỗi tập mỗi bản, 256 lượt. Ghi tiến độ lên terminal. Chỉ lưu chỉ số và ID, không in hoặc lưu nội dung đề, nhãn và câu trả lời. Không đưa nội dung test vào chat của agent.
4. Đối chiếu số lượng, SHA-256, điểm và mẫu số. Xuất summary.json, bảng chi tiết dạng CSV trong thư mục run, báo cáo tiếng Việt tại reports/E02_HOLDOUT.md. Cập nhật tiến độ, nhật ký thực nghiệm, checklist và rủi ro. Nêu rõ test đã được đo khi đã đọc, không coi lại là chưa dùng. Đây là phép đo E02 nội bộ, không đánh dấu xong toàn bộ Phase 7.
5. Trả người dùng bảng bốn dòng theo phiên bản × tập, ưu tiên số khớp trọn nhãn trên tổng và %, rồi loss, perplexity, token accuracy và kiểm tự sinh riêng. Tách biệt độ chính xác token, khớp chuỗi và chất lượng ngữ nghĩa. Nếu thiếu một phần ghi rõ số đã chạy và nguyên nhân. Không tự tạo số.

## Đường dẫn đã kiểm tra

- Dữ liệu `data/splits/e02-long-v1/{manifest.json,assignment.jsonl,validation.jsonl,test.jsonl}`. SHA-256 manifest `d6fbebd36a19fc8d23e063bdaba6ca17ab8eb97a0f0537a70adb470d906ec9d8`. Dùng checksum từng tệp trong manifest. Mỗi tập có 1.484 group_id × 2 ngôn ngữ. 308 họ, 196 block mỗi tập.
- V1 mặc định `models/checkpoints/E02_fast_20261222T093756+0700/checkpoint-01484`.
- V2 đối chiếu `models/checkpoints/E02_v2_20261222T113845+0700/checkpoint-00036`. Hash trọng số của hai bản trong RUN.md. Kiểm cả adapter_config theo checkpoint.json.
- Thiết bị Windows, RTX 5050 Laptop 8 GB. Dùng PowerShell tại gốc dự án. Giữ môi trường Python 3.11 hiện có.

```powershell
$env:PYTHONPATH='src'
$env:PYTHONUTF8='1'
$env:HF_HUB_OFFLINE='1'
$env:TRANSFORMERS_OFFLINE='1'
$env:HF_HUB_DISABLE_TELEMETRY='1'
$env:OMP_NUM_THREADS='1'
$python='.venv-phase04/Scripts/python.exe'
& $python -c "import torch, transformers, peft; print(torch.cuda.get_device_name(0))"
```

## Điểm tái sử dụng

- `src/domainprompt/training/inputs.py` có verify_split, suffix, sha và PIN. verify_split kiểm assignment nhưng chưa kiểm test.jsonl. Tự kiểm hash test theo manifest trong runner đánh giá. Đọc riêng cho đánh giá trong RAM, không tạo cache test trong thư mục train. Xác minh prompt theo chat template E00, token đích gồm EOS, round-trip, duy nhất group_id × lang và khớp assignment. Dùng train gốc và `data/interim/e02-remedial-v2/train.jsonl` để kiểm trùng chính xác sau chuẩn hóa, chỉ báo số lượng.
- `src/domainprompt/training/qlora.py` có verify và `src/domainprompt/inference/e02_runtime.py` có load(adapter). Nạp lần lượt từng adapter BF16, không merge. Tham khảo `scripts/evaluation/remedial.py` về cách sinh và `src/domainprompt/training/batched.py` về cách lấy logits cho vị trí đích. Khóa seed và sử dụng torch.inference_mode. Chia nhỏ phép chiếu vocab để vừa VRAM.
- So logits vị trí prefix−1 tới ngay trước token cuối với toàn bộ token đích. Tính loss và top-1 trước phạt lặp, mẫu số tổng token đích. Phạt lặp 1,1 cho token đã xuất hiện trong prompt hoặc tiền tố đích đúng trước vị trí đang xét, loại padding. Chỉ tính khớp toàn mẫu khi mọi token kể cả EOS đúng. Báo riêng kiểm tự sinh bằng Transformers generate, không cấp nhãn, kiểm cả token dừng. V2 dùng CUDA Graphs từng lệch 2/16 lượt, không thay cho generate.
- Chọn mẫu tự sinh trước khi đọc nội dung, lấy group_id có SHA-256 UTF-8 của chuỗi `42|{split}|{group_id}` nhỏ nhất trong từng tổ hợp rồi lấy hai ngôn ngữ. Dùng cùng mẫu cho cả hai adapter. Kiểm sự nhất quán của số liệu và lưu hash mã, cấu hình, môi trường, seed, thiết bị, lỗi, thời điểm và giới hạn theo RUN.md.
