# Milestone 8: Harbor 0.25.x Packaging

## What Was Built

Milestone 8 implements the **Harbor Packager** (`backend/harbor/`) and wires the full `python main.py generate --repo <path> --count 5` command, producing complete **Harbor 0.25.x** task directories for `task-001` through `task-005`.

### Task Package Layout

Each generated directory (`output/tasks/task-00X/`) contains:
- `instruction.md`: Self-contained task specification.
- `task.toml`: Harbor 0.25.x configuration (`version = "1.0"`, `[metadata]`, `[verifier]`, `[agent]`, `[environment]`).
- `environment/Dockerfile`: `python:3.13-slim` container cloning `pallets/click` at the exact verified 40-character base commit `cf19179e8e2fd54c601378cec9e0d21bb12b6fb1` and installing `pip install -e . pytest`.
- `solution/changes.patch` & `solution/solve.sh`: Isolated reference solution patch and LF-normalized apply script.
- `tests/test.sh`, `tests/test_feature.py`, `tests/fail_to_pass.json`, `tests/pass_to_pass.json`: LF-normalized Harbor verifier script writing `1` or `0` to `/logs/verifier/reward.txt`.
