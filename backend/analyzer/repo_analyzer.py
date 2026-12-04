"""RepositoryAnalyzer: scans a repository, extracts AST/dependency/test metadata, and writes JSON."""

import logging
from pathlib import Path
import sys
import tomllib

from backend.analyzer.ast_parser import parse_source_module, parse_test_file
from backend.analyzer.models import (
    DependencySummary,
    ModuleRelationship,
    RepositoryAnalysis,
    SourceModuleInfo,
    TestFileInfo,
)

logger = logging.getLogger("coding_task_factory.analyzer")

IGNORED_DIRS = {
    ".git",
    ".venv",
    "venv",
    "__pycache__",
    ".pytest_cache",
    ".mypy_cache",
    ".ruff_cache",
    ".tox",
    "build",
    "dist",
    "node_modules",
}


class RepositoryAnalyzer:
    """Analyzes a Python repository's structure, AST, dependencies, tests, and module graph."""

    def analyze(self, repo_path: Path, commit_hash: str) -> RepositoryAnalysis:
        """Analyze the repository at `repo_path` and return a RepositoryAnalysis model."""
        root = repo_path.resolve()
        all_files = self._scan_files(root)
        python_files = [p for p in all_files if p.suffix == ".py"]

        source_roots = self._detect_source_roots(root)
        source_modules: list[SourceModuleInfo] = []
        test_files: list[TestFileInfo] = []

        for py_file in python_files:
            rel_path = py_file.relative_to(root).as_posix()

            if self._is_test_file(rel_path):
                test_files.append(parse_test_file(py_file, rel_path))
                continue

            if self._is_non_library_file(rel_path):
                continue

            module_name = self._compute_module_name(py_file, root, source_roots)
            source_modules.append(parse_source_module(py_file, rel_path, module_name))

        source_modules.sort(key=lambda m: m.module_name)
        test_files.sort(key=lambda t: t.relative_path)

        known_module_names = {m.module_name for m in source_modules}
        top_level_packages = {name.split(".")[0] for name in known_module_names}

        dependencies = self._analyze_dependencies(root, source_modules, top_level_packages)
        self._link_tests_to_sources(test_files, known_module_names)
        relationships = self._build_relationships(source_modules, test_files, known_module_names)

        summary_stats = {
            "source_modules": len(source_modules),
            "classes": sum(len(m.classes) for m in source_modules),
            "methods": sum(len(c.methods) for m in source_modules for c in m.classes),
            "top_level_functions": sum(len(m.functions) for m in source_modules),
            "total_source_lines": sum(m.line_count for m in source_modules),
            "test_files": len(test_files),
            "test_functions": sum(len(t.test_functions) for t in test_files),
            "test_classes": sum(len(t.test_classes) for t in test_files),
        }

        return RepositoryAnalysis(
            repo_path=root,
            commit_hash=commit_hash,
            total_files_scanned=len(all_files),
            source_roots=source_roots,
            dependencies=dependencies,
            source_modules=source_modules,
            test_files=test_files,
            module_relationships=relationships,
            summary_stats=summary_stats,
        )

    def save_analysis(self, analysis: RepositoryAnalysis, output_path: Path) -> Path:
        """Write RepositoryAnalysis to JSON and return the written file path."""
        output_path.parent.mkdir(parents=True, exist_ok=True)
        output_path.write_text(analysis.model_dump_json(indent=2), encoding="utf-8")
        logger.info("Saved repository analysis to %s", output_path)
        return output_path

    def _scan_files(self, root: Path) -> list[Path]:
        """Recursively list all non-ignored files under `root`."""
        collected: list[Path] = []
        for path in root.rglob("*"):
            if any(part in IGNORED_DIRS or part.endswith(".egg-info") for part in path.parts):
                continue
            if path.is_file():
                collected.append(path)
        return collected

    @staticmethod
    def _detect_source_roots(root: Path) -> list[str]:
        """Detect source root directories (e.g. `src` if present, otherwise `.`)."""
        src_dir = root / "src"
        if src_dir.is_dir():
            return ["src"]
        return ["."]

    @staticmethod
    def _is_test_file(rel_path: str) -> bool:
        """Return True if the relative path belongs to the test suite."""
        parts = rel_path.split("/")
        filename = parts[-1]
        return (
            parts[0] == "tests"
            or parts[0] == "test"
            or filename.startswith("test_")
            or filename.endswith("_test.py")
            or filename == "conftest.py"
        )

    @staticmethod
    def _is_non_library_file(rel_path: str) -> bool:
        """Skip docs/examples/setup helper scripts when collecting core library modules."""
        first_part = rel_path.split("/")[0]
        return first_part in {"docs", "examples", "scripts"}

    @staticmethod
    def _compute_module_name(file_path: Path, root: Path, source_roots: list[str]) -> str:
        """Convert a source file path into its dotted Python module name."""
        rel = file_path.relative_to(root)
        parts = list(rel.parts)
        if source_roots == ["src"] and parts and parts[0] == "src":
            parts = parts[1:]

        if parts and parts[-1] == "__init__.py":
            parts = parts[:-1]
        elif parts:
            parts[-1] = parts[-1].removesuffix(".py")

        return ".".join(parts) if parts else file_path.stem

    @staticmethod
    def _analyze_dependencies(
        root: Path,
        source_modules: list[SourceModuleInfo],
        top_level_packages: set[str],
    ) -> DependencySummary:
        """Extract package metadata from pyproject.toml and classify imports."""
        project_name: str | None = None
        version: str | None = None
        requires_python: str | None = None
        runtime_deps: list[str] = []
        optional_deps: dict[str, list[str]] = {}

        pyproject_path = root / "pyproject.toml"
        if pyproject_path.exists():
            try:
                data = tomllib.loads(pyproject_path.read_text(encoding="utf-8"))
                project = data.get("project", {})
                if isinstance(project, dict):
                    project_name = project.get("name")
                    version = project.get("version")
                    requires_python = project.get("requires-python")
                    raw_deps = project.get("dependencies", [])
                    if isinstance(raw_deps, list):
                        runtime_deps = [str(d) for d in raw_deps]
                    raw_opt = project.get("optional-dependencies", {})
                    if isinstance(raw_opt, dict):
                        optional_deps = {
                            str(k): [str(item) for item in v]
                            for k, v in raw_opt.items()
                            if isinstance(v, list)
                        }
            except Exception as exc:
                logger.warning("Failed to parse pyproject.toml: %s", exc)

        stdlib_names = getattr(sys, "stdlib_module_names", set())
        stdlib_imports: set[str] = set()
        third_party_imports: set[str] = set()

        for mod in source_modules:
            for imp in mod.imports:
                target = imp.resolved_module or imp.module
                if not target:
                    continue
                top_pkg = target.split(".")[0]
                if top_pkg in top_level_packages or imp.is_relative:
                    continue
                if top_pkg in stdlib_names:
                    stdlib_imports.add(top_pkg)
                else:
                    third_party_imports.add(top_pkg)

        return DependencySummary(
            project_name=project_name,
            version=version,
            requires_python=requires_python,
            runtime_dependencies=runtime_deps,
            optional_dependencies=optional_deps,
            stdlib_imports=sorted(stdlib_imports),
            third_party_imports=sorted(third_party_imports),
        )

    @staticmethod
    def _link_tests_to_sources(
        test_files: list[TestFileInfo],
        known_module_names: set[str],
    ) -> None:
        """Populate target_source_modules on each TestFileInfo based on its imports."""
        for test_file in test_files:
            matched: set[str] = set()
            for imp in test_file.imported_modules:
                if imp in known_module_names:
                    matched.add(imp)
                else:
                    # Check if a test imports `click.core.Command` or `click`
                    for known in known_module_names:
                        if imp.startswith(f"{known}."):
                            matched.add(known)
            test_file.target_source_modules = sorted(matched)

    @staticmethod
    def _build_relationships(
        source_modules: list[SourceModuleInfo],
        test_files: list[TestFileInfo],
        known_module_names: set[str],
    ) -> list[ModuleRelationship]:
        """Build directed internal import graph and test coverage mapping per module."""
        imports_map: dict[str, set[str]] = {m.module_name: set() for m in source_modules}
        imported_by_map: dict[str, set[str]] = {m.module_name: set() for m in source_modules}
        tests_map: dict[str, set[str]] = {m.module_name: set() for m in source_modules}

        for mod in source_modules:
            for imp in mod.imports:
                target = imp.resolved_module
                if not target:
                    continue
                matched_target: str | None = None
                if target in known_module_names:
                    matched_target = target
                else:
                    for known in known_module_names:
                        if target.startswith(f"{known}."):
                            matched_target = known
                            break
                if matched_target and matched_target != mod.module_name:
                    imports_map[mod.module_name].add(matched_target)
                    imported_by_map[matched_target].add(mod.module_name)

        for test_file in test_files:
            for target_mod in test_file.target_source_modules:
                if target_mod in tests_map:
                    tests_map[target_mod].add(test_file.relative_path)

        return [
            ModuleRelationship(
                module_name=mod.module_name,
                imports_internal=sorted(imports_map[mod.module_name]),
                imported_by=sorted(imported_by_map[mod.module_name]),
                covering_test_files=sorted(tests_map[mod.module_name]),
            )
            for mod in source_modules
        ]
