"""Unit tests for backend.evaluator.validator (Harbor pass & null-reward handling)."""

from pathlib import Path
from unittest.mock import patch

from backend.core.subprocess_utils import CommandResult
from backend.evaluator.validator import ValidationEngine


def test_parse_reward_from_reward_txt_and_result_json(tmp_path: Path) -> None:
    """parse_reward reads reward.txt or result.json and returns None when missing."""
    eng = ValidationEngine()
    assert eng.parse_reward(tmp_path / "missing") is None

    d1 = tmp_path / "run1"
    d1.mkdir()
    (d1 / "reward.txt").write_text("1.0\n", encoding="utf-8")
    assert eng.parse_reward(d1) == 1.0

    d2 = tmp_path / "run2"
    d2.mkdir()
    (d2 / "result.json").write_text('{"reward": 0.0}', encoding="utf-8")
    assert eng.parse_reward(d2) == 0.0


def test_null_reward_reported_as_execution_error(tmp_path: Path) -> None:
    """A missing/null reward must be reported as execution_error, never as passed."""
    task_dir = tmp_path / "task-001"
    task_dir.mkdir()
    out_dir = tmp_path / "out"
    log_dir = tmp_path / "logs"

    eng = ValidationEngine()
    with (
        patch("shutil.which", side_effect=lambda name: f"/usr/bin/{name}"),
        patch(
            "backend.evaluator.validator.run_command",
            return_value=CommandResult(
                command=["harbor"], returncode=1, stdout="", stderr="container crashed", duration_seconds=0.1
            ),
        ),
    ):
        res = eng.run_harbor_pass(task_dir, "oracle", out_dir, log_dir)

    assert res.status == "execution_error"
    assert res.reward is None
    assert "Null reward" in (res.error_message or "")


def test_nop_and_oracle_success_with_mocked_harbor(tmp_path: Path) -> None:
    """NOP expects reward 0.0 and ORACLE expects reward 1.0."""
    task_dir = tmp_path / "task-001"
    task_dir.mkdir()
    out_nop = tmp_path / "out_nop"
    out_oracle = tmp_path / "out_oracle"
    log_dir = tmp_path / "logs"

    def fake_run(cmd, **kwargs):
        out_idx = cmd.index("-o") + 1
        out_path = Path(cmd[out_idx])
        out_path.mkdir(parents=True, exist_ok=True)
        reward = "0.0" if "nop" in cmd else "1.0"
        (out_path / "reward.txt").write_text(reward, encoding="utf-8")
        return CommandResult(command=cmd, returncode=0, stdout="ok", stderr="", duration_seconds=0.5)

    eng = ValidationEngine()
    with (
        patch("shutil.which", side_effect=lambda name: f"/usr/bin/{name}"),
        patch("backend.evaluator.validator.run_command", side_effect=fake_run),
    ):
        nop_res = eng.run_harbor_pass(task_dir, "nop", out_nop, log_dir)
        oracle_res = eng.run_harbor_pass(task_dir, "oracle", out_oracle, log_dir)

    assert nop_res.status == "passed"
    assert nop_res.reward == 0.0
    assert oracle_res.status == "passed"
    assert oracle_res.reward == 1.0
