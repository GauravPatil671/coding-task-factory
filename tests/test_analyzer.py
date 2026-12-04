"""Unit tests for backend.analyzer (AST parser and RepositoryAnalyzer)."""

from pathlib import Path

from backend.analyzer import RepositoryAnalysis, RepositoryAnalyzer
from backend.analyzer.ast_parser import parse_source_module, parse_test_file


def test_parse_source_module_extracts_ast_and_comments(tmp_path: Path) -> None:
    """parse_source_module extracts classes, methods, functions, imports, docstrings, and comments."""
    src_file = tmp_path / "sample.py"
    src_file.write_text(
        '"""Sample module docstring."""\n\n'
        "from .helpers import helper_fn\n"
        "import json\n\n"
        "# TODO: support async callbacks\n"
        "def greet(name: str, excited: bool = False) -> str:\n"
        '    """Return a greeting."""\n'
        "    return f'Hi {name}'\n\n"
        "class Greeter:\n"
        '    """A simple greeter."""\n'
        "    def say(self, msg: str) -> None:\n"
        "        pass\n",
        encoding="utf-8",
    )

    mod = parse_source_module(src_file, "src/pkg/sample.py", "pkg.sample")
    assert mod.docstring == "Sample module docstring."
    assert len(mod.functions) == 1
    assert mod.functions[0].name == "greet"
    assert [p.name for p in mod.functions[0].parameters] == ["name", "excited"]
    assert mod.functions[0].return_annotation == "str"

    assert len(mod.classes) == 1
    assert mod.classes[0].name == "Greeter"
    assert [m.name for m in mod.classes[0].methods] == ["say"]

    resolved_imports = {imp.resolved_module for imp in mod.imports}
    assert "pkg.helpers" in resolved_imports
    assert "json" in resolved_imports

    assert len(mod.notable_comments) == 1
    assert mod.notable_comments[0].tag == "TODO"


def test_parse_test_file_extracts_tests_and_fixtures(tmp_path: Path) -> None:
    """parse_test_file extracts test functions, test classes, fixtures, and imports."""
    test_file = tmp_path / "test_sample.py"
    test_file.write_text(
        "import pytest\n"
        "from pkg.core import Engine\n\n"
        "@pytest.fixture\n"
        "def engine():\n"
        "    return Engine()\n\n"
        "def test_top_level(engine):\n"
        "    assert engine is not None\n\n"
        "class TestEngine:\n"
        "    def test_run(self):\n"
        "        assert True\n",
        encoding="utf-8",
    )

    info = parse_test_file(test_file, "tests/test_sample.py")
    assert info.fixtures == ["engine"]
    assert info.test_classes == ["TestEngine"]
    assert info.test_functions == ["test_top_level", "TestEngine.test_run"]
    assert "pkg.core" in info.imported_modules


def test_repository_analyzer_builds_graph_and_saves_json(tmp_path: Path) -> None:
    """RepositoryAnalyzer scans src/ layout, parses pyproject.toml, builds relationships, and saves JSON."""
    repo = tmp_path / "mini_repo"
    (repo / "src" / "mini").mkdir(parents=True)
    (repo / "tests").mkdir(parents=True)

    (repo / "pyproject.toml").write_text(
        '[project]\n'
        'name = "mini-pkg"\n'
        'version = "1.2.3"\n'
        'requires-python = ">=3.11"\n'
        'dependencies = ["rich>=13.0"]\n',
        encoding="utf-8",
    )

    (repo / "src" / "mini" / "__init__.py").write_text(
        "from .core import Runner\n",
        encoding="utf-8",
    )
    (repo / "src" / "mini" / "utils.py").write_text(
        "import os\n\ndef clean(text: str) -> str:\n    return text.strip()\n",
        encoding="utf-8",
    )
    (repo / "src" / "mini" / "core.py").write_text(
        "from .utils import clean\n"
        "import rich\n\n"
        "class Runner:\n"
        "    def run(self, text: str) -> str:\n"
        "        return clean(text)\n",
        encoding="utf-8",
    )
    (repo / "tests" / "test_core.py").write_text(
        "from mini.core import Runner\n\n"
        "def test_runner():\n"
        "    assert Runner().run(' hi ') == 'hi'\n",
        encoding="utf-8",
    )

    analyzer = RepositoryAnalyzer()
    fake_sha = "a" * 40
    analysis = analyzer.analyze(repo, commit_hash=fake_sha)

    assert analysis.source_roots == ["src"]
    assert analysis.dependencies.project_name == "mini-pkg"
    assert analysis.dependencies.version == "1.2.3"
    assert analysis.dependencies.runtime_dependencies == ["rich>=13.0"]
    assert "os" in analysis.dependencies.stdlib_imports
    assert "rich" in analysis.dependencies.third_party_imports

    rel_map = {r.module_name: r for r in analysis.module_relationships}
    assert "mini.core" in rel_map["mini"].imports_internal
    assert "mini.utils" in rel_map["mini.core"].imports_internal
    assert "mini.core" in rel_map["mini.utils"].imported_by
    assert "tests/test_core.py" in rel_map["mini.core"].covering_test_files

    out_json = tmp_path / "out" / "repository_analysis.json"
    analyzer.save_analysis(analysis, out_json)
    assert out_json.exists()

    loaded = RepositoryAnalysis.model_validate_json(out_json.read_text(encoding="utf-8"))
    assert loaded.commit_hash == fake_sha
    assert loaded.summary_stats["source_modules"] == 3
