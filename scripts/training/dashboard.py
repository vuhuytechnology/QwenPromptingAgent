"""Read-only terminal for E02. Closing this window leaves training alone."""

import ctypes
import json
import os
import subprocess
import sys
import time
from pathlib import Path
from statistics import mean

import psutil
import yaml

ROOT = Path(__file__).resolve().parents[2]
RUN = yaml.safe_load((ROOT / "configs/training/e02_fast.yaml").read_bytes())["run_id"]
OUT = ROOT / "experiments/E02_sft_qlora" / RUN


def bar(n: int, total: int) -> str:
    k = min(42, int(42 * n / total))
    return "[" + "#" * k + "-" * (42 - k) + f"] {n / total:6.1%}"


def render() -> tuple[str, bool]:
    p = json.loads((OUT / "progress.json").read_bytes())
    info = json.loads(sorted(OUT.glob("attempt-*.json"), key=os.path.getmtime)[-1].read_bytes())
    end = info["steps_per_epoch"]
    every = info["validation_every"]
    records = [json.loads(line) for line in (OUT / "metrics.jsonl").read_bytes().splitlines()]
    rows = [r for r in records if r["status"] == "training" and r["step"] <= p["step"]]
    recent = rows[-20:]
    dt = mean(r["seconds"] for r in recent) if recent else 0
    losses = [r["loss"] for r in rows[-50:]]
    lo, hi = (min(losses), max(losses)) if losses else (0, 0)
    curve = "".join("▁▂▃▄▅▆▇███"[int(9 * (v - lo) / max(hi - lo, 1e-10))] for v in losses)
    step = p["step"]
    alive = (
        psutil.pid_exists(p["pid"])
        and abs(psutil.Process(p["pid"]).create_time() - p["created"]) < 1
    )
    status = p["status"]
    if not alive and status not in ("paused", "completed", "failed"):
        status = "OFFLINE"
    eta = int(max(0, end - step) * dt)
    lines = [
        f"  DOMAINPROMPT / E02   +   QLoRA      {time.strftime('%H:%M:%S')}    {status.upper()}",
        "  " + "=" * 69,
        f"  EPOCH 1      {bar(step, end)}",
        f"  Bước {step:,} / {end:,}     Mẫu {p['seen']:,} / {info['train']:,}"
        f"     Checkpoint {p['last_checkpoint']}",
        f"  {dt:.2f} s/bước     Còn ~{eta // 60} phút {eta % 60:02d}s train (chưa tính validation)",
        "",
    ]
    if recent:
        lines += [
            f"  TRAIN LOSS   {losses[-1]:.4f}      TB {len(recent)} bước {mean(losses[-20:]):.4f}"
            f"      LR {recent[-1]['lr']:.3e}",
            f"  {curve:50}  {lo:.2f} - {hi:.2f}",
        ]
    lines += ["", "  VALIDATION     Bước        Loss         Kết quả"]
    for k in range(every, end + 1, every):
        vals = [r for r in records if r["status"] == "validated" and r["step"] == k]
        label = "tốt nhất" if p["best_step"] == k else ""
        score = f"{vals[-1]['validation_loss']:.5f}" if vals else "--"
        if k == step and status == "validating":
            label = f"{p['validation_seen']} / {info['validation']} mẫu"
        lines.append(f"  {k / end:>9.0%}     {k:6}      {score:>8}       {label}")
    try:
        gpu, mem, total, temp = (
            subprocess.check_output(
                [
                    "nvidia-smi",
                    "--query-gpu=utilization.gpu,memory.used,memory.total,temperature.gpu",
                    "--format=csv,noheader,nounits",
                ],
                text=True,
                timeout=3,
                creationflags=subprocess.CREATE_NO_WINDOW,
            )
            .strip()
            .split(", ")
        )
        lines += ["", f"  GPU {gpu}%    VRAM {mem}/{total} MiB    {temp} C    RTX 5050 Laptop"]
    except (OSError, subprocess.SubprocessError, ValueError):
        lines.append("  GPU telemetry unavailable")
    lines += ["  " + "=" * 69, "  Ctrl+C để đóng bảng theo dõi. Tiến trình train chạy riêng."]
    if (OUT / "epoch1.md").exists():
        lines.append("  Đã đánh giá xong. Xem epoch1.md trong thư mục run.")
    return "\n".join(lines), not alive


if __name__ == "__main__":
    once = "--once" in sys.argv
    if not once:
        kernel = ctypes.windll.kernel32
        kernel.SetConsoleTitleW("DomainPrompt | E02 | Epoch 1")
        handle = kernel.GetStdHandle(-11)
        mode = ctypes.c_uint()
        kernel.GetConsoleMode(handle, ctypes.byref(mode))
        kernel.SetConsoleMode(handle, mode.value | 4)
    while True:
        try:
            screen, done = render()
            print(("" if once else "\033[H\033[2J") + screen, flush=True)
            if done or once:
                break
        except (json.JSONDecodeError, PermissionError, psutil.NoSuchProcess):
            if once:
                raise
        time.sleep(3)
