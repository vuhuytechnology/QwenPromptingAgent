"""One E02 graph per adapter state. E03 references are optional, never executable."""

import hashlib
import json
import time
from typing import Any

from domainprompt.retrieval.context import compose
from domainprompt.retrieval.e03 import accept, clean, search
from domainprompt.training.inputs import check


def select_context(tok: Any, system: str, prompt: str, refs: list[dict]) -> tuple:
    if len(refs) > 1:
        return compose(tok, system, prompt, []), "conflict"
    if refs:
        try:
            clean(refs[0]["text"])
        except ValueError:
            return compose(tok, system, prompt, []), "unsafe"
    chat = compose(tok, system, prompt, refs)
    return chat, "used" if chat[1] else ("excluded" if refs else "no_hit")


def retrieve(bundle: tuple, prompt: str) -> tuple[list, str]:
    enc, index, parts, policy, by_id = bundle
    if len(enc.tok.encode("query: " + prompt)) > 512:
        return [], "query_limit"
    hits = search(index, parts, enc.encode([prompt]))
    return [by_id[k] for k in accept(hits, policy)], ""


def request(engine: Any, prompt: str, bundle: tuple | None, *, strict: bool = True) -> tuple:
    start = time.perf_counter_ns()
    tok, system = engine.tok, engine.system
    plain = compose(tok, system, prompt, [])
    chat, used, count, context = plain
    status = "off"
    elapsed = 0.0
    if bundle is not None:
        before = time.perf_counter_ns()
        try:
            refs, reason = retrieve(bundle, prompt)
        except MemoryError:
            raise
        except (ValueError, RuntimeError, KeyError, OSError) as exc:
            if strict:
                raise
            # CUDA OOM is a RuntimeError. Never hide it behind an E02 response.
            from torch import OutOfMemoryError

            if isinstance(exc, OutOfMemoryError):
                raise
            refs, reason = [], "retrieval_error"
        elapsed = (time.perf_counter_ns() - before) / 1e6
        if refs:
            (chat, used, count, context), status = select_context(tok, system, prompt, refs)
        else:
            status = reason or "no_hit"

    # Engine.request renders two chat turns. Keep the previous system text across requests.
    engine.system = chat[0]["content"]
    try:
        ready = time.perf_counter_ns()
        text, metrics = engine.request(chat[1]["content"], "graph")
        end = time.perf_counter_ns()
    finally:
        engine.system = system
    check(metrics["input_tokens"] == count, "Rendering changed")
    if metrics["ttft_ms"] is not None:
        metrics["ttft_ms"] += (ready - start) / 1e6
    metrics["e2e_ms"] = (end - start) / 1e6
    metrics["tps"] = metrics["output_tokens"] * 1000 / metrics["e2e_ms"]
    key = hashlib.sha256(json.dumps(chat, ensure_ascii=False).encode()).hexdigest()
    metrics.update(key=key, context=context, used=used, status=status, retrieval_ms=elapsed)
    return text, metrics
