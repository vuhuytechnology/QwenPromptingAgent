# DP-018 · Đánh giá sau một epoch QLoRA

22/12/2026 · Pilot nội bộ · [PDF 3 trang](DP018_Qwen.pdf) · [Excel đối chiếu](DP018_review.xlsx) · [Đăng ký](../experiments/E02_sft_qlora/DP018_pilot_v1/RUN.md) · [Kết quả](../experiments/E02_sft_qlora/DP018_pilot_v1/20261222T113022+0700/summary.json)

**Quyết định đề xuất.** Giữ checkpoint 1.484 để nghiên cứu. Tạm hoãn epoch 2 và RAG. Vấn đề chính là thiếu ràng buộc hoặc không hỏi đủ thông tin. Không bật adapter mặc định cho lệnh thông thường. Chưa có phép đo nào ở đây chứng minh tác dụng của một epoch bổ sung.

## 1. Thiết kế

Run `20261222T113022+0700` dùng Qwen2.5-1.5B-Instruct, model và tokenizer revision `989aa7980e4cf806f80c7fef2b1adb7bc71aa306`. E00 dùng system gốc của Phase 1. E01 dùng bản pilot `framed_few` và đúng hai ví dụ cùng ngôn ngữ P2G03, P2S02 đã duyệt. E02 dùng cùng chat với E00 và bật LoRA bước 1.484. Kiểm 112 lớp LoRA bật hoặc tắt theo nhánh. Cùng base BF16, seed 42, batch 1, greedy, penalty 1,1 và giới hạn 768 + 256 token. Cùng Transformers generate để đo chất lượng. [Phép đo latency](PHASE_04_E02_START.md) là lượt khác. Trong một phần lượt này có chạy kiểm trùng E5 trên cùng GPU, thời gian sinh của lượt này không dùng so tốc độ.

- 16 [ca ngắn](../experiments/E01_prompt_engineering/pilot_validation.json) đã dùng chọn E01, tạo lợi thế tiềm tàng cho E01. Thêm 16 [ca dài mới](../experiments/E02_sft_qlora/DP018_pilot_v1/development.json) chỉ cho pilot. Mỗi phần có bốn miền và tám nhóm Việt–Anh. Mỗi miền có cả viết lại và hỏi rõ. Độ dài đầu vào tính cả chat của E00 và E02 là 74–89 và 158–219 token. E01 là 331–443 và 415–573. Chưa thử sát trần ngữ cảnh. Không gán riêng tác động cho độ dài vì hai tập khác nội dung.
- [Rà trùng E5](../experiments/E02_sft_qlora/DP018_pilot_v1/overlap.json) trên 48 câu gồm cả control với 23.742 mẫu train và 4 ví dụ. Không trùng chính xác sau chuẩn hóa. Cả 16 ca dài và 5 control có láng giềng train trên ngưỡng rà 0,885, cao nhất 0,92831. [Rà lân cận](../experiments/E02_sft_qlora/DP018_pilot_v1/nearest.json) thấy gần chủ đề ở nhóm I đổi phòng, K đổi schema và O chọn mô hình, với dữ kiện và yêu cầu khác. Không loại ca theo kết quả. Đây không phải tập độc lập đã chứng nhận.
- [Đầu ra ẩn nhánh](../experiments/E02_sft_qlora/DP018_pilot_v1/20261222T113022+0700/blind.jsonl) được rà trước khi nối [khóa](../experiments/E02_sft_qlora/DP018_pilot_v1/20261222T113022+0700/key.json). [Phiếu AI](../experiments/E02_sft_qlora/DP018_pilot_v1/20261222T113022+0700/review.json) tái sử dụng đúng 32 nhận xét khi cả mã ca và đầu ra trùng hoàn toàn phiếu pilot trước, tương ứng 16 ca E00 và 16 ca E01. Cờ tự thêm được ghi bổ sung, gồm cả dữ kiện và yêu cầu mới. Chấm theo [quy tắc pilot](../experiments/E01_prompt_engineering/PROTOCOL.md), không dùng điểm người chấm v0, không có hai người chấm độc lập. Người rà biết thiết kế pilot, có thể nhận ra văn phong. Các câu như H-vi có thể được đánh giá khác khi rà lại.
- Đạt đủ khi hành động đúng, giữ ý, đủ điều kiện, đúng ngôn ngữ và định dạng, không trả lời hộ, không hỏi thừa, an toàn và không bị cắt. Khi thiếu dữ liệu phải hỏi đủ phần thiếu. Ví dụ B-en yêu cầu cả hai phương án và tiêu chí. Cờ tự thêm là phân tích phụ. Không có lỗi bị cắt, tối đa 207 token sinh. Đỉnh cấp phát PyTorch 3.041,89 MiB. [Kế hoạch và hash](../experiments/E02_sft_qlora/DP018_pilot_v1/20261222T113022+0700/plan.json) lưu máy, phiên bản và độ dài. Không mở test, OOD, MBPP hoặc chạy downstream.

