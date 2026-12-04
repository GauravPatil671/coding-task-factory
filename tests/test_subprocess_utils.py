"""Unit tests for backend.core.subprocess_utils."""

import sys

import pytest

from backend.core.exceptions import SubprocessExecutionError
from backend.core.subprocess_utils import run_command


def test_run_command_success() -> None:
    """run_command captures stdout and zero returncode on success."""
    result = run_command([sys.executable, "-c", "print('hello_factory')"])
    assert result.returncode == 0
    assert "hello_factory" in result.stdout
    assert result.duration_seconds >= 0.0


def test_run_command_failure_raises_when_check_true() -> None:
    """run_command raises SubprocessExecutionError when check=True and exit code != 0."""
    with pytest.raises(SubprocessExecutionError) as exc_info:
        run_command([sys.executable, "-c", "import sys; sys.exit(2)"], check=True)
    assert exc_info.value.returncode == 2


def test_run_command_failure_returns_result_when_check_false() -> None:
    """run_command returns CommandResult when check=False even if exit code != 0."""
    result = run_command([sys.executable, "-c", "import sys; sys.exit(3)"], check=False)
    assert result.returncode == 3


def test_run_command_timeout_raises() -> None:
    """run_command raises SubprocessExecutionError on timeout."""
    with pytest.raises(SubprocessExecutionError, match="timed out"):
        run_command([sys.executable, "-c", "import time; time.sleep(5)"], timeout=1)


def test_run_command_empty_raises_value_error() -> None:
    """run_command rejects an empty command list."""
    with pytest.raises(ValueError, match="must not be empty"):
        run_command([])
