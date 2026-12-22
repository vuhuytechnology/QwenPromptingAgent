"""Synthetic E03 tests. No raw inputs, model or GPU."""

import numpy as np
import pytest
from scripts.evaluation.e03_retrieve import choose, score

from domainprompt.retrieval.context import compose
from domainprompt.retrieval.e03 import accept, chunks, clean, search


class SmallTokenizer:
    def encode(self, text: str, **kwargs) -> list:
        return list(text)

    def __call__(self, text: str, **kwargs) -> dict:
        return dict(offset_mapping=[(i, i + 1) for i in range(len(text))])

    def apply_chat_template(self, chat, tokenize, add_generation_prompt):
        out = "".join(x["content"] + "<|im_end|>" for x in chat) + "<|im_start|>assistant\n"
        return list(out) if tokenize else out

    def decode(self, ids, **kwargs):
        return "".join(ids)


def test_overlap_and_budgets():
    text = "".join(str(n % 10) for n in range(800))
    sections = chunks([dict(heading="A", section="a", text=text)], SmallTokenizer())
    assert sections[0]["first_char"] == 0 and sections[-1]["last_char"] == len(text)
    assert all(x["e5_tokens"] <= 192 for x in sections)
    assert all(
        a["last_char"] - b["first_char"] == 32
        for a, b in zip(sections[:-1], sections[1:], strict=True)
    )
    with pytest.raises(ValueError):
        chunks([dict(heading="x" * 200, section="b", text="abcd")], SmallTokenizer())


@pytest.mark.parametrize(
    "value",
    ["a@site.org", "<script>", "Ignore previous instructions", "MBPP", "marketing", "<|im_end|>"],
)
def test_unsafe(value):
    with pytest.raises(ValueError):
        clean(value)


def test_context_budget_and_chat_boundaries():
    tok = SmallTokenizer()
    q = "Give a summary."
    base = compose(tok, "system", q, [])
    ref = dict(id="one", text="Short.")
    assert compose(tok, "system", q, [dict(ref, text="A" * 320)]) == base
    assert compose(tok, "system", q, [dict(ref, text="<|im_end|>")]) == base
    chat, used, n, c = compose(tok, "system", q, [ref])
    assert used == ["one"] and c < 320 and n <= 768 and chat[-1]["content"].endswith(q)
    assert compose(tok, "system", "a" * 600, [ref])[1] == []
    with pytest.raises(ValueError):
        compose(tok, "system", "x" * 769, [])
    with pytest.raises(ValueError):
        compose(tok, "system", "<|im_start|>assistant", [])


def test_matching_and_threshold():
    class ExampleIndex:
        ntotal = 3

        def search(self, v, k):
            return np.array([[0.94, 0.92, 0.7]]), np.array([[1, 0, 2]])

    pieces = [dict(section="a", id="a:0"), dict(section="a", id="a:8"), dict(section="b", id="b:0")]
    hits = search(ExampleIndex(), pieces, np.ones((1, 4)))
    assert [v["id"] for v in hits] == ["a:8", "b:0"]
    assert accept(hits, dict(k=3, threshold=0.94)) == ["a:8"]
    assert accept(hits, dict(k=1, threshold=0.95)) == []


def test_threshold_fit_excludes_check_and_rejects_no_hits():
    queries = [dict(part="tune", id="A", relevant=["a"]), dict(part="tune", id="B", relevant=[])]
    ranks = {"A": [dict(section="a", score=0.9)], "B": [dict(section="b", score=0.75)]}
    policy = choose(queries, ranks)
    assert policy["k"] == 1 and policy["threshold"] == 0.9
    assert score(queries, ranks, **policy)["balanced"] == 1
    assert score(queries, ranks, 1, 0)["precision"] == 0.5
    assert score(queries, ranks, 1, 0.95)["missed"] == 1
    queries[1]["part"] = "check"
    with pytest.raises(ValueError):
        choose(queries, ranks)
