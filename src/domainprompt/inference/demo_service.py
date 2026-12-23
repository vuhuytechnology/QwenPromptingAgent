"""Local Phase 8 Streamlit demo runtime wrapping the verified E02-v1 engine."""

from __future__ import annotations

import hashlib
import threading
import time
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import yaml

from domainprompt.prompting.enrichment import keeps_terms, prepare_enrichment

from domainprompt.training.inputs import CACHE, PIN, REV, ROOT, SYSTEM, check, sha, verify_split

SELECTED_JSON = (
    ROOT / "experiments/E02_sft_qlora/E02_fast_20261222T093756+0700/latency_epoch1/selected.json"
)
DECODING_DEFAULT_YAML = ROOT / "configs/inference/baseline.yaml"
LATENCY_CONFIG_YAML = ROOT / "configs/inference/e02_latency.yaml"
TRAIN_PLAN_YAML = ROOT / "configs/training/e02_long_v1.yaml"
RUN_FOLDER = ROOT / "experiments/E02_sft_qlora/E02_fast_20261222T093756+0700"

PRIVACY_REMINDER = (
    "Dùng dữ liệu minh họa; tránh nhập thông tin cá nhân hoặc khóa truy cập."
)
CHAT_MARKERS = ("<|", "|>")
ENRICH_SYSTEM = (
    "You edit prompts. Output one ready-to-use prompt in the language of the request. "
    "Preserve its audience, intent, numbers and restrictions. For a broad goal, enrich "
    "the prompt with 1 to 3 specific, relevant professional techniques. Ask the eventual "
    "expert to assess each technique for a concrete purpose and check its prerequisites. "
    "Never assume equipment, data or capabilities the user did not specify. "
    "Write an instruction for an expert, not advice, a solution or a standalone question. "
)


class DemoError(RuntimeError):
    """Base error safe to display in the Vietnamese demo UI."""


class DemoValidationError(DemoError):
    """Raised when user input violates empty, token, or chat-marker rules."""


class DemoCheckpointError(DemoError):
    """Raised when the selected E02-v1 checkpoint or locked hashes cannot be verified."""


class DemoGpuBusyError(DemoError):
    """Raised when the shared inference lock cannot be acquired within timeout."""


class DemoOomError(DemoError):
    """Raised when CUDA runs out of memory during inference."""


@dataclass(frozen=True)
class DemoExample:
    key: str
    label: str
    lang: str
    kind: str
    prompt: str


# Minimal missing/sufficient pair in both VI and EN (synthetic data only).
DEMO_EXAMPLES: tuple[DemoExample, ...] = (
    DemoExample(
        key="vi_missing",
        label="VI · Thiếu dữ kiện",
        lang="vi",
        kind="missing",
        prompt="Tính cần mua bao nhiêu lít sơn nước để sơn lại phòng khách nhà tôi.",
    ),
    DemoExample(
        key="vi_sufficient",
        label="VI · Đủ dữ kiện",
        lang="vi",
        kind="sufficient",
        prompt=(
            "Viết lại yêu cầu tính số lít sơn nước cho 64 m² tường phòng khách "
            "với 2 lớp sơn (độ phủ 10 m²/L), trình bày 2 dòng, không nêu tên hãng."
        ),
    ),
    DemoExample(
        key="en_missing",
        label="EN · Missing info",
        lang="en",
        kind="missing",
        prompt="Calculate how many liters of wall paint I should buy to repaint my living room.",
    ),
    DemoExample(
        key="en_sufficient",
        label="EN · Sufficient info",
        lang="en",
        kind="sufficient",
        prompt=(
            "Rewrite a request to calculate liters of wall paint for 64 m² of living-room "
            "walls with 2 coats (10 m²/L coverage), 2 lines, no brand names."
        ),
    ),
)


