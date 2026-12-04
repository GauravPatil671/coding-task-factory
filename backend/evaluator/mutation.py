"""Targeted mutation testing to verify generated feature tests catch broken implementations."""

from pathlib import Path

from backend.core.subprocess_utils import run_command
from backend.evaluator.models import MutationResult
from backend.repository.manager import RepositoryManager

_MUTATIONS: dict[str, tuple[str, str, str, str]] = {
    "task-001": (
        "src/click/core.py",
        "self._validate_option_conflicts(ctx)",
        "pass  # MUTANT: skip conflict validation",
        "Disable conflicts_with validation in Command.parse_args",
    ),
    "task-002": (
        "src/click/core.py",
        "target_name = self._aliases.get(cmd_name)",
        "target_name = None  # MUTANT: break alias lookup",
        "Break Group.get_command alias resolution",
    ),
    "task-003": (
        "src/click/types.py",
        "result = int(round(float(num_str) * multiplier))",
        "result = int(round(float(num_str)))  # MUTANT: ignore unit multiplier",
        "Ignore unit multiplier in ByteSize.convert",
    ),
    "task-004": (
        "src/click/core.py",
        'return "\\n".join(lines).rstrip() + "\\n"',
        'return ""  # MUTANT: return empty markdown help',
        "Return empty string from Command.get_help_markdown",
    ),
    "task-005": (
        "src/click/testing.py",
        "if env_file is not None:",
        "if False and env_file is not None:  # MUTANT: ignore env_file",
        "Ignore env_file parameter in CliRunner.invoke",
    ),
}


def run_mutation_check(
    task_id: str,
    task_dir: Path,
    solution_workspace: Path,
    timeout: int = 120,
) -> MutationResult | None:
    """Inject a targeted mutant into solution_workspace, run test_feature.py, and restore."""
    spec = _MUTATIONS.get(task_id)
    if spec is None or not solution_workspace.exists():
        return None

    rel_file, target, replacement, description = spec
    file_path = solution_workspace / rel_file
    feature_test = (task_dir / "tests" / "test_feature.py").resolve()
    if not file_path.exists() or not feature_test.exists():
        return None

    original_text = file_path.read_text(encoding="utf-8")
    if target not in original_text:
        return None

    venv_python = RepositoryManager._get_venv_python(solution_workspace / ".venv")

    try:
        file_path.write_text(original_text.replace(target, replacement, 1), encoding="utf-8")
        res = run_command(
            [str(venv_python), "-m", "pytest", str(feature_test), "-q"],
            cwd=solution_workspace,
            timeout=timeout,
            check=False,
        )
        return MutationResult(
            task_id=task_id,
            mutant_description=description,
            mutant_killed=(res.returncode != 0),
            exit_code=res.returncode,
        )
    finally:
        file_path.write_text(original_text, encoding="utf-8")
