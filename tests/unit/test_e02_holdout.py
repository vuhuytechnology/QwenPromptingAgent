"""CPU fixture unit tests for the E02 holdout evaluation runner."""

from __future__ import annotations

import hashlib
from types import SimpleNamespace

import torch
from scripts.evaluation.e02_holdout import (
    GEN_FIELDS,
    TF_FIELDS,
    action_qmark_ok,
    build_length_batches,
    normalized,
    parse_generated_sequence,
    score_sample_hidden,
    select_generation_groups,
)
from torch.nn import functional as F
from transformers.generation.logits_process import RepetitionPenaltyLogitsProcessor


class TinyCausalLM(torch.nn.Module):
    def __init__(self, vocab: int = 19, dim: int = 8) -> None:
        super().__init__()
        torch.manual_seed(42)
        self.embedding = torch.nn.Embedding(vocab, dim)
        self.head = torch.nn.Linear(dim, vocab, bias=False)

    def get_output_embeddings(self) -> torch.nn.Module:
        return self.head

    def get_base_model(self) -> TinyCausalLM:
        return self

    def model(self, input_ids: torch.Tensor, **kwargs: object) -> SimpleNamespace:
        return SimpleNamespace(last_hidden_state=self.embedding(input_ids).cumsum(dim=1))


def test_score_sample_hidden_matches_hf_repetition_penalty_and_chunks() -> None:
    torch.manual_seed(7)
    lm = TinyCausalLM(vocab=19, dim=8)
    # Include repeated tokens in prefix and repeated tokens in target + EOS=18
    prefix_ids = [2, 5, 2, 7, 5]
    target_ids = [3, 2, 9, 3, 9, 11, 18]
    seq = torch.tensor(prefix_ids + target_ids[:-1], dtype=torch.long)
    hidden = lm.model(seq[None, :]).last_hidden_state[0, len(prefix_ids) - 1 :]
    logits_full = lm.head(hidden).float()

    # Ground truth via HuggingFace RepetitionPenaltyLogitsProcessor step-by-step
    processor = RepetitionPenaltyLogitsProcessor(penalty=1.1)
    expected_nll = float(
        F.cross_entropy(logits_full, torch.tensor(target_ids), reduction="sum").item()
    )
    expected_raw = [int(logits_full[k].argmax().item()) for k in range(len(target_ids))]
    expected_pen = []
    for k in range(len(target_ids)):
        hist = torch.tensor([prefix_ids + target_ids[:k]], dtype=torch.long)
        adj = processor(hist, logits_full[k : k + 1].clone())
        expected_pen.append(int(adj.argmax(dim=-1).item()))

    for chunk in (1, 2, 3, 7, 128):
        out = score_sample_hidden(
            head=lm.head,
            hidden=hidden,
            prefix_ids=prefix_ids,
            target_ids=target_ids,
            penalty=1.1,
            chunk=chunk,
        )
        assert abs(out["nll_sum"] - expected_nll) < 1e-5
        assert out["raw_correct_tokens"] == sum(
            a == b for a, b in zip(expected_raw, target_ids, strict=True)
        )
        assert out["pen_correct_tokens"] == sum(
            a == b for a, b in zip(expected_pen, target_ids, strict=True)
        )
        assert out["raw_exact_match"] == int(expected_raw == target_ids)
        assert out["pen_exact_match"] == int(expected_pen == target_ids)
        assert out["raw_eos_correct"] == int(expected_raw[-1] == target_ids[-1])
        assert out["pen_eos_correct"] == int(expected_pen[-1] == target_ids[-1])


def test_parallel_penalized_exact_match_equals_autoregressive_greedy() -> None:
    torch.manual_seed(123)
    lm = TinyCausalLM(vocab=15, dim=6)
    prefix_ids = [1, 4, 1, 6]
    eos = 14
    processor = RepetitionPenaltyLogitsProcessor(penalty=1.1)

    # Autoregressively generate 5 tokens + force EOS as a synthetic target
    cur = list(prefix_ids)
    generated = []
    for _ in range(5):
        h = lm.model(torch.tensor([cur])).last_hidden_state[0, -1:]
        scores = processor(torch.tensor([cur]), lm.head(h).float())
        nxt = int(scores.argmax(dim=-1).item())
        generated.append(nxt)
        cur.append(nxt)
    # Check exact match when target equals greedy trace
    seq = torch.tensor(prefix_ids + generated[:-1], dtype=torch.long)
    hidden = lm.model(seq[None, :]).last_hidden_state[0, len(prefix_ids) - 1 :]
    ok = score_sample_hidden(lm.head, hidden, prefix_ids, generated, penalty=1.1, chunk=2)
    assert ok["pen_exact_match"] == 1
    assert ok["pen_first_mismatch"] == -1
    assert ok["pen_eos_correct"] == 1

    # Flip one token -> must fail exact match and report exact first mismatch index
    corrupted = list(generated)
    corrupted[2] = (corrupted[2] + 1) % 15
    seq_bad = torch.tensor(prefix_ids + corrupted[:-1], dtype=torch.long)
    hidden_bad = lm.model(seq_bad[None, :]).last_hidden_state[0, len(prefix_ids) - 1 :]
    bad = score_sample_hidden(lm.head, hidden_bad, prefix_ids, corrupted, penalty=1.1, chunk=2)
    assert bad["pen_exact_match"] == 0
    assert bad["pen_first_mismatch"] == 2
    assert eos != -1


