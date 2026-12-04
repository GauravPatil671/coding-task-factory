# Milestone 6: Reference Solution Generation

## What Was Built

Milestone 6 implements the **Reference Solution Generator** (`backend/solution/`), which creates a separate isolated working copy for each of the five selected tasks, implements the proposed feature, exports a clean Git patch (`changes.patch`) and Harbor `solve.sh` script, verifies `git apply --check` on a clean checkout, and runs the full existing Click `pytest` suite to ensure zero regressions.

### Key Components

1. **`backend/solution/models.py`**
   - `SolutionArtifact`: Records patch paths, modified files, `patch_applies_cleanly`, `existing_tests_passed`, exit code, and duration.
2. **`backend/solution/implementations.py`**
   - Isolated, deterministic reference implementations for all five tasks:
     - `task-001`: `Option(conflicts_with=...)` validation in `click.core`
     - `task-002`: `Group` command `aliases` registration, lookup, and help formatting in `click.core`
     - `task-003`: `ByteSize(ParamType)` in `click.types` + `click` export
     - `task-004`: `Command.get_help_markdown()` in `click.core`
     - `task-005`: `CliRunner.invoke(..., env_file=...)` in `click.testing`
3. **`backend/solution/generator.py`**
   - `ReferenceSolutionGenerator.generate_for_task()`: Guarantees complete isolation per task, writes LF-normalized `solution/changes.patch` and `solution/solve.sh`, verifies clean patch application, and runs the full existing Click test suite.
