"""Exact input-length prefill checks with synthetic CPU logits."""

import pytest
import torch
from scripts.inference.check_prefill import Unpadded
from transformers import Qwen2Config, Qwen2ForCausalLM

from domainprompt.inference.e02_runtime import TokenClock


@torch.inference_mode()
def test_unpadded_greedy_reuses_cache_and_respects_limit() -> None:
    with torch.random.fork_rng(devices=[]):
        torch.random.default_generator.manual_seed(42)
        model = Qwen2ForCausalLM(
            Qwen2Config(
                vocab_size=40,
                hidden_size=32,
                num_hidden_layers=2,
                num_attention_heads=4,
                num_key_value_heads=2,
                intermediate_size=64,
                max_position_embeddings=128,
                eos_token_id=39,
                pad_token_id=0,
            )
        ).eval()
    engine = Unpadded(model, [], 28, 1.1)
    for n, limit in [(15, 12), (5, 1), (6, 12), (16, 12), (7, 5)]:
        ids = torch.arange(2, n + 2)[None, :]
        reference = model.generate(
            ids, do_sample=False, repetition_penalty=1.1, max_new_tokens=limit
        )
        clock = TokenClock([39])
        engine.run(ids, limit, clock, False)
        assert reference[0, n:].tolist() == clock.output + ([39] if clock.eos else [])
    for n, limit in [(17, 12), (4, 0), (1, 2)]:
        with pytest.raises(ValueError, match="Token budget"):
            engine.run(torch.ones(1, n, dtype=torch.long), limit, TokenClock([39]), False)


def test_unpadded_stops_on_prefill_eos() -> None:
    engine = object.__new__(Unpadded)
    engine.history = torch.zeros((1, 12), dtype=torch.long)
    engine.pos = torch.zeros(1, dtype=torch.long)
    engine.forward = lambda size: torch.tensor([39])
    clock = TokenClock([39])
    engine.run(torch.tensor([[4, 2, 6]]), 5, clock, True)
    assert not clock.output and clock.eos == 39