@dataclass(frozen=True)
class DemoConfigInfo:
    adapter_name: str
    adapter_relpath: str
    adapter_sha256: str
    base_revision: str
    mode: str
    precision: str
    do_sample: bool
    num_beams: int
    repetition_penalty: float
    max_input_tokens: int
    max_new_tokens: int
    total_token_budget: int
    rag_enabled: bool
    system_prompt_sha256: str
    load_seconds: float
    setup_seconds: float
    verified_file_count: int
    device_name: str


@dataclass(frozen=True)
class DemoResult:
    submitted_prompt: str
    output_text: str
    input_tokens: int
    output_tokens: int
    stop: str
    truncated_at_limit: bool
    e2e_ms: float
    ttft_ms: float | None
    tpot_ms: float | None
    tps: float
    wait_ms: float
    mode: str
    at_local: str
    enriched: bool = False
    used_template: bool = False
    terminology_hint: bool = False


def _is_cuda_oom(exc: BaseException) -> bool:
    name = type(exc).__name__.lower()
    msg = str(exc).lower()
    return "outofmemory" in name or "out of memory" in msg or "cudaerrormemoryallocation" in msg


def verify_selected_hashes(selected_path: Path = SELECTED_JSON) -> dict[str, Any]:
    """Verify every locked file hash recorded in E02-v1 selected.json."""
    from scripts.inference.e02_latency import read

    if not selected_path.exists():
        raise DemoCheckpointError(f"Không tìm thấy tệp cấu hình đã khóa: {selected_path.name}")
    selection = read(selected_path)
    hashes = selection.get("hashes", {})
    if not isinstance(hashes, dict) or not hashes:
        raise DemoCheckpointError("selected.json không chứa danh sách hash hợp lệ.")
    for rel, expected in hashes.items():
        target = ROOT / rel
        if not target.exists():
            raise DemoCheckpointError(f"Thiếu tệp bắt buộc đã khóa: {rel}")
        actual = sha(target)
        if actual != expected:
            raise DemoCheckpointError(f"Sai checksum tệp đã khóa: {rel}")
    return selection


def count_chat_tokens(tokenizer: Any, system_prompt: str, user_text: str) -> int:
    """Count exact input tokens after applying the Qwen chat template."""
    ids = tokenizer.apply_chat_template(
        [
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": user_text},
        ],
        tokenize=True,
        add_generation_prompt=True,
        return_tensors="pt",
    )
    return int(ids.shape[-1])


def validate_prompt(
    text: str,
    tokenizer: Any,
    system_prompt: str,
    max_input_tokens: int = 768,
) -> tuple[str, int]:
    """Validate user text before sending to the engine. Never logs user text."""
    cleaned = (text or "").strip()
    if not cleaned:
        raise DemoValidationError("Vui lòng nhập yêu cầu trước khi bấm “Tối ưu prompt”.")
    for marker in CHAT_MARKERS:
        if marker in cleaned:
            raise DemoValidationError(
                "Đầu vào chứa ký hiệu điều khiển chat không hợp lệ (`<|` hoặc `|>`). "
                "Vui lòng xóa các ký hiệu này trước khi chạy."
            )
    n_tokens = count_chat_tokens(tokenizer, system_prompt, cleaned)
    if n_tokens > max_input_tokens:
        raise DemoValidationError(
            f"Đầu vào sau khi áp dụng chat template có {n_tokens} token, vượt giới hạn "
            f"{max_input_tokens} token. Vui lòng rút gọn prompt rồi thử lại."
        )
    return cleaned, n_tokens


