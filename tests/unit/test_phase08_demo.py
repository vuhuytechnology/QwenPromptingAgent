"""Unit and Streamlit AppTest checks for Phase 8 local demo (DP-027, DP-028)."""

from __future__ import annotations

import logging
import threading
import time
from pathlib import Path
from typing import Any

import pytest

from domainprompt.inference.demo_service import (
    DEMO_EXAMPLES,
    SELECTED_JSON,
    DemoCheckpointError,
    DemoConfigInfo,
    DemoGpuBusyError,
    DemoOomError,
    DemoRuntime,
    DemoValidationError,
    validate_prompt,
    verify_selected_hashes,
)


class FakeTokenizer:
    def apply_chat_template(
        self,
        messages: list[dict[str, str]],
        tokenize: bool = True,
        add_generation_prompt: bool = True,
        return_tensors: str = "pt",
    ) -> Any:
        text = " ".join(m["content"] for m in messages)
        n = max(2, len(text.split()))
        return _FakeTensor(n)


class _FakeTensor:
    def __init__(self, n: int) -> None:
        self.shape = (1, n)


class FakeEngine:
    def __init__(
        self,
        delay_s: float = 0.0,
        stop: str = "eos",
        raise_exc: Exception | None = None,
    ) -> None:
        self.delay_s = delay_s
        self.stop = stop
        self.raise_exc = raise_exc
        self.active = 0
        self.max_active = 0
        self.calls: list[str] = []
        self._guard = threading.Lock()
        self._fail_once = raise_exc is not None

    def request(self, text: str, mode: str) -> tuple[str, dict[str, Any]]:
        with self._guard:
            self.active += 1
            self.max_active = max(self.max_active, self.active)
            self.calls.append(text)
            exc = self.raise_exc if self._fail_once else None
            if self._fail_once:
                self._fail_once = False
        try:
            if self.delay_s:
                time.sleep(self.delay_s)
            if exc is not None:
                raise exc
            out_tok = 256 if self.stop == "length" else 12
            return f"DEMO_OUT::{text}", {
                "mode": mode,
                "input_tokens": max(2, len(text.split())),
                "output_tokens": out_tok,
                "stop": self.stop,
                "e2e_ms": 123.4,
                "ttft_ms": 35.2,
                "tpot_ms": 8.0,
                "tps": 48.0,
            }
        finally:
            with self._guard:
                self.active -= 1


def _fake_info() -> DemoConfigInfo:
    return DemoConfigInfo(
        adapter_name="checkpoint-01484",
        adapter_relpath="models/checkpoints/E02_fast_20261222T093756+0700/checkpoint-01484",
        adapter_sha256="359ad51a30a28d7eb6e44f2dec96762bc496ab723ff4ea87f0c693f6efd9713a",
        base_revision="989aa7980e4cf806f80c7fef2b1adb7bc71aa306",
        mode="graph",
        precision="bfloat16",
        do_sample=False,
        num_beams=1,
        repetition_penalty=1.10,
        max_input_tokens=768,
        max_new_tokens=256,
        total_token_budget=1024,
        rag_enabled=False,
        system_prompt_sha256="dbce53023bc12667",
        load_seconds=4.5,
        setup_seconds=3.2,
        verified_file_count=12,
        device_name="Simulated GPU",
    )


def test_selected_json_12_hashes_intact() -> None:
    sel = verify_selected_hashes(SELECTED_JSON)
    assert sel["mode"] == "graph"
    assert len(sel["hashes"]) == 12


def test_missing_checkpoint_fixture(tmp_path: Path) -> None:
    with pytest.raises(DemoCheckpointError):
        verify_selected_hashes(tmp_path / "missing_selected.json")
    bad = tmp_path / "selected.json"
    bad.write_text('{"mode": "graph", "hashes": {"does/not/exist.safetensors": "abc"}}', "utf-8")
    with pytest.raises(DemoCheckpointError, match="Thiếu tệp bắt buộc"):
        verify_selected_hashes(bad)


def test_validate_prompt_cases() -> None:
    tok = FakeTokenizer()
    for bad in ("", "   \n\t  "):
        with pytest.raises(DemoValidationError, match="Vui lòng nhập"):
            validate_prompt(bad, tok, "sys", 768)
    for bad in ("hello <|im_start|> user", "end |> marker"):
        with pytest.raises(DemoValidationError, match="điều khiển chat"):
            validate_prompt(bad, tok, "sys", 768)
    over = " ".join(["token"] * 780)
    with pytest.raises(DemoValidationError, match="vượt giới hạn 768"):
        validate_prompt(over, tok, "sys", 768)
    cleaned, n_tok = validate_prompt(DEMO_EXAMPLES[0].prompt, tok, "sys", 768)
    assert cleaned == DEMO_EXAMPLES[0].prompt
    assert n_tok <= 768


def test_runtime_serializes_concurrent_requests() -> None:
    eng = FakeEngine(delay_s=0.15)
    rt = DemoRuntime(eng, FakeTokenizer(), "sys", _fake_info(), lock_timeout_s=5.0)
    results = []
    errors = []

    def worker(msg: str) -> None:
        try:
            results.append(rt.optimize(msg))
        except Exception as exc:
            errors.append(exc)

    t1 = threading.Thread(target=worker, args=("first prompt",))
    t2 = threading.Thread(target=worker, args=("second prompt",))
    t1.start()
    time.sleep(0.02)
    t2.start()
    t1.join()
    t2.join()

    assert not errors
    assert len(results) == 2
    assert eng.max_active == 1
    assert max(r.wait_ms for r in results) > 50.0


