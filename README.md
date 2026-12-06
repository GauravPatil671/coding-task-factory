# Coding Task Factory (Innodata AI Hackathon – Track 1)

An automated, reproducible Python pipeline that inspects an unmodified open-source repository (`pallets/click`), discovers and selects five substantively distinct feature-development tasks, generates isolated reference implementations and behavior-focused `pytest` suites, packages each task to **Harbor 0.25.0** specifications, and validates every task inside isolated **Docker** containers (`nop` and `oracle` passes + mutation testing).

---

## Verified Target Repository

- **Repository:** `https://github.com/pallets/click`
- **Release Tag:** `8.5.1`
- **Verified Base Commit:** `cf19179e8e2fd54c601378cec9e0d21bb12b6fb1`
- **Baseline Test Suite:** `2357 passed, 101 skipped, 31000 deselected, 1 xfailed` (exit code `0`)

---

## Project Architecture

```text
coding-task-factory/
├── backend/
│   ├── core/          # Config, logging, custom exceptions, safe subprocess runner, optional LLM client
│   ├── repository/    # Git validation, isolated clones, .venv setup, baseline pytest verification
│   ├── analyzer/      # Python AST & tokenize parser, dependency & test mapping (repository_analysis.json)
│   ├── discovery/     # Feature candidate discovery, rule/symbol filtering, ranking (feature_candidates.json)
│   ├── variation/     # Semantic/symbol diversity selection of 5 distinct tasks (task_diversity_report.json)
│   ├── generator/     # Self-contained instruction.md rendering via Jinja2
│   ├── solution/      # Isolated per-task reference implementations, git diffs, and solve.sh
│   ├── testing/       # Behavior-focused pytest suites, fail_to_pass.json, pass_to_pass.json
│   ├── harbor/        # Harbor 0.25.0 packager (task.toml, Dockerfile, test.sh)
│   ├── evaluator/     # Harbor NOP/ORACLE Docker validation + targeted mutation testing
│   └── reporting/     # Aggregates all JSON reports into final_summary.md
├── config/            # default.yaml
├── docs/              # Milestone docs (milestone_1.md – milestone_9.md) & architecture.md
├── output/            # Generated workspaces, logs, reports/, and Harbor tasks/
├── schemas/           # Exported Pydantic JSON schemas
├── templates/         # Jinja2 templates (instruction.md.j2, task.toml.j2, Dockerfile.j2, test.sh.j2)
├── tests/             # Factory unit test suite (32 tests)
├── .env.example       # Optional LLM API key template (GEMINI_API_KEY / ANTHROPIC_API_KEY / OPENAI_API_KEY)
├── main.py            # Typer CLI entry point
├── pyproject.toml
└── requirements.txt
```

See [docs/architecture.md](docs/architecture.md) and [docs/milestone_1.md](docs/milestone_1.md) through [docs/milestone_9.md](docs/milestone_9.md) for detailed design notes.

---

## Prerequisites & Setup (Windows PowerShell)

1. **Prerequisites:** Python 3.11+ (tested on `3.13.9`), Git, and **Docker Desktop** (engine running).
2. **Create a virtual environment and install dependencies:**
   ```powershell
   python -m venv .venv
   .\.venv\Scripts\Activate.ps1
   python -m pip install --upgrade pip
   pip install -r requirements.txt
   ```
3. **Clone the target repository outside the factory source tree (gitignored `.external/`):**
   ```powershell
   git clone https://github.com/pallets/click.git .external/click
   ```
4. **(Optional) Enable AI-assisted feature discovery (`--use-llm`):**
   ```powershell
   Copy-Item .env.example .env
   # Add GEMINI_API_KEY=... (or ANTHROPIC_API_KEY / OPENAI_API_KEY) to .env
   pip install google-genai
   ```

---

## CLI Usage

```powershell
# 1. Run the factory's own unit test suite (32 tests)
python -m pytest -q

# 2. Verify Click baseline commit in an isolated environment
python main.py verify-base --repo .external/click --ref 8.5.1

# 3. Run individual pipeline stages
python main.py analyze --repo .external/click --ref 8.5.1
python main.py discover --repo .external/click --ref 8.5.1          # add --use-llm for Gemini discovery
python main.py generate --repo .external/click --ref 8.5.1 --count 5
python main.py validate --tasks output/tasks

# 4. Run the full end-to-end pipeline (Stages 1–10)
python main.py run-all --repo .external/click --ref 8.5.1 --count 5
```

---

## Generated Tasks & Verified Results

Running `python main.py run-all --repo .external/click --ref 8.5.1 --count 5` generates five distinct Harbor 0.25.0 task packages under `output/tasks/` (`max_pairwise_similarity = 0.1232`, `diversity_passed = True`):

| Task ID | Feature | Category | Harbor NOP | Harbor ORACLE | Mutation Killed |
| --- | --- | --- | --- | --- | --- |
| `task-001` | Add `conflicts_with` support for mutually exclusive CLI options | `cli_parsing` | `passed (0.0)` | `passed (1.0)` | `True` |
| `task-002` | Support command aliases in `Group` command registration and help | `command_routing` | `passed (0.0)` | `passed (1.0)` | `True` |
| `task-003` | Add `ByteSize` parameter type for human-readable size parsing | `parameter_types` | `passed (0.0)` | `passed (1.0)` | `True` |
| `task-004` | Add Markdown help rendering support in `HelpFormatter` and `Command` | `output_formatting` | `passed (0.0)` | `passed (1.0)` | `True` |
| `task-005` | Add `env_file` (`.env`) loading support to `CliRunner.invoke` | `testing_utilities` | `passed (0.0)` | `passed (1.0)` | `True` |

### Key Output Reports

- `output/reports/repository_analysis.json`
- `output/reports/feature_candidates.json`
- `output/reports/task_diversity_report.json`
- `output/reports/validation_report.json`
- `output/reports/final_summary.md`

---

## Declared Models & Tools

- **Runtime & Testing:** Python `3.13.9`, `pytest 9.2.0`, `harbor==0.25.0`, Docker Engine `29.10.1`
- **Optional LLM Provider:** Google Gemini (`google-genai`, default `gemini-3.5-flash-lite`) via `GEMINI_API_KEY` in `.env`
- **Development Agent:** Antigravity IDE coding agent
