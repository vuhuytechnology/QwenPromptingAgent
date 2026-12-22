"""Batch-one greedy Qwen2 inference. One worker owns one engine, cache and stream."""

import hashlib
import json
import time
from collections.abc import Callable
from pathlib import Path
from typing import Any

import torch
from transformers import GenerationConfig, StaticCache

from domainprompt.training.inputs import BASE, check


class PromptCache(StaticCache):
    def update(self, key_states, value_states, layer_idx, cache_kwargs=None):
        keys, values = super().update(key_states, value_states, layer_idx, cache_kwargs)
        if key_states.shape[-2] > 1:
            # Full prefill starts at 0. SDPA needs only the causal prompt, not unused slots.
            return key_states, value_states
        return keys, values


def load(adapter: Path) -> tuple:
    from peft import PeftModel
    from transformers import AutoModelForCausalLM, AutoTokenizer

    tok = AutoTokenizer.from_pretrained(BASE, local_files_only=True, trust_remote_code=False)
    base = AutoModelForCausalLM.from_pretrained(
        BASE,
        dtype=torch.bfloat16,
        attn_implementation="sdpa",
        device_map={"": 0},
        local_files_only=True,
        trust_remote_code=False,
        use_safetensors=True,
    )
    model = PeftModel.from_pretrained(base, adapter, local_files_only=True, is_trainable=False)
    model.eval()
    check(
        model.config.model_type == "qwen2" and not base.model.has_sliding_layers,
        "Expected Qwen2 full attention",
    )
    check(all(p.is_cuda for p in model.parameters()), "Unexpected offload")
    check(sum("lora_B" in k for k, _ in model.named_parameters()) == 112, "LoRA count")
    return tok, model


class TokenClock:
    """Transformers first passes the whole prompt. Later callbacks carry one CPU token."""

    def __init__(self, stop: list[int]) -> None:
        self.stop = stop
        self.output: list[int] = []
        self.times: list[int] = []
        self.prompt = True
        self.eos = None

    def put(self, value: torch.Tensor) -> None:
        if self.prompt:
            self.prompt = False
            return
        self.accept(value.item())

    def accept(self, token: int) -> bool:
        at = time.perf_counter_ns()
        if token in self.stop:
            self.eos = token
            return False
        self.output.append(token)
        self.times.append(at)
        return True

    def end(self) -> None:
        pass

    def metrics(self, start: int, end: int) -> dict:
        n = len(self.output)
        duration = (end - start) / 1e6
        return dict(
            output_tokens=n,
            eos=self.eos,
            stop="length" if self.eos is None else "eos",
            ttft_ms=(self.times[0] - start) / 1e6 if n else None,
            tpot_ms=(self.times[-1] - self.times[0]) / 1e6 / (n - 1) if n > 1 else None,
            tps=n * 1000 / duration,
            e2e_ms=duration,
            digest=hashlib.sha256(json.dumps(self.output).encode()).hexdigest(),
        )


def penalize(logits: torch.Tensor, history: torch.Tensor, penalty: float) -> torch.Tensor:
    # Same sign rule and prompt-inclusive repetition penalty as Transformers greedy search.
    scores = logits.float()
    previous = scores.gather(1, history)
    adjusted = torch.where(previous < 0, previous * penalty, previous / penalty)
    return scores.scatter(1, history, adjusted).argmax(-1, keepdim=True)


