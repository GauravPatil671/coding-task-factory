"""ReferenceSolutionGenerator: implements each task in isolation, creates patches, and verifies."""

import logging
import os
from pathlib import Path
import sys
import time

from backend.core.exceptions import FactoryError
from backend.core.subprocess_utils import run_command
from backend.repository import RepositoryManager
from backend.solution.implementations import IMPLEMENTATIONS
from backend.solution.models import SolutionArtifact
from backend.variation.models import SelectedTask

logger = logging.getLogger("coding_task_factory.solution")


class ReferenceSolutionError(FactoryError):
    """Raised when a reference solution cannot be generated or fails verification."""


class ReferenceSolutionGenerator:
    """Generates and verifies isolated reference solutions and Git patches per task."""

    def __init__(self, command_timeout: int = 300) -> None:
        self.command_timeout = command_timeout
        self.repo_manager = RepositoryManager(command_timeout=command_timeout)

    def generate_for_task(
        self,
        selected_task: SelectedTask,
        source_repo: Path,
        commit_hash: str,
        workspace_root: Path,
        task_dir: Path,
        run_existing_tests: bool = True,
    ) -> SolutionArtifact:
        """Create isolated workspace, implement feature, generate patch, and verify."""
        start = time.monotonic()
        task_id = selected_task.task_id
        candidate_id = selected_task.candidate.candidate_id

        impl_fn = IMPLEMENTATIONS.get(candidate_id)
        if impl_fn is None:
            raise ReferenceSolutionError(
                f"No reference implementation registered for candidate '{candidate_id}'."
            )

        ws_dir = workspace_root / f"solution_{task_id}"
        ws = self.repo_manager.create_isolated_workspace(
            source_repo=source_repo,
            ref=commit_hash,
            workspace_dir=ws_dir,
            overwrite=True,
        )

        modified_files = impl_fn(ws.workspace_path)

        diff_res = run_command(
            ["git", "diff", "--no-color"],
            cwd=ws.workspace_path,
            timeout=self.command_timeout,
        )
        if not diff_res.stdout.strip():
            raise ReferenceSolutionError(f"Reference implementation for {task_id} produced an empty diff.")

        solution_dir = task_dir / "solution"
        solution_dir.mkdir(parents=True, exist_ok=True)

        patch_path = (solution_dir / "changes.patch").resolve()
        # Normalize to LF so git apply works seamlessly inside Linux Docker containers
        patch_text = diff_res.stdout.replace("\r\n", "\n")
        patch_path.write_bytes(patch_text.encode("utf-8"))

        solve_script_path = (solution_dir / "solve.sh").resolve()
        solve_script = (
            "#!/bin/bash\n"
            "set -euo pipefail\n\n"
            'SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"\n'
            'git apply "${SCRIPT_DIR}/changes.patch"\n'
        )
        solve_script_path.write_bytes(solve_script.encode("utf-8"))

        # Verify patch applies cleanly on a fresh isolated base checkout
        check_ws = self.repo_manager.create_isolated_workspace(
            source_repo=source_repo,
            ref=commit_hash,
            workspace_dir=workspace_root / f"patch_check_{task_id}",
            overwrite=True,
        )
        apply_check = run_command(
            ["git", "apply", "--check", str(patch_path)],
            cwd=check_ws.workspace_path,
            timeout=self.command_timeout,
            check=False,
        )
        patch_applies_cleanly = apply_check.returncode == 0
        if not patch_applies_cleanly:
            raise ReferenceSolutionError(
                f"Generated patch for {task_id} failed `git apply --check`: {apply_check.stderr}"
            )

        existing_tests_passed = True
        existing_tests_exit_code = 0
        if run_existing_tests:
            venv_python = self.repo_manager.setup_isolated_venv(ws)
            pytest_res = run_command(
                [str(venv_python), "-m", "pytest", "-q"],
                cwd=ws.workspace_path,
                timeout=self.command_timeout,
                check=False,
            )
            existing_tests_exit_code = pytest_res.returncode
            existing_tests_passed = pytest_res.returncode == 0
            if not existing_tests_passed:
                raise ReferenceSolutionError(
                    f"Existing tests failed after applying {task_id} solution "
                    f"(exit={pytest_res.returncode}):\n"
                    f"STDOUT:\n{pytest_res.stdout[-1500:]}\n"
                    f"STDERR:\n{pytest_res.stderr[-1000:]}"
                )

        duration = round(time.monotonic() - start, 3)
        logger.info("Generated and verified reference solution for %s in %.2fs", task_id, duration)

        return SolutionArtifact(
            task_id=task_id,
            candidate_id=candidate_id,
            commit_hash=commit_hash,
            workspace_path=ws.workspace_path,
            patch_path=patch_path,
            solve_script_path=solve_script_path,
            modified_files=modified_files,
            patch_applies_cleanly=patch_applies_cleanly,
            existing_tests_passed=existing_tests_passed,
            existing_tests_exit_code=existing_tests_exit_code,
            duration_seconds=duration,
        )
