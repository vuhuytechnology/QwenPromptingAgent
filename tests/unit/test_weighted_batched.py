"""CPU unit tests for token/row-weighted chunked completion loss."""

import json
from pathlib import Path
from types import SimpleNamespace

import torch
import torch.nn as nn

from domainprompt.training.batched import batch_loss
from domainprompt.training.weighted_batched import compute_effective_weights, weighted_batch_loss


class DummyBackbone(nn.Module):
    def __init__(self, vocab: int, dim: int) -> None:
        super().__init__()
        self.emb = nn.Embedding(vocab, dim)
        self.proj = nn.Linear(dim, dim, bias=False)

    def forward(self, input_ids: torch.Tensor, use_cache: bool = False, return_dict: bool = True):
        h = torch.tanh(self.proj(self.emb(input_ids)))
        return SimpleNamespace(last_hidden_state=h)


class DummyCausalLM(nn.Module):
    def __init__(self, vocab: int = 32, dim: int = 16) -> None:
        super().__init__()
        self.backbone = DummyBackbone(vocab, dim)
        self.head = nn.Linear(dim, vocab, bias=False)

    def get_base_model(self) -> SimpleNamespace:
        return SimpleNamespace(model=self.backbone)

    def get_output_embeddings(self) -> nn.Module:
        return self.head


class DummyData:
    def __init__(self, seqs: list[torch.Tensor], lefts: list[int]) -> None:
        self.seqs = seqs
        self.left = lefts
        self.offset = [0]
        for s in seqs:
            self.offset.append(self.offset[-1] + len(s))

    def target_size(self, i: int) -> int:
        return len(self.seqs[i]) - self.left[i]

    def sample(self, i: int) -> torch.Tensor:
        return self.seqs[i]


def _make_fixture() -> tuple[DummyData, dict[int, float]]:
    gen = torch.Generator().manual_seed(123)
    lengths = [(5, 4), (7, 6), (4, 9), (6, 3), (8, 5), (5, 7)]
    seqs = [torch.randint(1, 32, (p + t,), generator=gen, dtype=torch.long) for p, t in lengths]
    lefts = [p for p, _ in lengths]
    row_weights = {0: 3.08, 1: 1.0, 2: 3.08, 3: 1.0, 4: 1.0, 5: 3.08}
    return DummyData(seqs, lefts), row_weights


def test_unit_weights_match_batched_loss_and_grads() -> None:
    data, _ = _make_fixture()
    ids = [0, 1, 2, 3, 4, 5]
    total_toks = sum(data.target_size(i) for i in ids)
    ones = {i: 1.0 for i in ids}

    torch.manual_seed(7)
    m_ref = DummyCausalLM()
    torch.manual_seed(7)
    m_new = DummyCausalLM()

    l_ref = batch_loss(m_ref, data, ids, total_toks, chunk=3)
    l_new = weighted_batch_loss(m_new, data, ids, ones, float(total_toks), chunk=3)
    assert abs(float(l_ref.item()) - float(l_new.item())) <= 1e-6

    for (n1, p1), (n2, p2) in zip(m_ref.named_parameters(), m_new.named_parameters(), strict=True):
        assert n1 == n2
        assert p1.grad is not None and p2.grad is not None
        assert float((p1.grad - p2.grad).abs().max().item()) <= 1e-6


def test_weighted_microbatch_accumulation_invariance() -> None:
    data, row_weights = _make_fixture()
    ids = [0, 1, 2, 3, 4, 5]
    denom = sum(row_weights[i] * data.target_size(i) for i in ids)

    runs = []
    for splits in ([ids], [[0, 1, 2], [3, 4, 5]], [[i] for i in ids]):
        torch.manual_seed(11)
        m = DummyCausalLM()
        tot_loss = 0.0
        for sub in splits:
            tot_loss += float(weighted_batch_loss(m, data, sub, row_weights, denom, chunk=3).item())
        grads = {n: p.grad.detach().clone() for n, p in m.named_parameters()}
        runs.append((tot_loss, grads))

    ref_loss, ref_grads = runs[0]
    for cur_loss, cur_grads in runs[1:]:
        assert abs(ref_loss - cur_loss) <= 1e-6
        for name in ref_grads:
            assert float((ref_grads[name] - cur_grads[name]).abs().max().item()) <= 1e-6


def test_effective_weights_exact_pilot_data() -> None:
    path = Path("experiments/E02_sft_qlora/implicit_sft_pilot_v1/data/train_mixed.jsonl")
    if not path.exists():
        return
    rows = [json.loads(line) for line in path.read_text("utf-8").splitlines() if line.strip()]
    assert len(rows) == 640
    groups_list = ["replay" if r["source"] != "implicit_pilot_new" else r["state"] for r in rows]
    # Use word-length proxy to test mechanics without loading tokenizer on CPU
    counts = [10 if g == "missing" else (12 if g == "sufficient" else 35) for g in groups_list]
    order = torch.randperm(640, generator=torch.Generator().manual_seed(42)).tolist()
    res = compute_effective_weights(counts, groups_list, order, 8, missing_weight=3.08)
    assert res["steps"] == 80
    assert res["zero_missing_steps"] == 8
    assert res["weighted_corpus_shares"]["missing"] > res["raw_corpus_shares"]["missing"]
    # Also verify exact token arithmetic from locked numbers
    res_exact = compute_effective_weights(
        [4204, 5844, 32994],
        ["missing", "sufficient", "replay"],
        [0, 1, 2],
        effective_batch=3,
        missing_weight=3.08,
    )
    assert res_exact["raw_corpus_total"] == 43042
    assert abs(res_exact["weighted_corpus_shares"]["missing"] - 0.250034) < 1e-4
