"""Right-padded causal Qwen batches with token/row-weighted, chunked completion loss."""

from collections.abc import Sequence

import torch
from torch.nn import functional as F
from torch.nn.utils.rnn import pad_sequence

from domainprompt.training.inputs import check
from domainprompt.training.qlora import Examples


def weighted_head_loss(
    head: torch.nn.Module,
    hidden: torch.Tensor,
    labels: torch.Tensor,
    token_weights: torch.Tensor,
    denominator: float,
    chunk: int,
) -> torch.Tensor:
    """Compute weighted cross-entropy summed over tokens and divided by step denominator."""
    check(denominator > 0.0, "Weighted denominator must be positive")
    check(len(labels) == len(token_weights), "Weights and labels length mismatch")
    features = hidden.detach().requires_grad_(torch.is_grad_enabled())
    total = hidden.new_zeros((), dtype=torch.float32)
    weights_f = token_weights.to(device=hidden.device, dtype=torch.float32)
    for start in range(0, len(labels), chunk):
        sl = slice(start, start + chunk)
        logits = head(features[sl])
        per_tok = F.cross_entropy(logits.float(), labels[sl], reduction="none")
        value = (per_tok * weights_f[sl]).sum() / denominator
        total += value.detach()
        if torch.is_grad_enabled():
            value.backward()
        del logits, per_tok, value
    if torch.is_grad_enabled():
        check(features.grad is not None, "Missing head gradient")
        hidden.backward(features.grad)
    return total


def weighted_batch_loss(
    model: object,
    data: Examples,
    ids: Sequence[int],
    row_weights: dict[int, float],
    denominator: float,
    chunk: int,
) -> torch.Tensor:
    """Compute chunked weighted completion loss for a microbatch using a shared step denominator."""
    samples = [data.sample(i) for i in ids]
    inputs = pad_sequence([x[:-1] for x in samples], batch_first=True, padding_value=0)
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
    tok_w_parts = [
        torch.full(
            (len(x) - data.left[i],),
            float(row_weights[i]),
            dtype=torch.float32,
            device=labels.device,
        )
        for i, x in zip(ids, samples, strict=True)
    ]
    token_weights = torch.cat(tok_w_parts)
    head = model.get_output_embeddings()
    return weighted_head_loss(
        head, features.to(head.weight.dtype), labels, token_weights, denominator, chunk
    )


def compute_effective_weights(
    tok_counts: Sequence[int],
    groups_list: Sequence[str],
    order: Sequence[int],
    effective_batch: int,
    missing_weight: float,
) -> dict:
    """Compute exact corpus-level and per-optimizer-step weighted target-token shares."""
    check(len(tok_counts) == len(groups_list), "Length mismatch")
    check(missing_weight > 0.0, "missing_weight must be positive")
    check(len(order) % effective_batch == 0, "order must divide evenly by effective_batch")

    def weight_of(g: str) -> float:
        return missing_weight if g == "missing" else 1.0

    raw_tot: dict[str, int] = {"missing": 0, "sufficient": 0, "replay": 0}
    w_tot: dict[str, float] = {"missing": 0.0, "sufficient": 0.0, "replay": 0.0}
    for t, g in zip(tok_counts, groups_list, strict=True):
        raw_tot[g] += t
        w_tot[g] += weight_of(g) * t

    raw_sum = sum(raw_tot.values())
    w_sum = sum(w_tot.values())
    step_shares: dict[str, list[float]] = {"missing": [], "sufficient": [], "replay": []}
    zero_missing_steps = 0
    steps = len(order) // effective_batch
    for s in range(steps):
        b_ids = order[s * effective_batch : (s + 1) * effective_batch]
        step_w: dict[str, float] = {"missing": 0.0, "sufficient": 0.0, "replay": 0.0}
        for i in b_ids:
            g = groups_list[i]
            step_w[g] += weight_of(g) * tok_counts[i]
        denom = sum(step_w.values())
        if step_w["missing"] == 0.0:
            zero_missing_steps += 1
        for k in step_shares:
            step_shares[k].append(step_w[k] / denom)

    def stats(vals: list[float]) -> dict[str, float]:
        sv = sorted(vals)
        return dict(
            mean=sum(vals) / len(vals),
            median=sv[len(sv) // 2],
            min=sv[0],
            max=sv[-1],
        )

    return dict(
        missing_weight=missing_weight,
        raw_corpus_tokens=raw_tot,
        raw_corpus_total=raw_sum,
        raw_corpus_shares={k: v / raw_sum for k, v in raw_tot.items()},
        weighted_corpus_tokens=w_tot,
        weighted_corpus_total=w_sum,
        weighted_corpus_shares={k: v / w_sum for k, v in w_tot.items()},
        steps=steps,
        zero_missing_steps=zero_missing_steps,
        per_step_shares={k: stats(v) for k, v in step_shares.items()},
    )
