"""Verify shifted completion gradients with CPU fixtures only."""

from types import SimpleNamespace

import torch
from torch.nn import functional as F

from domainprompt.training.batched import batch_loss, groups


class TinyData:
    left = [2, 1, 3]
    offset = [0, 5, 8, 14]

    def sample(self, i: int) -> torch.Tensor:
        return torch.tensor([[1, 3, 2, 5, 6], [2, 4, 6], [1, 2, 1, 5, 4, 6]][i])


class TinyModel(torch.nn.Module):
    def __init__(self):
        super().__init__()
        self.embedding = torch.nn.Embedding(7, 4)
        self.head = torch.nn.Linear(4, 7, bias=False).requires_grad_(False)

    def get_output_embeddings(self):
        return self.head

    def get_base_model(self):
        return self

    def model(self, input_ids, **kwargs):
        return SimpleNamespace(last_hidden_state=self.embedding(input_ids).cumsum(dim=1))


def test_budget_preserves_rows_and_bounds_padding() -> None:
    assert list(groups(TinyData(), [0, 1, 2], 2, 8)) == [[2], [0, 1]]


def test_shifted_loss_and_decoder_gradient_include_eos_exclude_padding() -> None:
    model = TinyModel()
    data = TinyData()
    expected = torch.zeros(())
    for i, start in enumerate(data.left):
        row = data.sample(i)
        states = model.embedding(row[:-1]).cumsum(dim=0)
        expected += (
            F.cross_entropy(model.head(states[start - 1 :]), row[start:], reduction="sum") / 8
        )
    expected.backward()
    grad = model.embedding.weight.grad.clone()
    model.zero_grad(set_to_none=True)
    result = sum(batch_loss(model, data, ids, 8, 2) for ids in groups(data, [0, 1, 2], 2, 8))
    torch.testing.assert_close(result, expected.detach())
    torch.testing.assert_close(model.embedding.weight.grad, grad)
    assert model.head.weight.grad is None
    with torch.no_grad():
        torch.testing.assert_close(batch_loss(model, data, [0, 1, 2], 8, 3), result)
