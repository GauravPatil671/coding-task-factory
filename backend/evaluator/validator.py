"""ValidationEngine: runs Harbor NOP and ORACLE validation passes and handles crashes."""

import json
import logging
import os
from pathlib import Path
import shutil
import sys
import time
from typing import Literal

from backend.core.subprocess_utils import run_command
from backend.evaluator.models import (
    HarborPassResult,
    MutationResult,
    TaskValidationResult,
    ValidationReport,
)
from backend.evaluator.mutation import run_mutation_check

logger = logging.getLogger("coding_task_factory.evaluator")


class ValidationEngine:
    """Executes Harbor 0.25.x NOP and ORACLE passes and produces validation_report.json."""

    def __init__(self, command_timeout: int = 600) -> None:
        self.command_timeout = command_timeout

    @staticmethod
    def _find_executable(name: str) -> str | None:
        """Locate an executable on PATH, in the active venv Scripts/bin, or standard Docker paths."""
        found = shutil.which(name)
        if found:
            return found

        exe_dir = Path(sys.executable).resolve().parent
        for candidate_name in (f"{name}.exe", name):
            venv_candidate = exe_dir / candidate_name
            if venv_candidate.exists():
                return str(venv_candidate)

        if name == "docker":
            for docker_dir in (
                Path.home() / "AppData" / "Local" / "Programs" / "DockerDesktop" / "resources" / "bin",
                Path("C:/Program Files/Docker/Docker/resources/bin"),
            ):
                candidate = docker_dir / "docker.exe"
                if candidate.exists():
                    return str(candidate)
        return None

    def check_environment(self) -> tuple[bool, bool]:
        """Check whether `harbor` and `docker` CLIs are available on the host."""
        harbor_ok = self._find_executable("harbor") is not None
        docker_bin = self._find_executable("docker")
        docker_ok = docker_bin is not None
        if docker_ok and docker_bin is not None:
            res = run_command([docker_bin, "info"], timeout=15, check=False)
            docker_ok = res.returncode == 0
        return harbor_ok, docker_ok

    def parse_reward(self, output_dir: Path) -> float | None:
        """Extract numerical reward from Harbor's output directory (reward.txt or result.json)."""
        if not output_dir.exists():
            return None

        for reward_file in output_dir.rglob("reward.txt"):
            raw = reward_file.read_text(encoding="utf-8", errors="replace").strip()
            try:
                return float(raw)
            except ValueError:
                continue

        for result_file in output_dir.rglob("result.json"):
            try:
                data = json.loads(result_file.read_text(encoding="utf-8"))
                if isinstance(data, dict) and data.get("reward") is not None:
                    return float(data["reward"])
            except Exception:
                continue

        return None

    def run_harbor_pass(
        self,
        task_dir: Path,
        agent: Literal["nop", "oracle"],
        output_dir: Path,
        log_dir: Path,
    ) -> HarborPassResult:
        """Run a single Harbor pass (`nop` or `oracle`) and validate reward strictly."""
        expected_reward = 0.0 if agent == "nop" else 1.0
        harbor_bin = self._find_executable("harbor")
        docker_bin = self._find_executable("docker")
        docker_ok = docker_bin is not None

        if harbor_bin is None or not docker_ok:
            missing = []
            if harbor_bin is None:
                missing.append("harbor CLI")
            if not docker_ok:
                missing.append("docker CLI")
            return HarborPassResult(
                agent=agent,
                status="environment_unavailable",
                reward=None,
                exit_code=None,
                output_dir=output_dir,
                error_message=f"Missing required runtime(s) on host: {', '.join(missing)}",
            )

        env = os.environ.copy()
        extra_dirs = [str(Path(harbor_bin).resolve().parent)]
        if docker_bin is not None:
            extra_dirs.append(str(Path(docker_bin).resolve().parent))
        env["PATH"] = os.pathsep.join(extra_dirs) + os.pathsep + env.get("PATH", "")

        output_dir.mkdir(parents=True, exist_ok=True)
        log_dir.mkdir(parents=True, exist_ok=True)
        log_path = (log_dir / f"{task_dir.name}_{agent}.log").resolve()

        cmd = [
            harbor_bin,
            "run",
            "-p",
            str(task_dir),
            "-a",
            agent,
            "-k",
            "1",
            "-o",
            str(output_dir),
            "--no-delete",
            "-y",
        ]

        start = time.monotonic()
        res = run_command(cmd, timeout=self.command_timeout, check=False, env=env)
        duration = round(time.monotonic() - start, 3)

        log_path.write_text(
            f"Command: {' '.join(cmd)}\nExit Code: {res.returncode}\n"
            f"STDOUT:\n{res.stdout}\nSTDERR:\n{res.stderr}\n",
            encoding="utf-8",
        )

        reward = self.parse_reward(output_dir)
        if reward is None:
            return HarborPassResult(
                agent=agent,
                status="execution_error",
                reward=None,
                exit_code=res.returncode,
                output_dir=output_dir,
                log_path=log_path,
                error_message="Null reward: Harbor run crashed or failed to produce reward.txt/result.json.",
                duration_seconds=duration,
            )

        passed = abs(reward - expected_reward) < 1e-6
        return HarborPassResult(
            agent=agent,
            status="passed" if passed else "failed",
            reward=reward,
            exit_code=res.returncode,
            output_dir=output_dir,
            log_path=log_path,
            error_message=None if passed else f"Expected reward {expected_reward}, got {reward}.",
            duration_seconds=duration,
        )

    def validate_all(
        self,
        tasks_dir: Path,
        eval_out_dir: Path,
        log_dir: Path,
        workspace_root: Path | None = None,
        run_mutations: bool = True,
    ) -> ValidationReport:
        """Validate all task-* directories under `tasks_dir` with NOP, ORACLE, and mutation checks."""
        harbor_ok, docker_ok = self.check_environment()
        task_dirs = sorted(
            [d for d in tasks_dir.iterdir() if d.is_dir() and d.name.startswith("task-")],
            key=lambda p: p.name,
        )

        results: list[TaskValidationResult] = []
        passed_count = 0
        failed_count = 0
        exec_errors = 0

        for tdir in task_dirs:
            nop_res = self.run_harbor_pass(
                task_dir=tdir,
                agent="nop",
                output_dir=eval_out_dir / tdir.name / "nop",
                log_dir=log_dir,
            )
            oracle_res = self.run_harbor_pass(
                task_dir=tdir,
                agent="oracle",
                output_dir=eval_out_dir / tdir.name / "oracle",
                log_dir=log_dir,
            )

            mut_res: MutationResult | None = None
            if run_mutations and workspace_root is not None:
                mut_res = run_mutation_check(
                    task_id=tdir.name,
                    task_dir=tdir,
                    solution_workspace=workspace_root / f"solution_{tdir.name}",
                )

            overall = nop_res.status == "passed" and oracle_res.status == "passed"
            if overall:
                passed_count += 1
            elif nop_res.status in {"execution_error", "environment_unavailable"} or oracle_res.status in {
                "execution_error",
                "environment_unavailable",
            }:
                exec_errors += 1
            else:
                failed_count += 1

            results.append(
                TaskValidationResult(
                    task_id=tdir.name,
                    nop_result=nop_res,
                    oracle_result=oracle_res,
                    mutation_result=mut_res,
                    overall_passed=overall,
                )
            )

        return ValidationReport(
            harbor_available=harbor_ok,
            docker_available=docker_ok,
            tasks_dir=tasks_dir.resolve(),
            total_tasks=len(task_dirs),
            passed_tasks=passed_count,
            failed_tasks=failed_count,
            execution_errors=exec_errors,
            results=results,
        )

    def save_report(self, report: ValidationReport, output_path: Path) -> Path:
        """Save ValidationReport as JSON."""
        output_path.parent.mkdir(parents=True, exist_ok=True)
        output_path.write_text(report.model_dump_json(indent=2), encoding="utf-8")
        logger.info("Saved validation report to %s", output_path)
        return output_path
