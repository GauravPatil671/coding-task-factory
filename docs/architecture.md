# Coding Task Factory – Technical Architecture

## 1. System Overview

The **Coding Task Factory** is a modular, reproducible Python pipeline that transforms an unmodified open-source Git repository (`pallets/click` at verified commit `cf19179e8e2fd54c601378cec9e0d21bb12b6fb1`, tag `8.5.1`) into five distinct, Harbor 0.25.x compatible feature-development task packages.

```text
Target Repo (pallets/click @ 8.5.1)
   │
   ▼
[1. RepositoryManager] ──▶ Isolated baseline clone + .venv + pytest verification
   │
   ▼
[2. RepositoryAnalyzer] ──▶ repository_analysis.json (AST, deps, tests, module graph)
   │
   ▼
[3. FeatureDiscoveryEngine] ──▶ feature_candidates.json (scored, rule/symbol-filtered)
   │
   ▼
[4. TaskVariationEngine] ──▶ task_diversity_report.json (5 distinct tasks, pairwise similarity)
   │
   ▼
[5–8. Generator / Solution / Testing / HarborPackager]
   ├── instruction.md (self-contained task spec)
   ├── task.toml (Harbor 0.25.x manifest)
   ├── environment/Dockerfile (python:3.13-slim @ exact base commit)
   ├── solution/ (changes.patch + solve.sh, isolated per task)
   └── tests/ (test.sh, test_feature.py, fail_to_pass.json, pass_to_pass.json)
   │
   ▼
[9. ValidationEngine] ──▶ validation_report.json (Harbor NOP/ORACLE + mutation testing)
   │
   ▼
[10. ReportingEngine] ──▶ final_summary.md
```

## 2. Isolation & Security Guarantees

- **Zero Modification of Source Repo**: All checkouts use `git clone --local` into `output/workspaces/` at a detached 40-character SHA-1 commit.
- **Per-Task Isolation**: Each task's reference solution is developed and tested in its own `output/workspaces/solution_task-00X/` directory and `.venv`, preventing cross-task leakage.
- **Safe Subprocess Execution**: All `git`, `pip`, `pytest`, and `harbor` calls use `subprocess.run(..., shell=False)` with explicit timeouts.
- **Optional LLM Layer**: Disabled by default (`use_llm=False`); when enabled, reads API keys strictly from environment variables (`GEMINI_API_KEY`, `ANTHROPIC_API_KEY`, `OPENAI_API_KEY`) and never sends secrets.

## 3. Reproducible Execution

```bash
pip install -r requirements.txt
python -m pytest
python main.py verify-base --repo .external/click --ref 8.5.1
python main.py run-all --repo .external/click --ref 8.5.1 --count 5
```

> **Note on Harbor/Docker Validation:** `python main.py validate --tasks output/tasks` invokes `harbor run` for both `nop` (expected reward `0.0`) and `oracle` (expected reward `1.0`). When `docker` or `harbor` is absent on the host, the engine reports `environment_unavailable` honestly and never fabricates a passing reward.

## 4. Declared Models, Frameworks & Tools

- **Target Repository:** `pallets/click` (`8.5.1`, commit `cf19179e8e2fd54c601378cec9e0d21bb12b6fb1`, BSD-3-Clause)
- **Pipeline Runtime:** Python 3.13.9, Pydantic 2.x, Typer, Rich, Jinja2, PyYAML, pytest 9.2.0
- **Container & Evaluation Framework:** Docker Engine (`29.10.1`), Harbor (`0.25.0`)
- **Optional LLM Integration:** Google Gemini (`google-genai`, default model `gemini-3.5-flash-lite`), Anthropic, and OpenAI via environment variables only
- **Development Agent:** Antigravity IDE coding agent used to scaffold, test, and verify the pipeline