class StaticGreedy:
    def __init__(self, lm: Any, buckets: list[int], capacity: int, penalty: float) -> None:
        self.lm = lm
        self.buckets = buckets
        self.penalty = penalty
        self.cache = PromptCache(config=lm.config, max_cache_len=capacity)
        device = lm.device
        self.history = torch.zeros((1, capacity), dtype=torch.long, device=device)
        self.positions = torch.arange(capacity, device=device)
        self.pos = torch.zeros(1, dtype=torch.long, device=device)
        self.graphs: dict[int, tuple] = {}

    def forward(self, size: int) -> torch.Tensor:
        if size == 1:
            x = self.history.index_select(1, self.pos)
            positions = self.pos
            # Previously used slots beyond the current prefix are always masked.
            mask = (self.positions <= self.pos)[None, None, None, :]
            keep = 1
        else:
            x = self.history[:, :size]
            positions = self.positions[:size]
            mask = None
            keep = self.pos
        out = self.lm(
            input_ids=x,
            attention_mask={"full_attention": mask},
            position_ids=positions[None, :],
            cache_position=positions,
            past_key_values=self.cache,
            use_cache=True,
            logits_to_keep=keep,
        )
        token = penalize(out.logits[:, 0, :], self.history, self.penalty)
        self.pos.add_(1)
        self.history.scatter_(1, self.pos[None, :], token)
        return token

    def capture(self, progress: Callable[[int], None] | None = None) -> None:
        # Capture synthetic inputs only, never a user's prompt. Do not include setup in timings.
        stream = torch.cuda.Stream()
        stream.wait_stream(torch.cuda.current_stream())
        with torch.cuda.stream(stream):
            for size in [*self.buckets, 1]:
                self.history.zero_()
                for _ in range(2):
                    self.pos.fill_(size - 1)
                    self.forward(size)
                self.pos.fill_(size - 1)
                graph = torch.cuda.CUDAGraph()
                with torch.cuda.graph(graph, stream=stream):
                    result = self.forward(size)
                self.graphs[size] = (graph, result)
                graph.replay()
                stream.synchronize()
                if progress:
                    progress(size)
        torch.cuda.current_stream().wait_stream(stream)

    def run(self, ids: torch.Tensor, limit: int, clock: TokenClock, graph: bool) -> None:
        n = ids.shape[1]
        check(1 < n <= self.buckets[-1] and n + limit <= self.history.shape[1], "Token budget")
        size = next(b for b in self.buckets if b >= n)
        # Unused positions repeat an already-present ID and cannot add a penalty.
        self.history.copy_(ids[:, :1].expand_as(self.history))
        self.history[:, :n].copy_(ids)
        self.pos.fill_(n - 1)
        for _ in range(limit):
            if graph:
                replay, result = self.graphs[size]
                replay.replay()
            else:
                result = self.forward(size)
            if not clock.accept(result.item()):
                break
            size = 1


class Engine:
    def __init__(
        self,
        tokenizer: Any,
        model: Any,
        system: str,
        decoding: dict,
        penalty: float,
        buckets: list[int],
    ) -> None:
        self.tok = tokenizer
        self.model = model
        self.system = system
        self.decoding = decoding
        self.buckets = buckets
        self.static: StaticGreedy | None = None
        self.options = GenerationConfig(
            do_sample=False,
            num_beams=1,
            use_cache=True,
            pad_token_id=tokenizer.pad_token_id,
            eos_token_id=model.generation_config.eos_token_id,
            repetition_penalty=penalty,
            max_new_tokens=decoding["max_new_tokens"],
        )
        check(
            isinstance(self.options.eos_token_id, list)
            and tokenizer.eos_token_id in self.options.eos_token_id,
            "EOS mismatch",
        )

    @torch.inference_mode()
    def setup(self, mode: str, progress: Callable[[int], None] | None = None) -> None:
        check(mode in ("generate", "eager", "graph"), "Unknown mode")
        if mode != "generate" and self.static is None:
            self.static = StaticGreedy(
                self.model.get_base_model(),
                self.buckets,
                self.decoding["total_token_budget"],
                self.options.repetition_penalty,
            )
        if mode == "graph" and not self.static.graphs:
            self.static.capture(progress)

    @torch.inference_mode()
    def request(self, text: str, mode: str) -> tuple[str, dict]:
        start = time.perf_counter_ns()
        clock = TokenClock(self.options.eos_token_id)
        ids = self.tok.apply_chat_template(
            [{"role": "system", "content": self.system}, {"role": "user", "content": text}],
            tokenize=True,
            add_generation_prompt=True,
            return_tensors="pt",
        )
        n = ids.shape[-1]
        check(n <= self.decoding["max_input_tokens"], "Over input limit")
        ids = ids.to(self.model.device)
        if mode == "generate":
            self.model.generate(
                input_ids=ids,
                attention_mask=torch.ones_like(ids),
                generation_config=self.options,
                streamer=clock,
            )
        else:
            check(mode in ("eager", "graph") and self.static is not None, "Setup required")
            self.static.run(ids, self.options.max_new_tokens, clock, graph=mode == "graph")
        answer = self.tok.decode(
            clock.output, skip_special_tokens=True, clean_up_tokenization_spaces=False
        )
        end = time.perf_counter_ns()
        return answer, dict(mode=mode, input_tokens=n, **clock.metrics(start, end))
