import importlib.util
import itertools
import os
import subprocess
import sys
import zipfile
from collections.abc import Callable
from pathlib import Path
from types import ModuleType

import pytest

SCRIPT = Path(__file__).parents[1] / "template/scripts/release.py"

CONFIG = {
    "project": {"name": "my-project", "version": "1.0.0"},
    "tool": {
        "pixi": {
            "workspace": {"channels": ["conda-forge", {"channel": "other"}]},
            "package": {},
            "environments": {"docs": {}},
        }
    },
}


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
    write_changelog(tmp_path, "# Changelog\n\n## 1.0.0\n\n* First release\n")
    commit(tmp_path, "first")
    return module


def write_changelog(path: Path, text: str) -> None:
    (path / "CHANGELOG.md").write_text(text, encoding="utf-8")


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


@pytest.mark.parametrize(
    "text",
    [
        "# Changelog\n\n## 0.9.0\n\n* Old\n",
        "# Changelog\n\n## 1.0.0rc1\n\n* Almost\n",
        "# Changelog\n\n## 0.9.0\n\n* Old\n\n## 1.0.0\n\n* Wrong order\n",
        "# Changelog\n\n## 1.0.0\n\n## 0.9.0\n\n* Old\n",
        "# Changelog\n",
        None,
    ],
)
def test_changelog_must_start_with_version(
    release: ModuleType, tmp_path: Path, monkeypatch: pytest.MonkeyPatch, text: str
):
    monkeypatch.setattr(release, "run", lambda *args: None)
    release.check_release("v1.0.0", docs=False)
    if text is None:
        (tmp_path / "CHANGELOG.md").unlink()
    else:
        write_changelog(tmp_path, text)
    commit(tmp_path, "second")
    with pytest.raises(release.ReleaseError, match=r"CHANGELOG\.md"):
        release.check_release("v1.0.0", docs=False)


@pytest.mark.parametrize("conda", [True, False])
@pytest.mark.parametrize("failing", ["upload-pypi", "upload-conda"])
def test_failed_upload_tells_how_to_continue(
    release: ModuleType, monkeypatch: pytest.MonkeyPatch, conda: bool, failing: str
):
    if failing == "upload-conda" and not conda:
        pytest.skip("there is no such task")

    def run(*args: str) -> None:
        if args[-1] == failing:
            raise release.ReleaseError("the server is down")

    pixi = {"environments": {}} | ({"package": {}} if conda else {})
    monkeypatch.setattr(release, "run", run)
    monkeypatch.setattr(release, "test_packages", lambda config: None)
    with pytest.raises(release.ReleaseError) as error:
        release.release(CONFIG | {"tool": {"pixi": pixi}})
    message = str(error.value)
    assert "the server is down" in message
    assert "Do not start `release` again" in message
    assert "pixi run upload-pypi\n" in message
    assert ("pixi run upload-conda\n" in message) == conda
    assert message.endswith("git push origin v1.0.0\n    pixi run github-release")


CHANGES = """\
# Changelog

## 1.0.0

A paragraph with a long text that
continues `here`

### Added
* First change with a long text that
  continues
* Second change
  1. Detail that also
     continues
  2. Another detail

  ```shell
  first command
  second command
  ```
  Text after the code

| a | b |
| --- | --- |
| 1 | 2 |

## 0.9.0

* Old
"""

NOTES = """\
A paragraph with a long text that continues `here`

### Added
* First change with a long text that continues
* Second change
  1. Detail that also continues
  2. Another detail

  ```shell
  first command
  second command
  ```
  Text after the code

| a | b |
| --- | --- |
| 1 | 2 |"""


def test_release_notes_have_no_wrapped_lines(release: ModuleType, tmp_path: Path):
    # GitHub shows each line break in release notes.
    write_changelog(tmp_path, CHANGES)
    assert release.release_notes("1.0.0") == NOTES
    assert release.release_notes("0.9.0") == "* Old"


@pytest.mark.parametrize("version", ["1.0", "2.0.0"])
def test_missing_release_notes(release: ModuleType, version: str):
    with pytest.raises(release.ReleaseError, match=r"CHANGELOG\.md"):
        release.release_notes(version)


@pytest.mark.parametrize(
    "url",
    [
        "https://github.com/owner/my.project.git",
        "https://github.com/owner/my.project",
        "https://secret@github.com/owner/my.project.git",
        "git@github.com:owner/my.project.git",
        "ssh://git@ssh.github.com:443/owner/my.project.git",
    ],
)
def test_github_repository(release: ModuleType, tmp_path: Path, url: str):
    git(tmp_path, "remote", "add", "origin", url)
    assert release.github_repository() == "owner/my.project"


