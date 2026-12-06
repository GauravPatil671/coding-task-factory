"""HarborPackager: packages generated tasks into Harbor 0.25.x compliant directories."""

import json
import logging
from pathlib import Path
import tomllib

from jinja2 import Environment, FileSystemLoader

from backend.core.exceptions import FactoryError
from backend.harbor.models import HarborTaskPackage
from backend.variation.models import SelectedTask

logger = logging.getLogger("coding_task_factory.harbor")


class HarborPackagingError(FactoryError):
    """Raised when a Harbor task package is missing required artifacts or invalid."""


class HarborPackager:
    """Generates and validates Harbor 0.25.x task packages."""

    def __init__(self, template_dir: Path | None = None) -> None:
        default_dir = Path(__file__).resolve().parents[2] / "templates"
        self.template_dir = template_dir or default_dir
        self.env = Environment(
            loader=FileSystemLoader(str(self.template_dir)),
            trim_blocks=True,
            lstrip_blocks=True,
        )

    def package_task(
        self,
        selected_task: SelectedTask,
        task_dir: Path,
        commit_hash: str,
        repo_url: str = "https://github.com/pallets/click.git",
    ) -> HarborTaskPackage:
        """Write task.toml, environment/Dockerfile, and tests/test.sh, and verify structure."""
        task_id = selected_task.task_id
        cand = selected_task.candidate
        resolved_dir = task_dir.resolve()
        resolved_dir.mkdir(parents=True, exist_ok=True)

        # 1. task.toml
        tags = ["python", "click", cand.category]
        task_toml_text = self.env.get_template("task.toml.j2").render(
            difficulty="medium",
            category=cand.category,
            tags_toml=json.dumps(tags),
            commit_hash=commit_hash,
            repo_url=repo_url,
        )
        task_toml_path = resolved_dir / "task.toml"
        task_toml_path.write_bytes(task_toml_text.replace("\r\n", "\n").encode("utf-8"))
        # Validate generated TOML parses cleanly
        tomllib.loads(task_toml_path.read_text(encoding="utf-8"))

        # 2. environment/Dockerfile
        env_dir = resolved_dir / "environment"
        env_dir.mkdir(parents=True, exist_ok=True)
        dockerfile_text = self.env.get_template("Dockerfile.j2").render(
            repo_url=repo_url,
            commit_hash=commit_hash,
        )
        dockerfile_path = env_dir / "Dockerfile"
        dockerfile_path.write_bytes(dockerfile_text.replace("\r\n", "\n").encode("utf-8"))

        # 3. tests/test.sh (LF line endings for Linux container execution)
        tests_dir = resolved_dir / "tests"
        tests_dir.mkdir(parents=True, exist_ok=True)
        test_sh_text = self.env.get_template("test.sh.j2").render()
        test_sh_path = tests_dir / "test.sh"
        test_sh_path.write_bytes(test_sh_text.replace("\r\n", "\n").encode("utf-8"))

        # 4. Verify all required Harbor 0.25.x files exist
        instruction_path = resolved_dir / "instruction.md"
        solve_sh_path = resolved_dir / "solution" / "solve.sh"
        patch_path = resolved_dir / "solution" / "changes.patch"
        feature_test_path = tests_dir / "test_feature.py"
        fail_to_pass_path = tests_dir / "fail_to_pass.json"
        pass_to_pass_path = tests_dir / "pass_to_pass.json"

        required = [
            instruction_path,
            task_toml_path,
            dockerfile_path,
            solve_sh_path,
            patch_path,
            test_sh_path,
            feature_test_path,
            fail_to_pass_path,
            pass_to_pass_path,
        ]
        missing = [str(p.relative_to(resolved_dir)) for p in required if not p.exists()]
        if missing:
            raise HarborPackagingError(
                f"Task {task_id} is missing required Harbor files: {', '.join(missing)}"
            )

        logger.info("Packaged Harbor 0.25.x task %s at %s", task_id, resolved_dir)
        return HarborTaskPackage(
            task_id=task_id,
            task_dir=resolved_dir,
            instruction_path=instruction_path,
            task_toml_path=task_toml_path,
            dockerfile_path=dockerfile_path,
            solve_sh_path=solve_sh_path,
            patch_path=patch_path,
            test_sh_path=test_sh_path,
            feature_test_path=feature_test_path,
            fail_to_pass_path=fail_to_pass_path,
            pass_to_pass_path=pass_to_pass_path,
            commit_hash=commit_hash,
            is_complete=True,
        )
