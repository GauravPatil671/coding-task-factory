# Milestone 9: Docker & Harbor Validation Engine

## What Was Built

Milestone 9 implements the **Validation Engine** (`backend/evaluator/`), which runs Harbor 0.25.x `nop` and `oracle` passes, handles null-reward crashes separately, performs targeted mutation testing, and saves `validation_report.json`.

### Key Components

1. **`backend/evaluator/models.py`**
   - `HarborPassResult`, `MutationResult`, `TaskValidationResult`, and `ValidationReport`.
2. **`backend/evaluator/validator.py`**
   - `ValidationEngine.run_harbor_pass()`: Invokes `harbor run -p <task_dir> -a <nop|oracle> -k 1 -o <out_dir> --no-delete -y`.
   - `ValidationEngine.parse_reward()`: Extracts `reward.txt` or `result.json`; reports missing/null rewards as `execution_error` (never as a pass).
   - Honest environment detection: If `harbor` or `docker` is missing on the host, records `environment_unavailable` with a clear message.
3. **`backend/evaluator/mutation.py`**
   - `run_mutation_check()`: Injects a targeted bug into each task's reference solution workspace, runs `test_feature.py`, verifies the mutant is killed (test suite fails), and restores the workspace cleanly.
4. **`main.py` (`validate` command)**
   - Runs `ValidationEngine.validate_all()` and writes `output/reports/validation_report.json`.
