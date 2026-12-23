"""Local Vietnamese Streamlit demo for DomainPrompt E02-v1 (127.0.0.1 only, RAG off)."""

from __future__ import annotations

import streamlit as st

from domainprompt.inference.demo_service import (
    DEMO_EXAMPLES,
    PRIVACY_REMINDER,
    DemoError,
    DemoResult,
    DemoRuntime,
    load_verified_runtime,
)

DEMO_ERROR_NAMES = frozenset(
    {
        "DemoError",
        "DemoValidationError",
        "DemoCheckpointError",
        "DemoGpuBusyError",
        "DemoOomError",
    }
)


def _is_demo_error(exc: BaseException) -> bool:
    return isinstance(exc, DemoError) or type(exc).__name__ in DEMO_ERROR_NAMES


@st.cache_resource(show_spinner=False)
def _cached_runtime() -> DemoRuntime:
    return load_verified_runtime()


def _get_runtime() -> DemoRuntime:
    override = st.session_state.get("_demo_runtime_override")
    if override is not None:
        return override
    with st.spinner("Đang nạp Qwen2.5-1.5B-Instruct + E02-v1 và dựng CUDA Graphs (chỉ lần đầu)..."):
        return _cached_runtime()


def _init_state() -> None:
    st.session_state.setdefault("prompt_input", "")
    st.session_state.setdefault("last_result", None)
    st.session_state.setdefault("last_error", None)
    st.session_state.setdefault("history", [])


def _fill_example(text: str) -> None:
    st.session_state["prompt_input"] = text
    st.session_state["last_error"] = None


def _clear_all() -> None:
    st.session_state["prompt_input"] = ""
    st.session_state["last_result"] = None
    st.session_state["last_error"] = None


