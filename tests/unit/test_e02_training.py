"""Small CPU-only tests with invented records and a synthetic token vocabulary."""

from collections import Counter
from types import SimpleNamespace

import pytest
import torch
from scripts.data.split_e02 import assign, block
from scripts.training.e02 import rate

from domainprompt.training.inputs import suffix
from domainprompt.training.qlora import Examples, completion_loss


def test_same_context_and_language_variants_are_indivisible() -> None:
    assert block("C3-access-07") == block("C3-drill-07")
    assert block("M3-serving-07") != block("C3-drill-07")
    groups = {
        f"family_{i}": [dict(group_id=f"ID-{i}", band="long", action="rewrite")] * 2
        for i in range(20)
    }
    a = assign(groups, 42)
    assert a == assign(dict(reversed(list(groups.items()))), 42)
    assert Counter(a.values()) == {"train": 16, "validation": 2, "test": 2}


def test_train_loader_denies_sealed_part_before_io() -> None:
    with pytest.raises(ValueError, match="Only internal"):
        Examples("test", {})


def test_suffix_has_one_eos_without_chat_separator() -> None:
    assert suffix([4, 1], [4, 1, 7, 6, 0, 8], 0) == [7, 6, 0]
    for invalid in ([4, 2, 6, 0], [4, 1, 0], [4, 1, 6], [4, 1, 6, 0, 0], [4, 1] + [6] * 256 + [0]):
        with pytest.raises(ValueError):
            suffix([4, 1], invalid, 0)


@pytest.mark.parametrize("n", [2, 5])
def test_completion_gradient_equals_full_causal_mask(n: int) -> None:
    ids = torch.tensor([1, 2, 3, 4, 5, 6, 0])
    logits = torch.randn(
        1, len(ids) - 1, 9, generator=torch.Generator().manual_seed(42), requires_grad=True
    )

    def model(input_ids: torch.Tensor, use_cache: bool, logits_to_keep: int) -> object:
        assert not use_cache
        assert torch.equal(input_ids[0], ids[:-1])
        return SimpleNamespace(logits=logits[:, -logits_to_keep:, :])

    actual = completion_loss(model, ids, n)
    masked = ids.clone()
    masked[:-n] = -100
    expected = torch.nn.functional.cross_entropy(
        logits[0], masked[1:], ignore_index=-100, reduction="sum"
    )
    torch.testing.assert_close(actual, expected)
    g1 = torch.autograd.grad(actual, logits)[0]
    g2 = torch.autograd.grad(expected, logits)[0]
    torch.testing.assert_close(g1, g2)
    assert not torch.count_nonzero(g1[0, :-n])
    assert torch.count_nonzero(g1[0, -1])


def test_lr_increases_then_anneals() -> None:
    values = [rate(i, 100, 3, 2e-4) for i in range(1, 101)]
    assert 0 < values[0] < values[1] < values[2] == 2e-4
    assert values[2:] == sorted(values[2:], reverse=True)
    assert values[-1] == 0