def test_select_generation_groups_is_deterministic_and_balanced() -> None:
    domains = ("cybersecurity", "general", "machine_learning", "software_engineering")
    bands = ("short", "medium", "long", "extended")
    actions = ("rewrite", "clarify")
    index = {}
    for d in domains:
        for b in bands:
            for a in actions:
                for k in range(3):
                    gid = f"G-{d[0]}-{b[0]}-{a[0]}-{k}"
                    index[gid] = dict(
                        group_id=gid,
                        split="validation",
                        domain=d,
                        band=b,
                        action=a,
                        family_id=f"F-{k}",
                        block=f"B-{d[0]}-{k}",
                    )
    selected = select_generation_groups(index, "validation", seed=42)
    assert len(selected) == 32
    assert len({(s["domain"], s["band"], s["action"]) for s in selected}) == 32
    # Verify minimum SHA-256 property on one cell
    cell = selected[0]
    candidates = [
        r["group_id"]
        for r in index.values()
        if (r["domain"], r["band"], r["action"]) == (cell["domain"], cell["band"], cell["action"])
    ]
    expected_min = min(
        (hashlib.sha256(f"42|validation|{g}".encode()).hexdigest(), g) for g in candidates
    )
    assert (cell["selection_sha256"], cell["group_id"]) == expected_min


def test_parse_generated_sequence_and_action_qmark_and_privacy_fields() -> None:
    res = parse_generated_sequence(
        gen_raw=[10, 20, 151645, 151643, 151643],
        eos_ids={151645, 151643},
        target_ids=[10, 20, 151645],
        expected_eos_id=151645,
    )
    assert res["gen_exact_match"] == 1
    assert res["gen_eos_match"] == 1
    assert res["gen_stop_eos"] == 1
    assert res["gen_content_tokens"] == 2

    res_trunc = parse_generated_sequence(
        gen_raw=[10, 20, 30],
        eos_ids={151645, 151643},
        target_ids=[10, 20, 151645],
        expected_eos_id=151645,
    )
    assert res_trunc["gen_exact_match"] == 0
    assert res_trunc["gen_stop_eos"] == 0
    assert res_trunc["common_prefix_tokens"] == 2

    assert action_qmark_ok("Bạn cần định dạng nào?", "clarify") == (1, 1)
    assert action_qmark_ok("Viết lại yêu cầu.", "clarify") == (0, 0)
    assert action_qmark_ok("Viết lại yêu cầu.", "rewrite") == (0, 1)
    assert action_qmark_ok("Có thể sửa không?", "rewrite") == (1, 0)
    assert normalized("  Xin   Chào! ") == "xin chào"

    # Privacy guarantee: neither CSV schema may ever contain raw text columns
    forbidden = {"prompt", "target", "output", "response", "text", "answer"}
    assert not (forbidden & set(TF_FIELDS))
    assert not (forbidden & set(GEN_FIELDS))


def test_build_length_batches_respects_budget_and_covers_all_rows() -> None:
    lengths = [100, 500, 250, 240, 100, 600]
    batches = list(build_length_batches(lengths, max_rows=3, token_budget=1000))
    flat = [i for b in batches for i in b]
    assert sorted(flat) == list(range(len(lengths)))
    for b in batches:
        assert len(b) <= 3
        assert len(b) * max(lengths[i] for i in b) <= 1000