class DemoRuntime:
    """Thread-safe holder around a single Engine (shared KV cache serialized by a Lock)."""

    def __init__(
        self,
        engine: Any,
        tokenizer: Any,
        system_prompt: str,
        info: DemoConfigInfo,
        lock_timeout_s: float = 15.0,
        oom_cleanup: Callable[[], None] | None = None,
    ) -> None:
        self._engine = engine
        self._tok = tokenizer
        self._system_prompt = system_prompt
        self.info = info
        self._lock = threading.Lock()
        self._lock_timeout_s = lock_timeout_s
        self._oom_cleanup = oom_cleanup

    def optimize(self, raw_text: str, *, enrich: bool = False) -> DemoResult:
        """Validate and run greedy E02-v1 inference with strict lock serialization."""
        system = ENRICH_SYSTEM if enrich else self._system_prompt
        cleaned = (raw_text or "").strip()
        model_input, seed = prepare_enrichment(cleaned) if enrich and cleaned else (cleaned, None)
        if seed:
            # The local prompt already supplies the requested domain detail. Use the
            # adapter's trained rewrite instruction to preserve its technical constraints.
            system = self._system_prompt
        validate_prompt(model_input, self._tok, system, self.info.max_input_tokens)
        t_wait = time.perf_counter()
        acquired = self._lock.acquire(timeout=self._lock_timeout_s)
        wait_ms = (time.perf_counter() - t_wait) * 1000.0
        if not acquired:
            raise DemoGpuBusyError(
                "GPU đang xử lý yêu cầu khác. Vui lòng chờ lượt trước hoàn tất rồi bấm lại."
            )
        try:
            if enrich:
                self._engine.system = system
            answer, metrics = self._engine.request(model_input, self.info.mode)
        except Exception as exc:
            if _is_cuda_oom(exc):
                if self._oom_cleanup is not None:
                    self._oom_cleanup()
                raise DemoOomError(
                    "GPU hết bộ nhớ (VRAM OOM) khi suy luận. Đã giải phóng cache tạm; "
                    "vui lòng rút gọn prompt hoặc thử lại sau vài giây."
                ) from exc
            raise DemoError(f"Lỗi suy luận cục bộ ({type(exc).__name__}).") from exc
        finally:
            if enrich:
                self._engine.system = self._system_prompt
            self._lock.release()

        stop = str(metrics.get("stop", "eos"))
        used_template = bool(seed and (
            stop != "eos" or answer.rstrip().endswith("?")
            or not keeps_terms(answer, seed)
        ))
        return DemoResult(
            submitted_prompt=cleaned,
            output_text=seed if used_template else answer,
            input_tokens=int(metrics["input_tokens"]),
            output_tokens=int(metrics["output_tokens"]),
            stop=stop,
            truncated_at_limit=(stop == "length"),
            e2e_ms=float(metrics["e2e_ms"]),
            ttft_ms=(float(metrics["ttft_ms"]) if metrics.get("ttft_ms") is not None else None),
            tpot_ms=(float(metrics["tpot_ms"]) if metrics.get("tpot_ms") is not None else None),
            tps=float(metrics["tps"]),
            wait_ms=wait_ms,
            mode=str(metrics.get("mode", self.info.mode)),
            at_local=time.strftime("%H:%M:%S"),
            enriched=enrich,
            used_template=used_template,
            terminology_hint=bool(seed),
        )


