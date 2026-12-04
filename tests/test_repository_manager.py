"""Unit tests for backend.repository.manager.RepositoryManager."""

from pathlib import Path
import subprocess

import pytest

from backend.core.exceptions import (
    BaselineTestFailureError,
    CommitResolutionError,
    DirtyRepositoryError,
    InvalidRepositoryError,
)
from backend.repository.manager import RepositoryManager


def _git(repo: Path, *args: str) -> str:
    """Helper to run git commands in a temporary test repository."""
    completed = subprocess.run(
        ["git", *args],
        cwd=str(repo),
        capture_output=True,
        text=True,
        check=True,
    )
    return completed.stdout.strip()


@pytest.fixture()
def sample_git_repo(tmp_path: Path) -> Path:
    """Create a temporary Git repository with two commits, a tag, and a passing test."""
    repo = tmp_path / "sample_repo"
    repo.mkdir()
    _git(repo, "init")
    _git(repo, "config", "user.email", "test@example.com")
    _git(repo, "config", "user.name", "Test User")

    (repo / "app.py").write_text("def add(a: int, b: int) -> int:\n    return a + b\n", encoding="utf-8")
    tests_dir = repo / "tests"
    tests_dir.mkdir()
    (tests_dir / "test_app.py").write_text(
        "from app import add\n\ndef test_add():\n    assert add(2, 3) == 5\n",
        encoding="utf-8",
    )

    _git(repo, "add", ".")
    _git(repo, "commit", "-m", "Initial commit")
    _git(repo, "tag", "v0.1.0")

    # Second commit
    (repo / "README.md").write_text("# Sample\n", encoding="utf-8")
    _git(repo, "add", "README.md")
    _git(repo, "commit", "-m", "Add README")

    return repo


def test_validate_repository_nonexistent(tmp_path: Path) -> None:
    """Non-existent paths must raise InvalidRepositoryError."""
    manager = RepositoryManager()
    with pytest.raises(InvalidRepositoryError):
        manager.validate_repository(tmp_path / "missing")


def test_validate_repository_not_git(tmp_path: Path) -> None:
    """Plain directories without .git must raise InvalidRepositoryError."""
    plain = tmp_path / "plain"
    plain.mkdir()
    manager = RepositoryManager()
    with pytest.raises(InvalidRepositoryError):
        manager.validate_repository(plain)


def test_validate_repository_clean_and_dirty(sample_git_repo: Path) -> None:
    """validate_repository detects clean vs dirty state accurately."""
    manager = RepositoryManager()
    clean_status = manager.validate_repository(sample_git_repo, require_clean=True)
    assert clean_status.is_valid_git_repo is True
    assert clean_status.is_clean is True
    assert len(clean_status.head_commit) == 40

    (sample_git_repo / "untracked.txt").write_text("dirty", encoding="utf-8")
    dirty_status = manager.validate_repository(sample_git_repo, require_clean=False)
    assert dirty_status.is_clean is False
    assert len(dirty_status.dirty_files) == 1

    with pytest.raises(DirtyRepositoryError):
        manager.validate_repository(sample_git_repo, require_clean=True)


def test_resolve_commit_hash_and_invalid_ref(sample_git_repo: Path) -> None:
    """resolve_commit_hash returns a 40-char SHA-1 for valid refs and raises on invalid ones."""
    manager = RepositoryManager()
    tag_sha = manager.resolve_commit_hash(sample_git_repo, "v0.1.0")
    head_sha = manager.resolve_commit_hash(sample_git_repo, "HEAD")
    assert len(tag_sha) == 40
    assert len(head_sha) == 40
    assert tag_sha != head_sha

    with pytest.raises(CommitResolutionError):
        manager.resolve_commit_hash(sample_git_repo, "nonexistent-tag-xyz")


def test_create_isolated_workspace_does_not_modify_source(sample_git_repo: Path, tmp_path: Path) -> None:
    """Isolated workspace checks out target tag without changing source repo HEAD."""
    manager = RepositoryManager()
    original_head = manager.resolve_commit_hash(sample_git_repo, "HEAD")
    tag_sha = manager.resolve_commit_hash(sample_git_repo, "v0.1.0")

    workspace_dir = tmp_path / "isolated"
    ws = manager.create_isolated_workspace(sample_git_repo, "v0.1.0", workspace_dir)

    assert ws.commit_hash == tag_sha
    assert (ws.workspace_path / "app.py").exists()
    assert not (ws.workspace_path / "README.md").exists()
    # Source repo must remain untouched at original HEAD
    assert manager.resolve_commit_hash(sample_git_repo, "HEAD") == original_head


def test_run_baseline_tests_pass_and_fail(sample_git_repo: Path, tmp_path: Path) -> None:
    """run_baseline_tests saves log and passes on green suite, raises on red suite."""
    manager = RepositoryManager()
    ws = manager.create_isolated_workspace(sample_git_repo, "v0.1.0", tmp_path / "ws_pass")
    log_dir = tmp_path / "logs"

    report = manager.run_baseline_tests(ws, log_dir=log_dir)
    assert report.passed is True
    assert report.exit_code == 0
    assert report.log_path.exists()

    # Now introduce a failing test in the isolated workspace only
    (ws.workspace_path / "tests" / "test_fail.py").write_text(
        "def test_broken():\n    assert 1 == 2\n",
        encoding="utf-8",
    )
    with pytest.raises(BaselineTestFailureError) as exc_info:
        manager.run_baseline_tests(ws, log_dir=log_dir)
    assert Path(exc_info.value.log_path).exists()
