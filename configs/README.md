# Cấu hình đề xuất

Bảy nhóm YAML chia theo model, training, inference, retrieval, evaluation, datasets và experiments. [E00](experiments/e00_pilot.yaml) dùng [Qwen](model/qwen.yaml) và [baseline](inference/baseline.yaml) ở revision ghi trong log. Hai YAML gốc giữ trường proposed như lúc đo để bảo toàn hash. Các cấu hình training, RAG và so sánh test vẫn là đề xuất.

Chỉ điền revision và khóa cấu hình khi đủ điều kiện. Giữ nhất quán 768 token input và 256 token output với tổng 1.024. Khi thay đổi cách đo, tạo revision mới theo [protocol](../docs/12_experiment_design.md).
