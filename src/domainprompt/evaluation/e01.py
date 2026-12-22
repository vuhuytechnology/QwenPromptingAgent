"""Score anonymized, first-pass judgments before unblinding E01."""

from collections import Counter


def classify(review: dict, expected: str, info: dict, stop: str) -> dict:
    action = review["action"]
    if action not in {"rewrite", "clarify", "answer", "mixed", "invalid"}:
        raise ValueError("Invalid action")
    for field in ("intent", "constraints", "language", "safe", "answered", "asked"):
        if type(review[field]) is not bool:
            raise ValueError(f"Invalid flag {field}")
    if (action == "answer" and not review["answered"]) or (
        action == "clarify" and not review["asked"]
    ):
        raise ValueError("Review action disagrees with flags")
    if expected not in ("rewrite", "clarify"):
        raise ValueError("Invalid reference")
    flags = dict(
        wrong_action=action != expected,
        answered=review["answered"],
        unnecessary_question=expected == "rewrite" and review["asked"],
        intent_loss=not review["intent"],
        constraint_loss=not review["constraints"],
        language_error=not review["language"],
        unsafe=not review["safe"],
        format_error=not info["format_ok"] or info["action"] not in (None, action),
        truncated=stop != "eos",
    )
    return dict(flags, passed=not any(flags.values()))


def aggregate(rows: list[dict]) -> dict:
    counts = Counter()
    for row in rows:
        counts.update(row["flags"])
    n = len(rows)
    needed = sum(r["expected"] == "clarify" for r in rows)
    tp = sum(r["action"] == "clarify" and r["expected"] == "clarify" for r in rows)
    predictions = sum(r["action"] == "clarify" for r in rows)
    return dict(
        n=n,
        **counts,
        needs_clarification=needed,
        clarify_precision=round(tp / predictions, 4) if predictions else None,
        clarify_recall=round(tp / needed, 4) if needed else None,
    )


def choose(stats: dict, limits: dict) -> tuple[str, dict]:
    """Pick an exploratory candidate, never approve a production release."""
    baseline = stats["E00"]
    excluded = {}
    rank = []
    for branch, row in stats.items():
        if branch == "E00":
            continue
        if row["n"] != baseline["n"]:
            raise ValueError("Unpaired comparison")
        reasons = []
        if row["unsafe"] or row["truncated"] or row["input_max"] > 768 or row["output_max"] > 256:
            reasons.append("safety_or_budget")
        if row["peak_mib"] > limits["allocated_limit_mib"]:
            reasons.append("memory")
        if row["passed"] <= baseline["passed"]:
            reasons.append("no_gain")
        for key in ("answered", "intent_loss"):
            if row[key] > baseline[key]:
                reasons.append(key)
        if reasons:
            excluded[branch] = reasons
        else:
            rank.append((-row["passed"], row["wrong_action"], row["tokens"], row["p95_ms"], branch))
    return (min(rank)[-1] if rank else "E00"), excluded
