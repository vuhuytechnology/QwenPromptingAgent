"""Continue the signed E02 run until its first epoch boundary, then report."""

import json
from pathlib import Path

import yaml
from scripts.training.e02 import CONFIG, atomic
from scripts.training.e02_fast import FAST, FastRun

from domainprompt.training.inputs import check, sha


class EpochOne(FastRun):
    def event(self, status: str, **extra: object) -> None:
        if status == "loaded":
            info = json.loads((self.out / f"attempt-{self.pid}.json").read_bytes())
            self.limit = info["steps_per_epoch"]
            check(self.state["step"] < self.limit, "Epoch already complete")
            check(info["validation_every"] * 4 == self.limit, "Validation schedule")
            atomic(
                self.out / "epoch1-policy.json",
                dict(
                    stop_after_step=self.limit,
                    original_lr_schedule_steps=self.total,
                    controller=sha(Path(__file__)),
                    pid=self.pid,
                    early_stop=False,
                    started=self.stamp,
                    resumed_from=self.state["step"],
                ),
            )
        if status == "training":
            check(self.state["step"] <= self.limit, "Epoch limit exceeded")
            if self.state["step"] == self.limit:
                (self.out / "pause.flag").touch()
        super().event(status, **extra)

    def report(self) -> None:
        if self.state["step"] != self.limit:
            return
        scores = {}
        for step in range(self.limit // 4, self.limit + 1, self.limit // 4):
            folder = self.folder / f"checkpoint-{step:05d}"
            info = json.loads((folder / "checkpoint.json").read_bytes())
            check(
                info["state"]["step"] == step
                and all(sha(folder / name) == digest for name, digest in info["files"].items()),
                "Validation checkpoint mismatch",
            )
            scores[step] = info["state"]["validation_loss"]
        best = min(scores, key=scores.get)
        check(best == self.state["best_step"], "Best checkpoint mismatch")
        first = scores[self.limit // 4]
        last = scores[self.limit]
        lines = [
            "# E02 · Đánh giá sau một epoch",
            "",
            f"Đã học {self.state['seen']:,} mẫu. Mỗi lần validation dùng 2.968 mẫu.",
            "",
            "| Bước | Validation loss/token |",
            "|---:|---:|",
        ]
        lines += [f"| {step} | {loss:.6f} |" for step, loss in scores.items()]
        lines += [
            "",
            f"Checkpoint tốt nhất ở bước {best}, loss {scores[best]:.6f}.",
            f"Từ mốc 25% đến 100%, loss thay đổi {(last / first - 1):+.2%}.",
            (
                "Loss thấp nhất ở cuối epoch."
                if best == self.limit
                else "Loss cuối epoch cao hơn hoặc bằng mức tốt nhất. Ưu tiên checkpoint tốt nhất."
            ),
            "Đã dừng trước epoch 2. Chưa so với Qwen gốc hoặc chấm chất lượng đầu ra.",
        ]
        (self.out / "epoch1.md").write_text("\n".join(lines) + "\n", encoding="utf8")


def main() -> None:
    cfg = yaml.safe_load(CONFIG.read_bytes())
    fast = yaml.safe_load(FAST.read_bytes())
    check(cfg["run_id"] == fast["parent"], "Parent mismatch")
    cfg.update(run_id=fast["run_id"], early_stopping_patience=5)
    run = EpochOne(cfg, True)
    check(not (run.out / "pause.flag").exists(), "Pause flag still set")
    try:
        run.run()
        run.report()
    except BaseException as exc:
        run.event("failed", error=type(exc).__name__)
        raise


if __name__ == "__main__":
    main()
