# 19 · Tài liệu tham khảo

Đối chiếu tiêu đề và liên kết ngày 2026-12-18. Mã P dùng xuyên suốt phần tổng quan. Các công trình cung cấp phương pháp và đối chứng, không cung cấp số đo cho máy hoặc dataset của DomainPrompt.

## Nguồn nghiên cứu sơ cấp

- P01 · [Language Models are Few-Shot Learners](https://arxiv.org/abs/2005.14165)
- P02 · [Large Language Models Are Human-Level Prompt Engineers](https://arxiv.org/abs/2211.01910)
- P03 · [Self-Consistency Improves Chain of Thought Reasoning in Language Models](https://arxiv.org/abs/2203.11171)
- P04 · [Self-Refine: Iterative Refinement with Self-Feedback](https://arxiv.org/abs/2303.17651)
- P05 · [Chain-of-Verification Reduces Hallucination in Large Language Models](https://arxiv.org/abs/2309.11495)
- P06 · [Training language models to follow instructions with human feedback](https://arxiv.org/abs/2203.02155)
- P07 · [LoRA: Low-Rank Adaptation of Large Language Models](https://arxiv.org/abs/2106.09685)
- P08 · [QLoRA: Efficient Finetuning of Quantized LLMs](https://arxiv.org/abs/2305.14314)
- P09 · [Direct Preference Optimization: Your Language Model is Secretly a Reward Model](https://arxiv.org/abs/2305.18290)
- P10 · [Retrieval-Augmented Generation for Knowledge-Intensive NLP Tasks](https://arxiv.org/abs/2005.11401)
- P11 · [Multilingual E5 Text Embeddings: A Technical Report](https://arxiv.org/abs/2402.05672)
- P12 · [M3-Embedding: Multi-Linguality, Multi-Functionality, Multi-Granularity Text Embeddings Through Self-Knowledge Distillation](https://arxiv.org/abs/2402.03216)
- P13 · [Program Synthesis with Large Language Models](https://arxiv.org/abs/2108.07732)
- P14 · [Judging LLM-as-a-Judge with MT-Bench and Chatbot Arena](https://arxiv.org/abs/2306.05685)
- P15 · [BERTScore: Evaluating Text Generation with BERT](https://arxiv.org/abs/1904.09675)
- P16 · [Self-Instruct: Aligning Language Models with Self-Generated Instructions](https://arxiv.org/abs/2212.10560)
- P17 · [Qwen2.5 Technical Report](https://arxiv.org/abs/2412.15115)
- P18 · [Distilling the Knowledge in a Neural Network](https://arxiv.org/abs/1503.02531)
- P19 · [Automatic Prompt Optimization with "Gradient Descent" and Beam Search](https://arxiv.org/abs/2305.03495)
- P20 · [ROUGE: A Package for Automatic Evaluation of Summaries](https://aclanthology.org/W04-1013/)

## Đặc tả và hướng dẫn

- [Qwen2.5-1.5B-Instruct](https://huggingface.co/Qwen/Qwen2.5-1.5B-Instruct), [multilingual-e5-small](https://huggingface.co/intfloat/multilingual-e5-small), [BGE-M3](https://huggingface.co/BAAI/bge-m3). Xem [commit địa phương](../models/README.md) khi thông tin card thay đổi.
- [Chat templates](https://huggingface.co/docs/transformers/v4.56.2/en/chat_templating), [quantization với BitsAndBytes](https://huggingface.co/docs/transformers/v4.56.2/en/quantization/bitsandbytes), [PEFT](https://huggingface.co/docs/peft/en/developer_guides/quantization), [TRL SFT Trainer](https://huggingface.co/docs/trl/v0.23.1/en/sft_trainer). Tài liệu Transformers 4.56.2 phục vụ thiết kế, rà lại API đúng bản cài khi triển khai.
- [Bảng GPU NVIDIA](https://developer.nvidia.com/cuda-gpus), [CUDA trên WSL](https://docs.nvidia.com/cuda/wsl-user-guide/index.html), [bản phát hành PyTorch](https://pytorch.org/get-started/previous-versions/), [danh sách wheel cu128](https://download.pytorch.org/whl/cu128/torch/) và [nền tảng BitsAndBytes](https://huggingface.co/docs/bitsandbytes/v0.48.2/installation).
- Metadata PyPI đã tra để thiết kế manifest gồm [Transformers](https://pypi.org/pypi/transformers/4.57.6/json), [TRL](https://pypi.org/pypi/trl/0.23.1/json), [PEFT](https://pypi.org/pypi/peft/0.17.1/json), [BitsAndBytes](https://pypi.org/pypi/bitsandbytes/0.48.2/json) và [Sentence Transformers](https://pypi.org/pypi/sentence-transformers/5.2.0/json).
- [JSON Schema Draft 2020-12](https://json-schema.org/draft/2020-12), [scikit-learn về data leakage](https://scikit-learn.org/stable/common_pitfalls.html), [PyTorch về reproducibility](https://docs.pytorch.org/docs/stable/notes/randomness.html).
- [Registry dữ liệu](../data/DATASET_REGISTRY.md), [license và bằng chứng](../data/DATA_LICENSES.md), [nguồn RAG](../knowledge_base/SOURCE_REGISTRY.md) lưu URL và phạm vi riêng. Khi bổ sung dẫn chứng chưa đối chiếu, ghi rõ “chưa xác minh” trước khi dùng cho quyết định kỹ thuật.
