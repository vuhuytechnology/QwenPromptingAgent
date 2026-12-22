"""Offline checks for stopping and selecting a validation checkpoint."""

import json

import pytest
from scripts.training.e02 import Run
from scripts.training.epoch_one import EpochOne


def test_pause_after_final_step_and_choose_minimum(tmp_path, monkeypatch):
    runner = EpochOne.__new__(EpochOne)
    runner.out = runner.folder = tmp_path
    runner.limit = 8
    runner.state = {"step": 7, "seen": 16, "best_step": 4}
    monkeypatch.setattr(Run, "event", lambda *args, **kwargs: None)
    runner.event("training")
    assert not (tmp_path / "pause.flag").exists()
    runner.state["step"] = 8
    runner.event("training")
    assert (tmp_path / "pause.flag").exists()
    for step, loss in [(2, 1.0), (4, 0.6), (6, 0.7), (8, 0.65)]:
        path = tmp_path / f"checkpoint-{step:05d}"
        path.mkdir()
        (path / "checkpoint.json").write_text(
            json.dumps(dict(state=dict(step=step, validation_loss=loss), files={}))
        )
    runner.report()
    assert "bước 4, loss 0.600000" in (tmp_path / "epoch1.md").read_text(encoding="utf8")
    runner.state["step"] = 9
    with pytest.raises(ValueError, match="Epoch limit"):
        runner.event("training")
