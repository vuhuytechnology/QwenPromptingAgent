"""In-memory checks on synthetic data only."""

import pytest
import torch
from scripts.evaluation.penalty_generation import FACTORS, GroupPenalties, signals
from transformers import RepetitionPenaltyLogitsProcessor


@pytest.mark.parametrize("batch", [1, 8])
def test_penalties_have_independent_histories(batch: int) -> None:
    ids = torch.randint(0, 12, (3 * batch, 9), generator=torch.Generator().manual_seed(4))
    scores = torch.randn((3 * batch, 12), generator=torch.Generator().manual_seed(9))
    expected = torch.cat(
        [
            RepetitionPenaltyLogitsProcessor(x)(i.clone(), s.clone())
            for x, i, s in zip(FACTORS, ids.chunk(3), scores.chunk(3), strict=True)
        ]
    )
    actual = GroupPenalties()(ids, scores.clone())
    assert torch.equal(actual, expected)


def test_alerts_distinguish_reference_versus_novel_repetition() -> None:
    s = "Trả 20 món trước 7 giờ."
    v = signals(s, s, "Trả 20 món trước 8 giờ. Trả 20 món trước 8 giờ.", "rewrite")
    assert all(v[k] for k in ("numeric", "added", "missing", "sentence", "repeat4"))
    t = "Thử lại thử lại thử lại?"
    assert signals(s, s, t, "rewrite")["loop"]
    clean = signals(t, t, t, "clarify")
    assert not any(clean[k] for k in ("loop", "sentence", "q_error", "repeat4", "missing", "added"))
    assert clean["text_match"]


@torch.inference_mode()
def test_grouped_generation_matches_separate_hf_processors() -> None:
    from transformers import LogitsProcessorList, Qwen2Config, Qwen2ForCausalLM

    with torch.random.fork_rng(devices=[]):
        torch.random.default_generator.manual_seed(34)
        model = Qwen2ForCausalLM(
            Qwen2Config(
                vocab_size=40,
                hidden_size=32,
                num_hidden_layers=2,
                num_attention_heads=4,
                intermediate_size=64,
                num_key_value_heads=2,
                eos_token_id=39,
                pad_token_id=0,
                max_position_embeddings=64,
            )
        ).eval()
    ids = torch.tensor([[0, 0, 3, 2, 3, 5], [5, 4, 3, 7, 7, 7]])
    mask = ids.ne(0).long()
    x = ids.repeat(3, 1)
    options = dict(
        input_ids=x,
        attention_mask=mask.repeat(3, 1),
        do_sample=False,
        min_new_tokens=8,
        max_new_tokens=8,
    )
    out = model.generate(**options, logits_processor=LogitsProcessorList([GroupPenalties()]))
    for k, factor in enumerate(FACTORS):
        separate = model.generate(**options, repetition_penalty=factor)
        assert torch.equal(out[k * 2 : k * 2 + 2], separate[k * 2 : k * 2 + 2])


def test_paired_does_not_count_translation_as_independent_block() -> None:
    from scripts.evaluation.score_penalty_generation import paired

    pairs = [
        {
            1.1: dict(exact=a, digest=str(a)),
            1.0: dict(exact=b, digest=str(b)),
            "domain": "general",
            "block": "shared",
        }
        for a, b in [(0, 1), (1, 0)]
    ]
    result = paired(pairs, 1.0)
    assert result["changed"] == 2
    assert result["gains"] == result["losses"] == 1
    assert result["ci975"] == [0.0, 0.0]