def load_verified_runtime(
    selected_path: Path = SELECTED_JSON,
    lock_timeout_s: float = 15.0,
) -> DemoRuntime:
    """Load E02-v1 checkpoint-01484 once, verify all 12 hashes, and capture CUDA Graphs."""
    import torch
    from scripts.inference.e02_latency import CONFIG, epoch_ready, read, verified_adapter

    from domainprompt.inference import e02_runtime
    from domainprompt.training.qlora import verify

    try:
        selection = verify_selected_hashes(selected_path)
    except DemoCheckpointError:
        raise
    except Exception as exc:
        raise DemoCheckpointError(f"Không thể xác minh selected.json: {exc}") from exc

    if selection.get("mode") != "graph":
        raise DemoCheckpointError(
            f"Cấu hình selected.json không phải mode=graph (thấy {selection.get('mode')!r})."
        )

    try:
        verify_split()
        check(epoch_ready(RUN_FOLDER), "Training run E02-v1 chưa dừng sạch")
        cfg = yaml.safe_load(CONFIG.read_bytes())
        train_plan = ROOT / cfg["train_plan"] if "train_plan" in cfg else TRAIN_PLAN_YAML
        meta = verify(yaml.safe_load(train_plan.read_bytes()))
        adapter = verified_adapter(RUN_FOLDER)
        pilot = yaml.safe_load(SYSTEM.read_bytes())
        decoding = yaml.safe_load((ROOT / cfg["decoding"]).read_bytes())
        check(
            ROOT / cfg["pilot"] == SYSTEM
            and cfg["precision"] == pilot["precision"] == "bfloat16"
            and decoding["max_input_tokens"] == cfg["buckets"][-1] == 768
            and decoding["max_new_tokens"] == 256
            and decoding["total_token_budget"] == 1024
            and decoding["batch_size"] == decoding["num_beams"] == 1
            and not decoding["do_sample"]
            and decoding["add_generation_prompt"]
            and PIN == read(adapter / "checkpoint.json")["signature"]["split"]
            and sha(CACHE / "manifest.json")
            == read(adapter / "checkpoint.json")["signature"]["cache"],
            "Cấu hình runtime không khớp E02-v1 đã khóa",
        )
    except DemoCheckpointError:
        raise
    except Exception as exc:
        raise DemoCheckpointError(f"Kiểm tra checkpoint E02-v1 thất bại: {exc}") from exc

    if not torch.cuda.is_available() or not torch.cuda.is_bf16_supported():
        raise DemoError("Máy hiện tại không hỗ trợ CUDA BF16 để chạy E02-v1.")

    try:
        torch.manual_seed(cfg["seed"])
        t_load = time.perf_counter()
        tok, lm = e02_runtime.load(adapter)
        check(
            hashlib.sha256(tok.chat_template.encode()).hexdigest() == meta["template_sha256"],
            "Chat template drift",
        )
        engine = e02_runtime.Engine(
            tok,
            lm,
            pilot["system_prompt"],
            decoding,
            pilot["repetition_penalty"],
            cfg["buckets"],
        )
        torch.cuda.synchronize()
        load_seconds = time.perf_counter() - t_load

        t_setup = time.perf_counter()
        engine.setup(selection["mode"])
        torch.cuda.synchronize()
        setup_seconds = time.perf_counter() - t_setup
    except Exception as exc:
        if _is_cuda_oom(exc):
            torch.cuda.empty_cache()
            raise DemoOomError(
                "Không đủ VRAM để nạp model hoặc dựng CUDA Graphs. "
                "Vui lòng đóng tiến trình GPU khác rồi khởi động lại."
            ) from exc
        raise DemoError(f"Không thể khởi tạo runtime E02-v1 ({type(exc).__name__}).") from exc

    info = DemoConfigInfo(
        adapter_name=adapter.name,
        adapter_relpath=adapter.relative_to(ROOT).as_posix(),
        adapter_sha256=sha(adapter / "adapter_model.safetensors"),
        base_revision=REV,
        mode=selection["mode"],
        precision=cfg["precision"],
        do_sample=bool(decoding["do_sample"]),
        num_beams=int(decoding["num_beams"]),
        repetition_penalty=float(pilot["repetition_penalty"]),
        max_input_tokens=int(decoding["max_input_tokens"]),
        max_new_tokens=int(decoding["max_new_tokens"]),
        total_token_budget=int(decoding["total_token_budget"]),
        rag_enabled=False,
        system_prompt_sha256=sha(SYSTEM),
        load_seconds=load_seconds,
        setup_seconds=setup_seconds,
        verified_file_count=len(selection["hashes"]),
        device_name=torch.cuda.get_device_name(0),
    )
    return DemoRuntime(
        engine=engine,
        tokenizer=tok,
        system_prompt=pilot["system_prompt"],
        info=info,
        lock_timeout_s=lock_timeout_s,
        oom_cleanup=lambda: torch.cuda.empty_cache(),
    )
