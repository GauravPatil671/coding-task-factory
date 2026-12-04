# Milestone 2: Click Repository Analysis

## What Was Built

Milestone 2 implements the **Repository Analyzer** (`backend/analyzer/`), which uses Python's built-in `ast` and `tokenize` modules to inspect a repository without executing untrusted code and produces `repository_analysis.json`.

### Key Components

1. **`backend/analyzer/models.py`**
   - Pydantic schemas for modules, classes, methods, functions, parameters, imports, notable comments (`TODO`/`FIXME`/`NOTE`), test files, dependencies, and module relationships.
2. **`backend/analyzer/ast_parser.py`**
   - `parse_source_module()`: Parses Python source files with `ast.parse()` to extract docstrings, classes, methods, functions, type annotations, relative/absolute imports, and tagged comments.
   - `parse_test_file()`: Parses pytest files to extract `test_*` functions, `Test*` classes, `@pytest.fixture` fixtures, and imported modules.
3. **`backend/analyzer/repo_analyzer.py`**
   - `RepositoryAnalyzer.analyze()`: Scans the repository directory tree, detects `src/` layout, reads `pyproject.toml` via `tomllib`, classifies standard-library vs. third-party imports, links test files to source modules, and builds an internal module dependency graph.
   - `RepositoryAnalyzer.save_analysis()`: Serializes the `RepositoryAnalysis` model to `output/reports/repository_analysis.json`.
4. **`main.py` (`analyze` command)**
   - Isolates the verified base commit and runs `RepositoryAnalyzer`, printing a summary table and saving `repository_analysis.json`.

## Usage

```bash
python main.py analyze --repo .external/click --ref 8.5.1
```
