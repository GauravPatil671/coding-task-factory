"""Custom exceptions for the Coding Task Factory."""


class FactoryError(Exception):
    """Base exception for all Coding Task Factory errors."""


class InvalidRepositoryError(FactoryError):
    """Raised when a path does not exist or is not a valid Git repository."""


class DirtyRepositoryError(FactoryError):
    """Raised when a repository has uncommitted changes when a clean state is required."""


class CommitResolutionError(FactoryError):
    """Raised when a Git branch, tag, or commit reference cannot be resolved."""


class SubprocessExecutionError(FactoryError):
    """Raised when an external command fails or times out."""

    def __init__(
        self,
        message: str,
        command: list[str],
        returncode: int | None = None,
        stdout: str = "",
        stderr: str = "",
    ) -> None:
        super().__init__(message)
        self.command = command
        self.returncode = returncode
        self.stdout = stdout
        self.stderr = stderr


class BaselineTestFailureError(FactoryError):
    """Raised when the baseline test suite fails on the verified base commit."""

    def __init__(self, message: str, log_path: str) -> None:
        super().__init__(message)
        self.log_path = log_path