def test_gpu_busy_oom_recovery_and_truncation_fixtures() -> None:
    # 1. GPU busy timeout (simulated)
    slow = FakeEngine(delay_s=0.25)
    rt_busy = DemoRuntime(slow, FakeTokenizer(), "sys", _fake_info(), lock_timeout_s=0.05)
    holder = threading.Thread(target=rt_busy.optimize, args=("holding lock",))
    holder.start()
    time.sleep(0.02)
    with pytest.raises(DemoGpuBusyError, match="GPU đang xử lý"):
        rt_busy.optimize("waiting prompt")
    holder.join()

    # 2. CUDA OOM + clean recovery (simulated)
    cleaned = {"called": 0}
    oom_eng = FakeEngine(raise_exc=RuntimeError("CUDA out of memory"))
    rt_oom = DemoRuntime(
        oom_eng,
        FakeTokenizer(),
        "sys",
        _fake_info(),
        oom_cleanup=lambda: cleaned.__setitem__("called", cleaned["called"] + 1),
    )
    with pytest.raises(DemoOomError, match="VRAM OOM"):
        rt_oom.optimize("oom prompt")
    assert cleaned["called"] == 1
    recovered = rt_oom.optimize("after oom ok")
    assert recovered.output_text == "DEMO_OUT::after oom ok"

    # 3. 256-token truncation flag (simulated)
    trunc_eng = FakeEngine(stop="length")
    rt_trunc = DemoRuntime(trunc_eng, FakeTokenizer(), "sys", _fake_info())
    res = rt_trunc.optimize("long output prompt")
    assert res.truncated_at_limit is True
    assert res.output_tokens == 256


def test_streamlit_apptest_flow_and_no_log_leak(caplog: pytest.LogCaptureFixture) -> None:
    streamlit_testing = pytest.importorskip("streamlit.testing.v1")
    app_test_cls = streamlit_testing.AppTest

    eng = FakeEngine()
    rt = DemoRuntime(eng, FakeTokenizer(), "sys", _fake_info())

    app_path = Path(__file__).resolve().parents[2] / "frontend/app.py"
    at = app_test_cls.from_file(str(app_path))
    at.session_state["_demo_runtime_override"] = rt
    at.run()
    assert not at.exception

    # Example button only populates input; must NOT trigger generation
    ex_btn = next(b for b in at.button if b.key == "example_vi_missing")
    ex_btn.click().run()
    assert len(eng.calls) == 0
    assert at.text_area[0].value == DEMO_EXAMPLES[0].prompt

    # Run with sentinel marker and check logs
    sentinel = "DP028_UNIT_SENTINEL_7731_NO_LOG"
    caplog.set_level(logging.DEBUG)
    at.text_area[0].set_value(f"Viết lại yêu cầu {sentinel}").run()
    run_btn = next(b for b in at.button if b.label == "Tối ưu prompt")
    run_btn.click().run()
    assert len(eng.calls) == 1
    assert sentinel not in caplog.text
    assert any(sentinel in c.value for c in at.code)

    # Editing textarea keeps prior result tied to submitted prompt
    at.text_area[0].set_value("Edited prompt without running").run()
    assert len(eng.calls) == 1
    assert any(sentinel in c.value for c in at.code)
    assert any("đã chỉnh sửa ô nhập" in info.value for info in at.info)

    # Clear wipes both input and result
    clear_btn = next(b for b in at.button if b.label == "Xóa")
    clear_btn.click().run()
    assert at.text_area[0].value == ""
    assert not at.code

    # Over-budget triggers error, then valid retry succeeds
    at.text_area[0].set_value(" ".join(["word"] * 790)).run()
    next(b for b in at.button if b.label == "Tối ưu prompt").click().run()
    assert any("vượt giới hạn 768" in err.value for err in at.error)
    at.text_area[0].set_value("short valid prompt").run()
    next(b for b in at.button if b.label == "Tối ưu prompt").click().run()
    assert not at.error
    assert any("DEMO_OUT::short valid prompt" in c.value for c in at.code)

    at.radio[0].set_value("Làm giàu chuyên môn").run()
    next(b for b in at.button if b.label == "Tối ưu prompt").click().run()
    assert not at.exception and at.session_state["last_result"].enriched
    assert eng.system == "sys"


def test_enrichment_budget_and_restoration_after_error():
    eng = FakeEngine(raise_exc=RuntimeError("CUDA out of memory"))
    rt = DemoRuntime(eng, FakeTokenizer(), "sys", _fake_info())
    with pytest.raises(DemoValidationError):
        rt.optimize("word " * 755, enrich=True)
    assert not eng.calls
    with pytest.raises(DemoOomError):
        rt.optimize("Nâng cấp an ninh mạng nhà tôi", enrich=True)
    assert eng.system == "sys"
    assert not rt.optimize("Viết lại").enriched


def test_network_hint_applies_only_to_broad_request_and_discloses_fallback():
    from domainprompt.prompting.enrichment import HOME_VI, prepare_enrichment

    request = "Nâng cấp an ninh mạng nhà tôi"
    model_input, seed = prepare_enrichment(request + ", không đổi Wi-Fi.")
    assert seed is None and "không đổi Wi-Fi" in model_input
    engine = FakeEngine()
    runtime = DemoRuntime(engine, FakeTokenizer(), "sys", _fake_info())
    engine.request = lambda text, mode: ("Bạn muốn làm gì?", {
        "mode": mode, "input_tokens": 100, "output_tokens": 7, "stop": "eos",
        "e2e_ms": 100, "tps": 70,
    })
    result = runtime.optimize(request, enrich=True)
    assert result.submitted_prompt == request
    assert result.terminology_hint and result.used_template and result.output_text == HOME_VI
