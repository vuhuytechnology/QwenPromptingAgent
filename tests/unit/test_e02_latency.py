"""Synthetic CPU-only checks for E02 latency gates, token accounting and cache reuse."""

import json
from unittest.mock import patch

import pytest
import torch
from scripts.inference.e02_latency import epoch_ready
from transformers import Qwen2Config, Qwen2ForCausalLM

from domainprompt.inference.e02_eval import compare, distribution
from domainprompt.inference.e02_runtime import StaticGreedy, TokenClock


def test_content_token_clock_ignores_prompt_and_eos() -> None:
    clock = TokenClock([9])
    with patch("time.perf_counter_ns", side_effect=[1_000_000, 3_000_000, 4_000_000]):
        clock.put(torch.tensor([[3, 4]]))
        for t in (5, 6, 9):
            clock.put(torch.tensor([t]))
    stats = clock.metrics(0, 5_000_000)
    assert clock.output == [5, 6]
    assert [stats[k] for k in ("ttft_ms", "tpot_ms", "tps", "e2e_ms")] == [1.0, 2.0, 400.0, 5.0]
    assert stats["eos"] == 9


def test_no_artificial_zero_tpot() -> None:
    clock = TokenClock([9])
    assert clock.metrics(0, 1)["ttft_ms"] is None
    clock.accept(1)
    assert clock.metrics(0, 1)["tpot_ms"] is None
    assert distribution([None, 2, 3, 4]) == dict(n=3, mean=3, p50=3, p95=4)


def test_guard_against_changed_output_or_incomplete_comparison() -> None:
    modes = ["generate", "eager", "graph"]
    rows = [
        dict(
            mode=m,
            case="one",
            repeat=0,
            e2e_ms=t,
            output_tokens=2,
            input_tokens=4,
            ttft_ms=1,
            tpot_ms=2,
            tps=2000 / t,
            stop="eos",
            eos=9,
            digest=d,
        )
        for m, t, d in zip(modes, [10, 8, 4], ["a", "a", "b"], strict=True)
    ]
    assert compare(rows, modes)["selected"] == "eager"
    rows[2]["digest"] = "a"
    assert compare(rows, modes)["selected"] == "graph"
    rows[0]["case"] = "different"
    with pytest.raises(ValueError, match="Unpaired"):
        compare(rows, modes)


def test_no_benchmark_while_training_or_incomplete(tmp_path) -> None:
    state = dict(status="paused", pid=12345, created=0, step=1484, last_checkpoint=1484, seen=23742)
    (tmp_path / "progress.json").write_text(json.dumps(state))
    with patch("scripts.inference.e02_latency.psutil.Process") as proc:
        proc.return_value.create_time.return_value = 0
        assert not epoch_ready(tmp_path)
        proc.return_value.create_time.return_value = 100
        with pytest.raises(ValueError, match="did not finish"):
            epoch_ready(tmp_path)
        (tmp_path / "epoch1.md").touch()
        assert epoch_ready(tmp_path)


@torch.inference_mode()
def test_static_kv_parity_across_sizes_and_after_longer_request() -> None:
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
    fast = StaticGreedy(model, [8, 16], 28, 1.1)
    for n in (5, 11, 8, 16, 4):
        ids = torch.arange(2, n + 2)[None, :]
        expected = model.generate(ids, do_sample=False, repetition_penalty=1.1, max_new_tokens=12)
        clock = TokenClock([39])
        fast.run(ids, 12, clock, False)
        assert expected[0, n:].tolist() == clock.output + ([39] if clock.eos else [])
    with pytest.raises(ValueError, match="Token budget"):
        fast.run(torch.ones(1, 17, dtype=torch.long), 12, clock, False)
