"""TestGenerator: creates feature tests, selects regression tests, and verifies fail-to-pass."""

import json
import logging
from pathlib import Path

from backend.analyzer.models import RepositoryAnalysis
from backend.core.exceptions import FactoryError
from backend.core.subprocess_utils import run_command
from backend.repository.manager import RepositoryManager
from backend.testing.models import TestGenerationArtifact
from backend.testing.test_suites import TEST_SUITES
from backend.variation.models import SelectedTask

logger = logging.getLogger("coding_task_factory.testing")


class TestGenerationError(FactoryError):
    """Raised when generated tests fail to satisfy fail-to-pass / pass-to-pass invariants."""


class TestGenerator:
    """Generates feature test suites, selects regression tests, and validates behavior."""

    def __init__(self, command_timeout: int = 300) -> None:
        self.command_timeout = command_timeout

    def select_regression_tests(
        self,
        selected_task: SelectedTask,
        analysis: RepositoryAnalysis,
        max_files: int = 3,
    ) -> list[str]:
        """Select relevant existing pytest files from RepositoryAnalysis module_relationships."""
        rel_map = {r.module_name: r for r in analysis.module_relationships}
        candidates: list[str] = []
        for mod in selected_task.candidate.target_modules:
            rel = rel_map.get(mod)
            if rel:
                for test_file in rel.covering_test_files:
                    if test_file not in candidates and not test_file.endswith("conftest.py"):
                        candidates.append(test_file)

        if not candidates and analysis.test_files:
            candidates = [
                t.relative_path
                for t in analysis.test_files
                if not t.relative_path.endswith("conftest.py")
            ][:max_files]

        return candidates[:max_files]

    def generate_for_task(
        self,
        selected_task: SelectedTask,
        analysis: RepositoryAnalysis,
        task_dir: Path,
        baseline_workspace: Path | None = None,
        solution_workspace: Path | None = None,
        verify_locally: bool = True,
    ) -> TestGenerationArtifact:
        """Write feature tests, fail_to_pass.json, pass_to_pass.json, and verify locally."""
        task_id = selected_task.task_id
        candidate_id = selected_task.candidate.candidate_id

        if candidate_id not in TEST_SUITES:
            raise TestGenerationError(f"No test suite template registered for '{candidate_id}'.")

        test_code, test_names = TEST_SUITES[candidate_id]
        tests_dir = task_dir / "tests"
        tests_dir.mkdir(parents=True, exist_ok=True)

        feature_test_path = (tests_dir / "test_feature.py").resolve()
        feature_test_path.write_bytes(test_code.replace("\r\n", "\n").encode("utf-8"))

        fail_to_pass_tests = [f"tests/test_feature.py::{name}" for name in test_names]
        pass_to_pass_tests = self.select_regression_tests(selected_task, analysis)

        fail_to_pass_path = (tests_dir / "fail_to_pass.json").resolve()
        fail_to_pass_path.write_text(json.dumps(fail_to_pass_tests, indent=2), encoding="utf-8")

        pass_to_pass_path = (tests_dir / "pass_to_pass.json").resolve()
        pass_to_pass_path.write_text(json.dumps(pass_to_pass_tests, indent=2), encoding="utf-8")

        base_fails_feature = False
        base_passes_reg = False
        sol_passes_all = False

        if verify_locally:
            if baseline_workspace is None or solution_workspace is None:
                raise TestGenerationError(
                    "baseline_workspace and solution_workspace are required when verify_locally=True."
                )

            base_python = RepositoryManager._get_venv_python(baseline_workspace / ".venv")
            sol_python = RepositoryManager._get_venv_python(solution_workspace / ".venv")

            # 1. Feature tests MUST FAIL on unmodified baseline
            base_feat_res = run_command(
                [str(base_python), "-m", "pytest", str(feature_test_path), "-q"],
                cwd=baseline_workspace,
                timeout=self.command_timeout,
                check=False,
            )
            base_fails_feature = base_feat_res.returncode != 0
            if not base_fails_feature:
                raise TestGenerationError(
                    f"Feature tests unexpectedly PASSED on baseline for {task_id}!"
                )

            # 2. Regression tests MUST PASS on unmodified baseline
            if pass_to_pass_tests:
                base_reg_res = run_command(
                    [str(base_python), "-m", "pytest", *pass_to_pass_tests, "-q"],
                    cwd=baseline_workspace,
                    timeout=self.command_timeout,
                    check=False,
                )
                base_passes_reg = base_reg_res.returncode == 0
                if not base_passes_reg:
                    raise TestGenerationError(
                        f"Selected regression tests failed on baseline for {task_id}:\n{base_reg_res.stdout}"
                    )
            else:
                base_passes_reg = True

            # 3. Feature tests MUST PASS on solution workspace
            sol_feat_res = run_command(
                [str(sol_python), "-m", "pytest", str(feature_test_path), "-q"],
                cwd=solution_workspace,
                timeout=self.command_timeout,
                check=False,
            )
            sol_reg_passed = True
            if pass_to_pass_tests:
                sol_reg_res = run_command(
                    [str(sol_python), "-m", "pytest", *pass_to_pass_tests, "-q"],
                    cwd=solution_workspace,
                    timeout=self.command_timeout,
                    check=False,
                )
                sol_reg_passed = sol_reg_res.returncode == 0
                if not sol_reg_passed:
                    raise TestGenerationError(
                        f"Regression tests failed on reference solution for {task_id}:\n"
                        f"{sol_reg_res.stdout}\n{sol_reg_res.stderr}"
                    )

            sol_passes_all = (sol_feat_res.returncode == 0) and sol_reg_passed
            if not sol_passes_all:
                raise TestGenerationError(
                    f"Feature tests failed on reference solution for {task_id}:\n"
                    f"{sol_feat_res.stdout}\n{sol_feat_res.stderr}"
                )

        logger.info("Generated and verified tests for %s", task_id)
        return TestGenerationArtifact(
            task_id=task_id,
            candidate_id=candidate_id,
            feature_test_path=feature_test_path,
            fail_to_pass_path=fail_to_pass_path,
            pass_to_pass_path=pass_to_pass_path,
            fail_to_pass_tests=fail_to_pass_tests,
            pass_to_pass_tests=pass_to_pass_tests,
            base_fails_feature_tests=base_fails_feature,
            base_passes_regression_tests=base_passes_reg,
            solution_passes_all_tests=sol_passes_all,
        )
