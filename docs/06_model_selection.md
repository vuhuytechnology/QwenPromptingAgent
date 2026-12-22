# 06 · Lựa chọn model

## Thông số theo card và cấu hình đã lưu

| Thuộc tính | [Qwen2.5-1.5B-Instruct](https://huggingface.co/Qwen/Qwen2.5-1.5B-Instruct) | [multilingual-e5-small](https://huggingface.co/intfloat/multilingual-e5-small) | [bge-m3](https://huggingface.co/BAAI/bge-m3) |
|---|---|---|---|
| Vai trò | Sinh prompt hoặc câu hỏi | Dense retrieval ưu tiên | Đối chứng nâng cao dense, sparse, multi-vector |
| Kiến trúc | Qwen2ForCausalLM, 28 lớp, RoPE, SwiGLU, RMSNorm, GQA 12 Q / 2 KV | BertModel khởi tạo từ MiniLM đa ngôn ngữ, 12 lớp, mean pooling 384 chiều | XLMRobertaModel 24 lớp, dense CLS 1024 chiều |
| Tham số | 1,54B, trong đó 1,31B ngoài embedding | Ước tính khoảng 118M | Ước tính khoảng 568M cho backbone |
| Giới hạn | Tổng 32.768, sinh tối đa 8.192 token theo card riêng | 512 token gồm prefix | 8.192 token |
| Ngôn ngữ | Dòng Qwen2.5 công bố trên 29, gồm vi và en | Card ghi 100 ngôn ngữ, chất lượng không đều | Đa ngôn ngữ, cần đo riêng vi–en |
| Tokenizer | Qwen2Tokenizer, BPE, chat template đi kèm | XLMRobertaTokenizer, SentencePiece | XLMRobertaTokenizer, SentencePiece |
| License | Apache-2.0 | MIT theo card | MIT theo card |

Hai ước tính encoder dựa trên kích thước trọng số FP32 của backbone theo Hub chia 4, làm tròn, có overhead serialization. Chưa đếm tensor. Không dùng mức 131.072 trong metadata tokenizer Qwen để mở rộng cấu hình model 32.768. Giới hạn nghiên cứu ban đầu là 1.024 token tổng vì VRAM.

## Định dạng và thích nghi

Qwen dùng template gốc với các mốc `<|im_start|>`, role, nội dung, `<|im_end|>`. Khi sinh mới thêm đầu lượt assistant. Tránh chèn special tokens hai lần. Yêu cầu Transformers đủ mới nhận `qwen2` (card cảnh báo dưới 4.37). Thử BF16 hoặc FP16 sau kiểm tra, rồi đối chứng 4-bit NF4 với PEFT trên các projection. Không mặc định đường chạy QLoRA đã hoạt động.

Encoder không có chat template. E5 cần prefix tiếng Anh ngay cả khi câu tiếng Việt. BGE-M3 cần cấu hình riêng, không dùng chung index. Có thể nghiên cứu contrastive fine-tuning với cặp query–passage và hard negatives, hoặc đo mất recall khi dùng INT8 trên CPU. MVP đóng băng encoder, ưu tiên CPU cho E5. BGE có khả năng tăng chi phí bộ nhớ và thời gian index. Thử lexical retrieval làm đối chứng.

## Điều kiện lựa chọn

Chỉ riêng tensor Qwen 16-bit cần xấp xỉ 3,08 GB thập phân, encoder FP32 khoảng 0,47 GB và 2,27 GB. Đây là phép tính tĩnh, chưa gồm activation hoặc CUDA. Đánh giá model nhỏ hơn như Qwen2.5-0.5B-Instruct chỉ khi cần đối chứng và được phê duyệt. Không đổi ngầm base. Bàn giao [revision và manifest](../models/README.md). Trước khi chọn backend, cần [kiểm phần cứng](13_hardware_optimization.md), recall song ngữ và thử template với dữ liệu được phép.
