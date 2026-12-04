"""Repository Manager for validating Git repos, isolating workspaces, and verifying baselines."""

import logging
import os
from pathlib import Path
import shutil
import stat
import sys

from backend.core.exceptions import (
    BaselineTestFailureError,
    CommitResolutionError,
    DirtyRepositoryError,
    InvalidRepositoryError,
    SubprocessExecutionError,
)
from backend.core.subprocess_utils import CommandResult, run_command
from backend.repository.models import (
    BaselineReport,
    IsolatedWorkspace,
    RepoStatus,
)

logger = logging.getLogger("coding_task_factory.repository")


class RepositoryManager:
    """Manages safe Git inspection, isolated checkouts, and baseline test verification."""

    def __init__(self, command_timeout: int = 300) -> None:
        """Initialize RepositoryManager with a default subprocess timeout."""
        self.command_timeout = command_timeout

    def validate_repository(self, repo_path: Path, require_clean: bool = False) -> RepoStatus:
        """Validate that repo_path is a Git repository and inspect its status.

        Never modifies the target repository.
        """
        resolved = repo_path.resolve()
        if not resolved.exists() or not resolved.is_dir():
            raise InvalidRepositoryError(f"Repository path does not exist or is not a directory: {resolved}")

        try:
            inside_check = run_command(
                ["git", "rev-parse", "--is-inside-work-tree"],
                cwd=resolved,
                timeout=self.command_timeout,
            )
        except SubprocessExecutionError as exc:
            raise InvalidRepositoryError(f"Not a valid Git repository: {resolved}") from exc

        if inside_check.stdout.strip().lower() != "true":
            raise InvalidRepositoryError(f"Path is not inside a Git work tree: {resolved}")

        head_commit = self.resolve_commit_hash(resolved, "HEAD")

        branch_res = run_command(
            ["git", "rev-parse", "--abbrev-ref", "HEAD"],
            cwd=resolved,
            timeout=self.command_timeout,
        )
        branch_name = branch_res.stdout.strip()
        current_branch = None if branch_name == "HEAD" else branch_name

        status_res = run_command(
            ["git", "status", "--porcelain"],
            cwd=resolved,
            timeout=self.command_timeout,
        )
        dirty_files = [line.strip() for line in status_res.stdout.splitlines() if line.strip()]
        is_clean = len(dirty_files) == 0

        if require_clean and not is_clean:
            raise DirtyRepositoryError(
                f"Repository at {resolved} has uncommitted changes: {', '.join(dirty_files)}"
            )

        return RepoStatus(
            repo_path=resolved,
            is_valid_git_repo=True,
            is_clean=is_clean,
            head_commit=head_commit,
            current_branch=current_branch,
            dirty_files=dirty_files,
        )

    def resolve_commit_hash(self, repo_path: Path, ref: str) -> str:
        """Resolve a branch, tag, or commit reference to a full 40-character SHA-1 hash."""
        resolved = repo_path.resolve()
        try:
            result = run_command(
                ["git", "rev-parse", "--verify", f"{ref}^{{commit}}"],
                cwd=resolved,
                timeout=self.command_timeout,
            )
        except SubprocessExecutionError as exc:
            raise CommitResolutionError(
                f"Could not resolve Git reference '{ref}' in {resolved}: {exc.stderr.strip()}"
            ) from exc

        commit_hash = result.stdout.strip().lower()
        if len(commit_hash) != 40 or not all(c in "0123456789abcdef" for c in commit_hash):
            raise CommitResolutionError(
                f"Resolved reference '{ref}' did not return a 40-character SHA-1 hash: {commit_hash!r}"
            )
        return commit_hash

    def create_isolated_workspace(
        self,
        source_repo: Path,
        ref: str,
        workspace_dir: Path,
        overwrite: bool = True,
    ) -> IsolatedWorkspace:
        """Create an isolated local clone checked out at the exact commit for `ref`.

        The original repository at `source_repo` is never modified.
        """
        self.validate_repository(source_repo, require_clean=False)
        commit_hash = self.resolve_commit_hash(source_repo, ref)

        target_dir = workspace_dir.resolve()
        if target_dir.exists():
            if not overwrite:
                raise FileExistsError(f"Workspace directory already exists: {target_dir}")
            self._remove_tree(target_dir)

        target_dir.parent.mkdir(parents=True, exist_ok=True)

        logger.info("Creating isolated clone at %s for commit %s", target_dir, commit_hash)
        run_command(
            ["git", "clone", "--local", "--no-checkout", str(source_repo.resolve()), str(target_dir)],
            timeout=self.command_timeout,
        )
        run_command(
            ["git", "checkout", "--detach", commit_hash],
            cwd=target_dir,
            timeout=self.command_timeout,
        )

        actual_head = self.resolve_commit_hash(target_dir, "HEAD")
        if actual_head != commit_hash:
            raise CommitResolutionError(
                f"Isolated workspace HEAD {actual_head} does not match expected {commit_hash}"
            )

        return IsolatedWorkspace(
            source_repo=source_repo.resolve(),
            workspace_path=target_dir,
            commit_hash=commit_hash,
            ref_name=ref,
        )

    def setup_isolated_venv(self, workspace: IsolatedWorkspace) -> Path:
        """Create a Python virtual environment inside the isolated workspace and install deps."""
        venv_dir = workspace.workspace_path / ".venv"
        logger.info("Creating isolated virtual environment at %s", venv_dir)
        run_command(
            [sys.executable, "-m", "venv", str(venv_dir)],
            cwd=workspace.workspace_path,
            timeout=self.command_timeout,
        )

        venv_python = self._get_venv_python(venv_dir)
        logger.info("Installing target repository in editable mode (pip install -e .)...")
        run_command(
            [str(venv_python), "-m", "pip", "install", "--upgrade", "pip"],
            cwd=workspace.workspace_path,
            timeout=self.command_timeout,
        )
        run_command(
            [str(venv_python), "-m", "pip", "install", "-e", "."],
            cwd=workspace.workspace_path,
            timeout=self.command_timeout,
        )
        run_command(
            [str(venv_python), "-m", "pip", "install", "pytest"],
            cwd=workspace.workspace_path,
            timeout=self.command_timeout,
        )
        workspace.venv_python = venv_python
        return venv_python

    def run_baseline_tests(
        self,
        workspace: IsolatedWorkspace,
        log_dir: Path,
        python_executable: Path | None = None,
    ) -> BaselineReport:
        """Run pytest in the isolated workspace, save logs, and halt if any test fails."""
        python_bin = python_executable or workspace.venv_python or Path(sys.executable)
        log_dir.mkdir(parents=True, exist_ok=True)
        log_path = (log_dir / f"baseline_{workspace.commit_hash[:12]}.log").resolve()

        logger.info("Running baseline pytest suite in %s...", workspace.workspace_path)
        result: CommandResult = run_command(
            [str(python_bin), "-m", "pytest"],
            cwd=workspace.workspace_path,
            timeout=self.command_timeout,
            check=False,
        )

        log_content = (
            f"Repository: {workspace.source_repo}\n"
            f"Workspace:  {workspace.workspace_path}\n"
            f"Ref:        {workspace.ref_name}\n"
            f"Commit:     {workspace.commit_hash}\n"
            f"Exit Code:  {result.returncode}\n"
            f"Duration:   {result.duration_seconds}s\n"
            f"{'=' * 72}\n"
            f"STDOUT:\n{result.stdout}\n"
            f"{'=' * 72}\n"
            f"STDERR:\n{result.stderr}\n"
        )
        log_path.write_text(log_content, encoding="utf-8")

        report = BaselineReport(
            source_repo=workspace.source_repo,
            workspace_path=workspace.workspace_path,
            commit_hash=workspace.commit_hash,
            ref_name=workspace.ref_name,
            passed=(result.returncode == 0),
            exit_code=result.returncode,
            duration_seconds=result.duration_seconds,
            log_path=log_path,
        )

        if not report.passed:
            raise BaselineTestFailureError(
                message=(
                    f"Baseline test suite FAILED (exit code {result.returncode}) "
                    f"at commit {workspace.commit_hash}. See log: {log_path}"
                ),
                log_path=str(log_path),
            )

        logger.info("Baseline tests PASSED in %.2fs. Log saved to %s", result.duration_seconds, log_path)
        return report

    def verify_baseline(
        self,
        source_repo: Path,
        ref: str,
        workspace_dir: Path,
        log_dir: Path,
        use_venv: bool = True,
    ) -> BaselineReport:
        """Full Milestone 1 workflow: validate repo, isolate commit, install deps, and run pytest."""
        workspace = self.create_isolated_workspace(
            source_repo=source_repo,
            ref=ref,
            workspace_dir=workspace_dir,
            overwrite=True,
        )
        if use_venv:
            self.setup_isolated_venv(workspace)
        return self.run_baseline_tests(workspace=workspace, log_dir=log_dir)

    @staticmethod
    def _remove_tree(path: Path) -> None:
        """Remove a directory tree, clearing Windows read-only attributes (e.g. .git packs)."""

        def _handle_readonly(func, target, exc_info):  # type: ignore[no-untyped-def]
            os.chmod(target, stat.S_IWRITE)
            func(target)

        shutil.rmtree(path, onexc=_handle_readonly)

    @staticmethod
    def _get_venv_python(venv_dir: Path) -> Path:
        """Return the Python executable path inside a virtual environment (Windows & POSIX)."""
        if sys.platform.startswith("win"):
            candidate = venv_dir / "Scripts" / "python.exe"
        else:
            candidate = venv_dir / "bin" / "python"
        if not candidate.exists():
            raise FileNotFoundError(f"Virtualenv Python executable not found at: {candidate}")
        return candidate