def test_evaluate_teacher_forced_right_padding_matches_batch_one() -> None:
    from scripts.evaluation.e02_holdout import evaluate_teacher_forced

    lm = TinyCausalLM(vocab=17, dim=6)
    records = [
        dict(
            row_idx=0,
            split="validation",
            group_id="G1",
            family_id="F1",
            block="B1",
            domain="general",
            band="short",
            action="rewrite",
            pattern_id="P1",
            lang="en",
            prefix_ids=[1, 2, 3],
            target_ids=[4, 5, 6, 16],
            target_ends_qmark=0,
            target_text_sha256="a",
        ),
        dict(
            row_idx=1,
            split="validation",
            group_id="G2",
            family_id="F2",
            block="B2",
            domain="general",
            band="medium",
            action="clarify",
            pattern_id="P2",
            lang="vi",
            prefix_ids=[2, 4, 6, 8, 10],
            target_ids=[1, 3, 5, 7, 9, 16],
            target_ends_qmark=1,
            target_text_sha256="b",
        ),
    ]
    rows_b1, sum_b1 = evaluate_teacher_forced(
        lm, records, "validation", "v1", max_rows=1, token_budget=64, head_chunk=2
    )
    rows_b2, sum_b2 = evaluate_teacher_forced(
        lm, records, "validation", "v1", max_rows=2, token_budget=64, head_chunk=2
    )
    assert abs(sum_b1["loss"] - sum_b2["loss"]) < 1e-6
    for r1, r2 in zip(rows_b1, rows_b2, strict=True):
        assert abs(r1["nll_sum"] - r2["nll_sum"]) < 1e-6
        assert r1["raw_correct_tokens"] == r2["raw_correct_tokens"]
        assert r1["pen_correct_tokens"] == r2["pen_correct_tokens"]
        assert r1["pen_exact_match"] == r2["pen_exact_match"]
        assert r1["pen_first_mismatch"] == r2["pen_first_mismatch"]


def test_stratified_block_bootstrap_and_diagnostics() -> None:
    from scripts.evaluation.e02_holdout_analyze import (
        DOMAINS,
        error_diagnostics,
        summarize_macro_domain_lang,
        summarize_slice,
    )

    paired = []
    idx = 0
    for d in DOMAINS:
        for b_num in range(2):
            block = f"B-{d}-{b_num}"
            gid = f"G-{d}-{b_num}"
            for lang in ("vi", "en"):
                v1_em = 1 if (b_num == 0 and lang == "en") else 0
                v2_em = 1 if (b_num == 0) else 0
                paired.append(
                    dict(
                        row_idx=idx,
                        split="validation",
                        group_id=gid,
                        family_id=f"F-{d}-{b_num}",
                        block=block,
                        domain=d,
                        band="short",
                        action="rewrite",
                        pattern_id="R001",
                        lang=lang,
                        prefix_tokens=20,
                        target_tokens=10,
                        target_ends_qmark=0,
                        v1_nll=1.0,
                        v2_nll=0.5,
                        v1_raw_tok=8,
                        v2_raw_tok=9,
                        v1_pen_tok=8,
                        v2_pen_tok=9,
                        v1_raw_em=v1_em,
                        v2_raw_em=v2_em,
                        v1_pen_em=v1_em,
                        v2_pen_em=v2_em,
                        v1_raw_eos=1,
                        v2_raw_eos=1,
                        v1_pen_eos=1,
                        v2_pen_eos=1,
                        v1_pen_mismatch=-1 if v1_em else 0,
                        v2_pen_mismatch=-1 if v2_em else 9,
                        v1_raw_mismatch=-1 if v1_em else 0,
                        v2_raw_mismatch=-1 if v2_em else 9,
                    )
                )
                idx += 1

    s1 = summarize_slice(paired, "overall", "micro", draws=500, seed=42)
    s2 = summarize_slice(paired, "overall", "micro", draws=500, seed=42)
    assert s1["ci95_delta_pen_em_pp"] == s2["ci95_delta_pen_em_pp"]
    assert abs(s1["v1_loss"] - 0.1) < 1e-9
    assert abs(s1["v2_loss"] - 0.05) < 1e-9
    assert s1["gain_v1_to_v2"] == 4 and s1["loss_v1_to_v2"] == 0
    assert abs(s1["delta_pen_em_pp"] - 25.0) < 1e-9

    macro = summarize_macro_domain_lang(paired, draws=500, seed=42)
    assert abs(macro["delta_pen_em_pp"] - 25.0) < 1e-9
    assert abs(macro["delta_loss"] - (-0.05)) < 1e-9

    diag = error_diagnostics(paired)
    assert diag["v2"]["mismatch_buckets"]["eos_only"] == 8
    assert diag["v2"]["bilingual_pair_consistency"]["both_pass"] == 4


