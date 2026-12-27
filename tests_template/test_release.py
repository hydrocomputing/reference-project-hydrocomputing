import importlib.util
import subprocess
from pathlib import Path
from types import ModuleType

import pytest

SCRIPT = Path(__file__).parents[1] / "template/scripts/release.py"


@pytest.fixture
def release(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> ModuleType:
    """The release script, working on a repository with one commit."""
    spec = importlib.util.spec_from_file_location("release", SCRIPT)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    monkeypatch.setattr(module, "ROOT", tmp_path)
    git(tmp_path, "init", "--quiet")
    git(tmp_path, "config", "user.name", "Test")
    git(tmp_path, "config", "user.email", "test@example.com")
    commit(tmp_path, "first")
    return module


def git(path: Path, *args: str) -> None:
    subprocess.run(["git", *args], cwd=path, check=True)


def commit(path: Path, text: str) -> None:
    (path / "file.txt").write_text(text, encoding="utf-8")
    git(path, "add", ".")
    git(path, "commit", "--quiet", "--message", text)


def test_untracked_file_stops_release(release: ModuleType, tmp_path: Path):
    release.check_clean()
    (tmp_path / "new.txt").touch()
    with pytest.raises(release.ReleaseError, match="not clean"):
        release.check_clean()


def test_existing_tag_stops_release(release: ModuleType, tmp_path: Path):
    release.check_untagged("v1.0.0")
    git(tmp_path, "tag", "v1.0.0")
    with pytest.raises(release.ReleaseError, match="already exists"):
        release.check_untagged("v1.0.0")


def test_upload_needs_tag(release: ModuleType):
    with pytest.raises(release.ReleaseError, match="does not exist"):
        release.check_tagged("v1.0.0")


def test_upload_retry_needs_unchanged_source(release: ModuleType, tmp_path: Path):
    git(tmp_path, "tag", "--annotate", "v1.0.0", "--message", "Release")
    release.check_tagged("v1.0.0")
    commit(tmp_path, "fix")
    with pytest.raises(release.ReleaseError, match="Check out the tag"):
        release.check_tagged("v1.0.0")


def test_release_tags_after_building_and_before_uploading(
    release: ModuleType, monkeypatch: pytest.MonkeyPatch
):
    steps = []

    def run(*args: str) -> None:
        # Without an environment, nested tasks are looked up in the calling one.
        assert args[:2] != ("pixi", "run") or args[2] == "--environment"
        steps.append((args[-1], release.git("tag")))

    monkeypatch.setattr(release, "run", run)
    monkeypatch.setattr(release, "test_wheel", lambda name, version: None)
    release.release("my-project", "1.0.0", "v1.0.0", conda=True)
    assert steps == [
        ("--check", ""),
        ("lint", ""),
        ("test", ""),
        ("build-wheel", ""),
        ("build-conda", ""),
        ("upload-pypi", "v1.0.0"),
        ("upload-conda", "v1.0.0"),
    ]


def test_failed_check_prevents_tag_and_upload(
    release: ModuleType, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
):
    commands = []

    def run(*args: str) -> None:
        commands.append(args)
        if args[-1] == "test":
            raise release.ReleaseError("failed")

    monkeypatch.setattr(release, "run", run)
    with pytest.raises(release.ReleaseError):
        release.release("my-project", "1.0.0", "v1.0.0", conda=True)
    assert not [c for c in commands if c[-1].startswith("upload")]
    assert release.git("tag") == ""
