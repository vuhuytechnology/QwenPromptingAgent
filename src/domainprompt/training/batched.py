"""Right-padded causal Qwen batches with token-weighted, chunked completion loss."""

from collections.abc import Iterable, Iterator

import torch
from torch.nn import functional as F
from torch.nn.utils.rnn import pad_sequence

from domainprompt.training.inputs import check
from domainprompt.training.qlora import Examples


def groups(data: Examples, ids: Iterable[int], rows: int, budget: int) -> Iterator[list[int]]:
    def length(i: int) -> int:
        return data.offset[i + 1] - data.offset[i] - 1

    pending = sorted(ids, key=length, reverse=True)
    start = 0
    while start < len(pending):
        size = min(rows, budget // length(pending[start]))
        check(size > 0, "Batch budget below sequence length")
        yield pending[start : start + size]
        start += size


def head_loss(
    head: torch.nn.Module, hidden: torch.Tensor, labels: torch.Tensor, denominator: int, chunk: int
) -> torch.Tensor:
    # Differentiate each block at the frozen vocabulary projection separately.
    # Backpropagate the concatenated gradient through the decoder only once.
    features = hidden.detach().requires_grad_(torch.is_grad_enabled())
    total = hidden.new_zeros((), dtype=torch.float32)
    for start in range(0, len(labels), chunk):
        sl = slice(start, start + chunk)
        logits = head(features[sl])
        value = F.cross_entropy(logits.float(), labels[sl], reduction="sum") / denominator
        total += value.detach()
        if torch.is_grad_enabled():
            value.backward()
        del logits, value
    if torch.is_grad_enabled():
        check(features.grad is not None, "Missing head gradient")
        hidden.backward(features.grad)
    return total


def batch_loss(
    model: object, data: Examples, ids: list[int], denominator: int, chunk: int
) -> torch.Tensor:
    samples = [data.sample(i) for i in ids]
    inputs = pad_sequence([x[:-1] for x in samples], batch_first=True, padding_value=0)
    # Right padding is in the causal future of every supervised position.
    with torch.autocast("cuda", dtype=torch.bfloat16, enabled=inputs.is_cuda):
        states = (
            model.get_base_model()
            .model(input_ids=inputs, use_cache=False, return_dict=True)
            .last_hidden_state
        )
    features = torch.cat(
        [
            states[j, data.left[i] - 1 : len(x) - 1]
            for j, (i, x) in enumerate(zip(ids, samples, strict=True))
        ]
    )
    labels = torch.cat([x[data.left[i] :] for i, x in zip(ids, samples, strict=True)])
    head = model.get_output_embeddings()
    return head_loss(head, features.to(head.weight.dtype), labels, denominator, chunk)