def main() -> None:
    st.set_page_config(
        page_title="DomainPrompt · Demo cục bộ E02-v1",
        layout="wide",
        initial_sidebar_state="collapsed",
    )
    _init_state()

    st.title("DomainPrompt · Demo tối ưu prompt (cục bộ)")
    st.caption(
        "Chỉ phục vụ trên 127.0.0.1 · Ứng dụng chỉ tối ưu prompt, không thực thi yêu cầu bên trong "
        "và không ghi nội dung phiên vào tệp hay log."
    )

    try:
        runtime = _get_runtime()
    except DemoError as exc:
        st.error(str(exc))
        return
    except Exception as exc:
        st.error(f"Không thể khởi động mô hình cục bộ ({type(exc).__name__}).")
        return

    info = runtime.info
    c1, c2, c3, c4 = st.columns(4)
    c1.metric("Model / Adapter", f"E02-v1 · {info.adapter_name}")
    c2.metric("Chế độ chạy", f"{info.mode} · {info.precision}")
    c3.metric("RAG", "Tắt")
    c4.metric(
        "Nạp model lần đầu (tách riêng)",
        f"{info.load_seconds:.1f}s nạp · {info.setup_seconds:.1f}s graph",
    )

    st.divider()

    st.caption("Ví dụ minh họa (chỉ điền vào ô nhập, chưa tự chạy):")
    ex_cols = st.columns(len(DEMO_EXAMPLES))
    for col, ex in zip(ex_cols, DEMO_EXAMPLES, strict=True):
        col.button(
            ex.label,
            key=f"example_{ex.key}",
            on_click=_fill_example,
            args=(ex.prompt,),
            use_container_width=True,
        )

    st.warning(PRIVACY_REMINDER)
    purpose = st.radio(
        "Cách tối ưu", ["Viết lại", "Làm giàu chuyên môn"], horizontal=True,
        help="Làm giàu chuyên môn yêu cầu Qwen bổ sung kỹ thuật phù hợp và điều kiện áp dụng.",
    )
    st.text_area(
        "Nhập yêu cầu tiếng Việt hoặc tiếng Anh",
        key="prompt_input",
        height=140,
        placeholder="Ví dụ: Viết lại yêu cầu ... hoặc nhập một yêu cầu ngắn còn thiếu thông số.",
    )

    btn_run, btn_clear, _ = st.columns([2, 1, 5])
    run_clicked = btn_run.button("Tối ưu prompt", type="primary", use_container_width=True)
    btn_clear.button("Xóa", on_click=_clear_all, use_container_width=True)

    if run_clicked:
        st.session_state["last_error"] = None
        try:
            with st.spinner("Đang tối ưu prompt bằng E02-v1..."):
                prompt = st.session_state["prompt_input"]
                res: DemoResult = (
                    runtime.optimize(prompt, enrich=True)
                    if purpose == "Làm giàu chuyên môn" else runtime.optimize(prompt)
                )
            st.session_state["last_result"] = res
            st.session_state["history"] = [res, *st.session_state["history"][:19]]
        except Exception as exc:
            if _is_demo_error(exc):
                st.session_state["last_error"] = str(exc)
            else:
                st.session_state["last_error"] = (
                    f"Lỗi không mong muốn khi tối ưu prompt ({type(exc).__name__})."
                )

    if st.session_state["last_error"]:
        st.error(st.session_state["last_error"])

    last: DemoResult | None = st.session_state["last_result"]
    if last is not None:
        st.subheader("Kết quả lượt gần nhất")
        st.caption("Làm giàu chuyên môn" if last.enriched else "Viết lại")
        cur_text = st.session_state["prompt_input"].strip()
        if cur_text != last.submitted_prompt:
            st.info(
                "Bạn đã chỉnh sửa ô nhập sau lần chạy trước. "
                "Kết quả bên dưới vẫn gắn với đúng “Prompt đã gửi” trước đó."
            )
        if last.truncated_at_limit:
            st.warning(
                f"Đầu ra đã chạm giới hạn {info.max_new_tokens} token (stop=length) "
                "và có thể bị cắt giữa chừng."
            )

        left_col, right_col = st.columns(2)
        with left_col:
            st.markdown("**Prompt đã gửi**")
            st.code(last.submitted_prompt, language=None)
        with right_col:
            title = "Prompt chuyên môn từ mẫu cục bộ" if last.used_template else "Đầu ra của Qwen"
            st.markdown(f"**{title}**")
            st.code(last.output_text, language=None)
            if last.used_template:
                st.caption(
                    "Dùng mẫu chuyên môn cục bộ vì bản sinh thiếu thuật ngữ hoặc chưa hoàn chỉnh. "
                    "Số token bên dưới đo lượt sinh của Qwen."
                )
            elif getattr(last, "terminology_hint", False):
                st.caption("Qwen viết lại với gợi ý thuật ngữ chuyên ngành từ mẫu cục bộ.")
            else:
                st.caption(
                    "Một đầu ra có thể là prompt viết lại hoặc câu hỏi làm rõ."
                )

        m1, m2, m3, m4 = st.columns(4)
        m1.metric("Thời gian xử lý (E2E)", f"{last.e2e_ms:.1f} ms")
        m2.metric("Token đầu vào", str(last.input_tokens))
        m3.metric("Token sinh ra", str(last.output_tokens))
        m4.metric(
            "Trạng thái dừng",
            "Chạm trần 256 token" if last.truncated_at_limit else "Hoàn tất (EOS)",
        )

        with st.expander("Chi tiết"):
            ttft_s = f"{last.ttft_ms:.2f} ms" if last.ttft_ms is not None else "—"
            tpot_s = f"{last.tpot_ms:.2f} ms" if last.tpot_ms is not None else "—"
            st.markdown(
                f"- **TTFT:** {ttft_s} · **TPOT:** {tpot_s} · **TPS:** {last.tps:.2f} token/s · "
                f"**Chờ hàng đợi GPU:** {last.wait_ms:.1f} ms\n"
                f"- **Thời gian nạp model lần đầu (không tính vào E2E):** "
                f"nạp {info.load_seconds:.2f}s, dựng CUDA Graphs {info.setup_seconds:.2f}s\n"
                f"- **Cấu hình đã xác minh ({info.verified_file_count} hash trong "
                f"selected.json):** "
                f"`{info.adapter_relpath}` (`{info.adapter_sha256[:12]}…`), "
                f"base `{info.base_revision[:8]}`, `{info.precision}`, `mode={info.mode}`, "
                f"`do_sample={info.do_sample}`, `num_beams={info.num_beams}`, "
                f"`repetition_penalty={info.repetition_penalty:.2f}`, "
                f"budget `{info.max_input_tokens}+{info.max_new_tokens}"
                f"={info.total_token_budget}`, "
                f"`RAG=Tắt`, device `{info.device_name}`"
            )

    hist: list[DemoResult] = st.session_state["history"]
    if hist:
        with st.expander(
            f"Lịch sử trong phiên này ({len(hist)} lượt, chỉ giữ trong RAM trình duyệt)"
        ):
            for idx, item in enumerate(hist, start=1):
                st.markdown(
                    f"**#{idx} · {item.at_local}** · E2E `{item.e2e_ms:.1f} ms` · "
                    f"`{item.input_tokens}→{item.output_tokens}` token · `stop={item.stop}`"
                )
                st.caption(f"Đề: {item.submitted_prompt}")
                st.caption(("Mẫu cục bộ: " if item.used_template else "Đầu ra của Qwen: ") + item.output_text)


if __name__ == "__main__":
    main()
