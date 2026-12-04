# Milestone 1: Project Setup & Repository Manager

## What Was Built

Milestone 1 establishes the foundation of the **Coding Task Factory** and implements the **Repository Manager** (`backend/repository/`), which safely inspects a target Git repository, creates an isolated working copy at a verified commit, installs dependencies, and runs the baseline test suite.

### Key Components

1. **`backend/core/config.py`**
   - Uses `pydantic-settings` and `PyYAML` to load settings from `config/default.yaml` (and optional `CTF_*` environment variables).
2. **`backend/core/exceptions.py`**
   - Defines clear, specific error classes: `InvalidRepositoryError`, `DirtyRepositoryError`, `CommitResolutionError`, `SubprocessExecutionError`, and `BaselineTestFailureError`.
3. **`backend/core/logging_config.py`**
   - Sets up `Rich` console logging plus structured file logging under `output/logs/`.
4. **`backend/core/subprocess_utils.py`**
   - Runs external commands (`git`, `pip`, `pytest`) safely with `shell=False`, explicit timeouts, and captured `stdout`/`stderr`.
5. **`backend/repository/models.py` & `backend/repository/manager.py`**
   - `RepositoryManager.validate_repository()`: Verifies a path is a Git repository and checks its working tree status without modifying it.
   - `RepositoryManager.resolve_commit_hash()`: Resolves any branch, tag, or commit reference to its full 40-character SHA-1 hash.
   - `RepositoryManager.create_isolated_workspace()`: Creates a separate local clone checked out at the exact base commit so the original repository is never touched.
   - `RepositoryManager.setup_isolated_venv()`: Creates a `.venv` inside the isolated workspace and runs `pip install -e .` + `pip install pytest`.
   - `RepositoryManager.run_baseline_tests()`: Runs `pytest`, saves the full log to `output/logs/`, and raises `BaselineTestFailureError` if any test fails.
6. **`main.py`**
   - Provides the `typer` CLI with `verify-base` implemented and placeholder commands for upcoming milestones.

## Usage

```bash
# Run factory unit tests
python -m pytest

# Verify a local pallets/click repository at a stable tag/commit
python main.py verify-base --repo .external/click --ref 8.1.8
```