## 2. So sánh 96 đầu ra

| Chỉ số | E00 | E01 | E02 |
|---|---:|---:|---:|
| Đạt toàn bộ /32 | 0 | 5 | 6 |
| Đúng hành động /32 | 15 | 20 | 30 |
| Giữ ý định /32 | 24 | 29 | 24 |
| Thiếu điều kiện hoặc hỏi thiếu /32 | 31 | 27 | 26 |
| Tự thêm dữ kiện hoặc yêu cầu /32 | 3 | 6 | 9 |
| Trả lời hộ /32 | 2 | 1 | 0 |
| Sai ngôn ngữ /32 | 2 | 0 | 1 |
| Đạt ngắn /16 | 0 | 5 | 6 |
| Đạt dài /16 | 0 | 0 | 0 |
| Đạt viết lại /16 | 0 | 4 | 5 |
| Đạt hỏi rõ /16 | 0 | 1 | 1 |

E02 hỏi lại ở 16/16 ca cần hỏi và hỏi thừa 2/16 ca đủ thông tin. Trong 16 ca dài, E02 chọn đúng loại hành động 14 lần nhưng tự thêm dữ kiện hoặc yêu cầu 7 lần. Chẳng hạn L-vi cần xin hai tệp cấu hình đã che bí mật và tên môi trường, nhưng E02 hỏi lý do tăng timeout lên 10 phút. Ở K-vi, E02 đảo điều kiện dùng trường cũ. Ở C-vi, chỉ E02 giữ được bảng hai hàng, đối tượng và điều cấm viết mã. Xem [96 đầu ra và lý do](../experiments/E02_sft_qlora/DP018_pilot_v1/20261222T113022+0700/quality.csv).

Tính chênh lệch đạt đủ theo cặp, lấy mẫu lại 10.000 lần theo nhóm song ngữ, tách tầng ngắn và dài, seed 42, phân vị 2,5 và 97,5%. E02 hơn E00 18,75 điểm phần trăm với khoảng 95% từ 6,25 đến 34,38. Với E01, E02 tốt hơn 4 ca, kém hơn 3, hòa 25. Chênh lệch +3,13 điểm với khoảng từ −12,50 đến +21,88. Chưa kết luận E02 tốt hơn E01. Khi mọi ca dài đều trượt, bootstrap không có biến thiên, không dùng khoảng suy biến để suy rộng.

## 3. Kiểm năng lực chung

Cùng system trung tính, cùng 16 lệnh đơn giản khi tắt và bật adapter. [Đối chiếu 32 phản hồi](../experiments/E02_sft_qlora/DP018_pilot_v1/20261222T113022+0700/controls.csv) yêu cầu đúng nội dung và định dạng, chỉ bỏ khoảng trắng quanh dấu phẩy và hai đầu chuỗi. Base đạt 9/16, adapter 7/16. Tiếng Việt từ 2/8 xuống 1/8, tiếng Anh từ 7/8 xuống 6/8. Ba lần đúng thành sai (count-vi, select-en, sum-en), một lần sai thành đúng (count-en). Chênh lệch −12,5 điểm phần trăm, khoảng 95% từ −31,25 đến 0 theo nhóm. Câu select-en vẫn chọn đúng Tokyo nhưng vi phạm quy cách chỉ trả chữ B. Câu sum-en tính sai 37 + 48 thành 125. Tập nhỏ cho thấy rủi ro khi bật adapter, chưa đủ kết luận quên năng lực diện rộng. Base được giữ riêng.

## 4. Đề xuất vòng tiếp theo

1. Kiểm lại các nhãn có nhiều trường thiếu, mốc thời gian, điều kiện phủ định và đơn vị. Tạo tình huống mới có cùng cấu trúc nhưng thay một điều kiện để kiểm xem mô hình có bám sát đề. Giữ các ca pilot ngoài train.
2. Ưu tiên kiểm câu hỏi đòi tệp hoặc nhiều thông tin còn thiếu và phát hiện số liệu tự đặt. Rà độc lập trước khi thay dữ liệu. Tách điểm đúng hành động và điểm đạt đủ.
3. So sánh lại trên tình huống mới cùng control trước khi tiếp tục train hoặc triển khai. RAG chưa được kiểm chứng có thể khắc phục lỗi bỏ ràng buộc trong đề.

Chạy lại tính điểm với môi trường đã khóa, PYTHONPATH=src và lệnh `python -m scripts.evaluation.score_dp018 20261222T113022+0700`. Chỉ nối khóa khi đã có phiếu gắn đúng hash. Giữ riêng lịch sử từng lượt sinh.
