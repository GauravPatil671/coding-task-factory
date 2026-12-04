"""Safe subprocess execution utilities without shell=True."""

from dataclasses import dataclass
import logging
from pathlib import Path
import subprocess
import time

from backend.core.exceptions import SubprocessExecutionError

logger = logging.getLogger("coding_task_factory.subprocess")


@dataclass(frozen=True)
class CommandResult:
    """Structured result of an executed external command."""

    command: list[str]
    returncode: int
    stdout: str
    stderr: str
    duration_seconds: float


def run_command(
    command: list[str],
    cwd: Path | None = None,
    timeout: int = 300,
    check: bool = True,
    env: dict[str, str] | None = None,
) -> CommandResult:
    """Execute a command safely with shell=False and return captured output.

    Args:
        command: Argument list (e.g. ["git", "status"]).
        cwd: Working directory for the command.
        timeout: Timeout in seconds before raising SubprocessExecutionError.
        check: If True, raise SubprocessExecutionError on non-zero exit code.
        env: Optional environment variable overrides.
    """
    if not command:
        raise ValueError("Command list must not be empty.")

    start = time.monotonic()
    logger.debug("Running command: %s (cwd=%s)", " ".join(command), cwd)

    try:
        completed = subprocess.run(
            command,
            cwd=str(cwd) if cwd is not None else None,
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=timeout,
            shell=False,
            env=env,
        )
    except subprocess.TimeoutExpired as exc:
        elapsed = time.monotonic() - start
        raise SubprocessExecutionError(
            message=f"Command timed out after {timeout}s: {' '.join(command)}",
            command=command,
            returncode=None,
            stdout=exc.stdout.decode("utf-8", errors="replace") if isinstance(exc.stdout, bytes) else (exc.stdout or ""),
            stderr=exc.stderr.decode("utf-8", errors="replace") if isinstance(exc.stderr, bytes) else (exc.stderr or ""),
        ) from exc
    except OSError as exc:
        raise SubprocessExecutionError(
            message=f"Failed to launch command {' '.join(command)}: {exc}",
            command=command,
        ) from exc

    elapsed = time.monotonic() - start
    result = CommandResult(
        command=command,
        returncode=completed.returncode,
        stdout=completed.stdout,
        stderr=completed.stderr,
        duration_seconds=round(elapsed, 3),
    )

    if check and result.returncode != 0:
        raise SubprocessExecutionError(
            message=(
                f"Command exited with code {result.returncode}: {' '.join(command)}\n"
                f"stderr: {result.stderr.strip()}"
            ),
            command=command,
            returncode=result.returncode,
            stdout=result.stdout,
            stderr=result.stderr,
        )

    return result