def test_repository_must_be_on_github(release: ModuleType, tmp_path: Path):
    git(tmp_path, "remote", "add", "origin", "https://secret@gitlab.com/owner/project")
    with pytest.raises(release.ReleaseError, match="GitHub") as error:
        release.github_repository()
    assert "secret" not in str(error.value)


@pytest.fixture
def publish(
    release: ModuleType, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> Callable:
    """Publish a version on GitHub and return the commands for it."""
    git(tmp_path, "remote", "add", "origin", "https://github.com/owner/my-project.git")

    def publish(version: str, existing: list[str]) -> list[tuple[str, ...]]:
        commands = []
        output = release.output

        def fake_output(*args: str) -> str:
            return "\n".join(existing) if args[0] == "gh" else output(*args)

        monkeypatch.setattr(release, "output", fake_output)
        monkeypatch.setattr(release, "run", lambda *args: commands.append(args))
        write_changelog(tmp_path, f"# Changelog\n\n## {version}\n\n* New\n")
        release.github_release({"project": {"name": "my-project", "version": version}})
        return commands

    return publish


def test_github_release(publish: Callable):
    [command] = publish("1.0.0", ["v0.9.0", "v1.0.0rc1"])
    assert command[:4] == ("gh", "release", "create", "v1.0.0")
    # Without it, `gh` creates a missing tag.
    assert "--verify-tag" in command
    options = dict(itertools.pairwise(command))
    assert options["--repo"] == "owner/my-project"
    assert options["--title"] == "my-project 1.0.0"
    assert options["--notes"] == "* New"


@pytest.mark.parametrize(
    ("version", "expected"),
    [
        ("1.0.0", False),
        ("1.0.0.post1", False),
        ("1.0.0a1", True),
        ("1.0.0b2", True),
        ("1.0.0rc1", True),
        ("1.0.0.dev3", True),
    ],
)
def test_github_prerelease(publish: Callable, version: str, expected: bool):
    # Otherwise, GitHub shows it as the latest release.
    [command] = publish(version, [])
    assert ("--prerelease" in command) == expected


def test_github_release_can_be_repeated(
    publish: Callable, capsys: pytest.CaptureFixture
):
    assert publish("1.0.0", ["v1.0.0", "v0.9.0"]) == []
    assert "v1.0.0 is already on GitHub" in capsys.readouterr().out


def test_output_of_a_failing_command(release: ModuleType):
    code = "import sys; sys.exit('not logged in')"
    with pytest.raises(release.ReleaseError, match="not logged in"):
        release.output(sys.executable, "-c", code)


def add_file(path: Path, name: str) -> Path:
    file = path / name
    file.parent.mkdir(parents=True, exist_ok=True)
    file.touch()
    return file


def test_copy_contains_only_files_in_git(release: ModuleType, tmp_path: Path):
    names = [
        "CHANGELOG.md",
        "file.txt",
        "src/my_project/größe 1.txt",
        "src/my_project/run.sh",
    ]
    add_file(tmp_path, names[2])
    add_file(tmp_path, names[3]).chmod(0o755)
    add_file(tmp_path, "deleted.txt")
    commit(tmp_path, "second")
    (tmp_path / "deleted.txt").unlink()
    (tmp_path / ".git/info/exclude").write_text("ignored.py", encoding="utf-8")
    add_file(tmp_path, "src/my_project/ignored.py")

    with release.source_copy() as source:
        files = [p for p in source.rglob("*") if p.is_file()]
        assert sorted(p.relative_to(source).as_posix() for p in files) == names
        if sys.platform != "win32":
            assert (source / names[3]).stat().st_mode & 0o111
            assert not (source / names[1]).stat().st_mode & 0o111
    assert not source.exists()


@pytest.mark.skipif(sys.platform == "win32", reason="links need special rights")
@pytest.mark.parametrize("target", ["../../shared", "missing"])
def test_link_that_cannot_be_packaged_stops_build(
    release: ModuleType, tmp_path: Path, target: str
):
    add_file(tmp_path, "shared/data.txt")
    add_file(tmp_path, "src/my_project/__init__.py")
    (tmp_path / "src/my_project/linked").symlink_to(target)
    # Not part of a package
    (tmp_path / "examples").symlink_to("shared")
    commit(tmp_path, "second")
    with pytest.raises(release.ReleaseError, match="src/my_project/linked"):
        release.git_files()
    (tmp_path / "src/my_project/linked").unlink()
    assert "examples" not in release.git_files()


def make_wheel(path: Path, *names: str) -> Path:
    wheel = path / "my_project-1.0.0-py3-none-any.whl"
    with zipfile.ZipFile(wheel, "w") as archive:
        for name in [*names, "my_project-1.0.0.dist-info/METADATA"]:
            archive.writestr(name, "")
    return wheel


def test_wheel_must_match_git(release: ModuleType, tmp_path: Path):
    names = ["my_project/__init__.py", "my_project/größe 1.txt"]
    for name in names:
        add_file(tmp_path, f"src/{name}")
    commit(tmp_path, "second")

    release.check_wheel(make_wheel(tmp_path, *names))
    with pytest.raises(release.ReleaseError, match=r"additional.*my_project/new\.py"):
        release.check_wheel(make_wheel(tmp_path, *names, "my_project/new.py"))
    with pytest.raises(release.ReleaseError, match=r"lacks.*größe 1\.txt"):
        release.check_wheel(make_wheel(tmp_path, names[0]))


@pytest.mark.parametrize("arguments", [("build",), ("build_conda", "conda-dist")])
def test_new_file_stops_build(
    release: ModuleType,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    arguments: tuple[str, ...],
):
    commands = []
    monkeypatch.setattr(release, "run", lambda *args: commands.append(args))
    add_file(tmp_path, "src/my_project/new.py")
    name, *options = arguments
    with pytest.raises(release.ReleaseError, match=r"src/my_project/new\.py"):
        getattr(release, name)(*options)
    assert commands == []


def test_build_uses_the_copy(
    release: ModuleType, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
):
    sources = []

    def run(*args: str) -> None:
        assert (Path(args[-1]) / "file.txt").exists()
        sources.append(Path(args[-1]))
        (tmp_path / "dist").mkdir()
        make_wheel(tmp_path / "dist", "my_project/ignored.py")

    monkeypatch.setattr(release, "run", run)
    with pytest.raises(release.ReleaseError, match=r"ignored\.py"):
        release.build()
    assert sources != [tmp_path]


@pytest.mark.parametrize(
    ("target", "options"),
    [
        ("https://anaconda.org/x", ["--target-channel", "https://anaconda.org/x"]),
        ("conda-dist", ["--target-dir", "{root}/conda-dist", "--force"]),
    ],
)
def test_build_conda_target(
    release: ModuleType,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    target: str,
    options: list[str],
):
    commands = []
    monkeypatch.setattr(release, "run", lambda *args: commands.append(args))
    monkeypatch.setattr(release, "read_config", lambda: CONFIG)
    monkeypatch.setattr(sys, "argv", ["release.py", "build-conda", target])
    release.main()
    ((*start, source), found) = commands[0][:4], commands[0][4:]
    assert start == ["pixi", "publish", "--path"]
    assert Path(source) != tmp_path
    expected = [o.replace("{root}/", f"{tmp_path}{os.sep}") for o in options]
    assert list(found) == expected


def test_release_tags_after_testing_and_before_uploading(
    release: ModuleType, monkeypatch: pytest.MonkeyPatch
):
    steps = []

    def run(*args: str) -> None:
        # Without an environment, nested tasks are looked up in the calling one.
        assert args[:2] != ("pixi", "run") or args[2] == "--environment"
        steps.append((args[-1], release.git("tag")))

    def record(name: str) -> Callable:
        return lambda *args: steps.append((name, release.git("tag")))

    monkeypatch.setattr(release, "run", run)
    monkeypatch.setattr(release, "build", record("build"))
    monkeypatch.setattr(release, "test_wheel", record("test_wheel"))
    monkeypatch.setattr(release, "test_conda", record("test_conda"))
    release.release(CONFIG)
    assert steps == [
        ("--check", ""),
        ("lint", ""),
        ("test", ""),
        ("docs-build", ""),
        ("build", ""),
        ("test_wheel", ""),
        ("test_conda", ""),
        ("upload-pypi", "v1.0.0"),
        ("upload-conda", "v1.0.0"),
    ]


def test_package_test_never_tags_or_uploads(
    release: ModuleType, monkeypatch: pytest.MonkeyPatch
):
    steps = []
    monkeypatch.setattr(sys, "argv", ["release.py", "package-test"])
    monkeypatch.setattr(release, "read_config", lambda: CONFIG)
    monkeypatch.setattr(release, "run", lambda *args: steps.append(args[-1]))
    monkeypatch.setattr(release, "build", lambda: steps.append("build"))
    monkeypatch.setattr(release, "test_wheel", lambda *args: steps.append("wheel"))
    monkeypatch.setattr(release, "test_conda", lambda *args: steps.append("conda"))
    release.main()
    assert steps == ["build", "wheel", "conda"]
    assert release.git("tag") == ""


def test_optional_parts_are_skipped(
    release: ModuleType, monkeypatch: pytest.MonkeyPatch
):
    steps = []
    config = CONFIG | {"tool": {"pixi": {"environments": {}}}}
    monkeypatch.setattr(release, "run", lambda *args: steps.append(args[-1]))
    monkeypatch.setattr(release, "build", lambda: steps.append("build"))
    monkeypatch.setattr(release, "test_wheel", lambda *args: None)
    release.release(config)
    assert steps == ["--check", "lint", "test", "build", "upload-pypi"]


def test_conda_package_is_installed_from_its_own_channel(
    release: ModuleType, monkeypatch: pytest.MonkeyPatch
):
    commands = []
    monkeypatch.setattr(release, "run", lambda *args: commands.append(args))
    release.test_conda(
        "my-project", "1.0.0", ["conda-forge", {"channel": "other"}], "pass"
    )
    publish, install = commands
    assert publish[:3] == ("pixi", "publish", "--path")
    assert publish[4] == "--target-channel"
    assert publish[5].startswith("file://")
    channels = [b for a, b in itertools.pairwise(install) if a == "--channel"]
    assert channels == [publish[5], "conda-forge", "other"]
    assert "my-project==1.0.0" in install
    assert install[-1] == "pass"


@pytest.mark.parametrize(
    ("module", "content", "works"),
    [
        ("core.py", "", True),
        ("core.py", "import missing_module", False),
        ("sub/__init__.py", "import missing_module", False),
        ("__main__.py", "raise SystemExit(1)", True),
    ],
)
def test_check_code_imports_all_modules(
    release: ModuleType, tmp_path: Path, module: str, content: str, works: bool
):
    package = tmp_path / "my_project"
    (package / module).parent.mkdir(parents=True)
    (package / "__init__.py").write_text("__version__ = '1.0.0'", encoding="utf-8")
    (package / module).write_text(content, encoding="utf-8")
    command = [sys.executable, "-c", release.check_code("my-project", "1.0.0", [])]
    result = subprocess.run(command, cwd=tmp_path, capture_output=True, text=True)
    assert (result.returncode == 0) == works, result.stderr


@pytest.mark.parametrize(
    ("commands", "works"),
    [
        ([], True),
        (["good"], True),
        (["good", "bad"], False),
        (["missing"], False),
        # Installed on this computer, but not by the package
        (["git"], False),
    ],
)
def test_check_code_runs_commands(
    release: ModuleType, tmp_path: Path, commands: list[str], works: bool
):
    add_file(tmp_path, "my_project/__init__.py").write_text("__version__ = '1.0.0'")
    for name, code in {"good": 0, "bad": 1}.items():
        if sys.platform == "win32":
            text = f'@if not "%1"=="--help" exit /b 2\n@exit /b {code}\n'
            add_file(tmp_path, f"scripts/{name}.bat").write_text(text)
        else:
            script = add_file(tmp_path, f"scripts/{name}")
            script.write_text(f'#!/bin/sh\n[ "$1" = --help ] && exit {code}\nexit 2\n')
            script.chmod(0o755)
    scripts = str(tmp_path / "scripts")
    code = f"import sysconfig\nsysconfig.get_path = lambda name: {scripts!r}\n"
    code += release.check_code("my-project", "1.0.0", commands)
    result = subprocess.run(
        [sys.executable, "-c", code], cwd=tmp_path, capture_output=True, text=True
    )
    assert (result.returncode == 0) == works, result.stderr


def test_package_test_checks_the_commands(
    release: ModuleType, monkeypatch: pytest.MonkeyPatch
):
    codes = []
    config = CONFIG | {"project": CONFIG["project"] | {"scripts": {"my-command": ""}}}
    monkeypatch.setattr(release, "build", lambda: None)
    monkeypatch.setattr(release, "test_wheel", lambda *args: codes.append(args[-1]))
    monkeypatch.setattr(release, "test_conda", lambda *args: codes.append(args[-1]))
    release.test_packages(config)
    assert codes == [release.check_code("my-project", "1.0.0", ["my-command"])] * 2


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
        release.release(CONFIG)
    assert not [c for c in commands if c[-1].startswith("upload")]
    assert release.git("tag") == ""
