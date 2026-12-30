import itertools
import re
import runpy
import tomllib
import warnings
from pathlib import Path

import copier
import pytest
import yaml
from copier.errors import DirtyLocalWarning

ROOT = Path(__file__).parents[1]
OPTIONS = ("cli", "docs", "notebooks", "conda")


def generate(target: Path, **answers: object) -> dict:
    data = {"project_name": "my-project", "description": "A trial"} | answers
    with warnings.catch_warnings():
        warnings.simplefilter("ignore", DirtyLocalWarning)
        copier.run_copy(
            str(ROOT), target, data=data, defaults=True, quiet=True, vcs_ref="HEAD"
        )
    return tomllib.loads((target / "pyproject.toml").read_text(encoding="utf-8"))


@pytest.mark.parametrize(
    "values", list(itertools.product([True, False], repeat=len(OPTIONS)))
)
def test_options(tmp_path: Path, values: tuple[bool, ...]):
    options = dict(zip(OPTIONS, values, strict=True))
    if not options["docs"]:
        del options["notebooks"]
    config = generate(tmp_path, **options)
    pixi = config["tool"]["pixi"]
    notebooks = options.get("notebooks", False)

    assert ("scripts" in config["project"]) == options["cli"]
    assert ("package" in pixi) == options["conda"]
    assert ("upload-conda" in pixi["feature"]["build"]["tasks"]) == options["conda"]
    assert ("docs" in pixi["environments"]) == options["docs"]
    assert (tmp_path / "docs").exists() == options["docs"]
    assert (tmp_path / ".readthedocs.yaml").exists() == options["docs"]
    assert (tmp_path / "docs/source/example.ipynb").exists() == notebooks
    assert {"test", "lint", "pylint", "build"} <= set(pixi["environments"])
    assert "template" not in pixi["environments"]

    assert (tmp_path / "CONTRIBUTING.md").exists()
    assert (tmp_path / "docs/source/changelog.md").exists() == options["docs"]
    release = runpy.run_path(str(tmp_path / "scripts/release.py"))
    release["check_changelog"](config["project"]["version"])

    workflow = read_workflow(tmp_path)
    jobs = {"lint": "lint", "test": "test", "package": "package-test"}
    if options["docs"]:
        jobs["docs"] = "docs-build"
    assert set(workflow["jobs"]) == set(jobs)
    for name, task in jobs.items():
        assert workflow["jobs"][name]["steps"][-1]["run"].endswith(f" {task}")
    check_pixi_commands(workflow, pixi)
    check_macos(tmp_path, pixi)

    names = [p.name for p in tmp_path.rglob("*")]
    assert not [n for n in names if "{" in n or n.endswith(".jinja") or not n]
    for python_file in tmp_path.rglob("*.py"):
        compile(python_file.read_text(encoding="utf-8"), python_file, "exec")


def test_contributing_names_only_existing_tasks(tmp_path: Path):
    for conda, docs in itertools.product([True, False], repeat=2):
        target = tmp_path / f"{conda}-{docs}"
        config = generate(target, conda=conda, docs=docs)
        features = config["tool"]["pixi"]["feature"].values()
        tasks = {name for feature in features for name in feature.get("tasks", {})}
        text = (target / "CONTRIBUTING.md").read_text(encoding="utf-8")
        named = set(re.findall(r"pixi run (?:-e \S+ )?([a-z][a-z-]+)", text))
        assert {"test", "release", "upload-pypi", "github-release"} <= named
        # `gh` is a command
        assert named <= tasks | {"setup", "gh"}
        assert ("upload-conda" in named) == conda
        assert ("docs-build" in named) == docs
        assert "\n\n\n" not in text


def test_update_keeps_the_changelog(tmp_path: Path):
    generate(tmp_path)
    (tmp_path / "CHANGELOG.md").write_text("My own changes", encoding="utf-8")
    with warnings.catch_warnings():
        warnings.simplefilter("ignore", DirtyLocalWarning)
        copier.run_copy(
            str(ROOT),
            tmp_path,
            data={"project_name": "my-project", "description": "A trial"},
            defaults=True,
            overwrite=True,
            quiet=True,
            vcs_ref="HEAD",
        )
    text = (tmp_path / "CHANGELOG.md").read_text(encoding="utf-8")
    assert text == "My own changes"


def read_workflow(project: Path, name: str = "ci") -> dict:
    path = project / f".github/workflows/{name}.yml"
    return yaml.safe_load(path.read_text(encoding="utf-8"))


def check_pixi_commands(workflow: dict, pixi: dict) -> None:
    """Check that the workflow uses only environments and tasks that exist."""
    for job in workflow["jobs"].values():
        matrix = job.get("strategy", {}).get("matrix", {})
        for step in job["steps"]:
            for name, task in re.findall(
                r"pixi run --locked -e (\$\{\{.+?\}\}|\S+) (\S+)", step.get("run", "")
            ):
                names = matrix["environment"] if "matrix" in name else [name]
                for environment in names:
                    features = pixi["environments"][environment]["features"]
                    tasks = [pixi["feature"][f].get("tasks", {}) for f in features]
                    assert any(task in t for t in tasks), (environment, task)


def check_macos(project: Path, pixi: dict) -> None:
    """Check that macOS runs the same tasks as CI, but cannot make CI fail."""
    ci, macos = read_workflow(project), read_workflow(project, "macos")
    check_pixi_commands(macos, pixi)
    environments = {
        n for n, e in pixi["environments"].items() if "test" in e.get("features", [])
    }
    assert set(ci["jobs"]["test"]["strategy"]["matrix"]["environment"]) == environments
    expected = {f"pixi run --locked -e {name} test" for name in environments}
    for name, job in ci["jobs"].items():
        systems = job.get("strategy", {}).get("matrix", {}).get("os", [job["runs-on"]])
        assert not [s for s in systems if "macos" in s]
        if name not in {"lint", "test"}:
            expected |= {s["run"] for s in job["steps"] if "run" in s}
    (job,) = macos["jobs"].values()
    assert job["runs-on"] == "macos-latest"
    assert job["timeout-minutes"] == 30
    assert {s["run"] for s in job["steps"] if "run" in s} == expected
    assert macos["permissions"] == ci["permissions"] == {"contents": "read"}


def test_workflow_of_reference_project():
    workflow = read_workflow(ROOT)
    config = tomllib.loads((ROOT / "pyproject.toml").read_text(encoding="utf-8"))
    assert set(workflow["jobs"]) == {"lint", "test", "docs", "package", "template"}
    check_pixi_commands(workflow, config["tool"]["pixi"])
    check_macos(ROOT, config["tool"]["pixi"])
    for path in (ROOT / ".github/workflows").iterdir():
        text = path.read_text(encoding="utf-8")
        assert text.count("permissions:") == 1
        assert "secrets" not in text
        assert "upload" not in text


def test_all_supported_pythons_are_tested(tmp_path: Path):
    config = generate(tmp_path)
    pixi = config["tool"]["pixi"]
    pythons = [
        pixi["feature"].get(feature, pixi)["dependencies"]["python"]
        for environment in pixi["environments"].values()
        if "test" in environment.get("features", [])
        for feature in environment["features"][1:] or ["default"]
    ]
    assert sorted(pythons) == ["3.11.*", "3.14.*", "3.15.*"]
    assert config["project"]["requires-python"] == ">=3.11"
    # Without this, `pixi run test` would not know which environment to use.
    assert pixi["feature"]["test"]["tasks"]["test"]["default-environment"] == "test"


@pytest.mark.parametrize("notebooks", [True, False])
def test_docs_config(tmp_path: Path, monkeypatch: pytest.MonkeyPatch, notebooks: bool):
    pixi = generate(tmp_path, notebooks=notebooks)["tool"]["pixi"]
    monkeypatch.setattr("importlib.metadata.version", lambda name: "1.2.3")
    source = tmp_path / "docs/source"
    config = runpy.run_path(str(source / "conf.py"))
    assert config["html_title"] == "my-project 1.2.3"
    assert all((source / name).exists() for name in config["bibtex_bibfiles"])

    # On a new machine, Matplotlib first searches for fonts, which can take a while.
    assert config.get("nb_execution_timeout") == (300 if notebooks else None)

    css_files = [source / "_static" / name for name in config.get("html_css_files", [])]
    assert [path.exists() for path in css_files] == [True] * notebooks

    packages = set(pixi["feature"]["docs"]["dependencies"])
    extensions = {e for e in config["extensions"] if not e.startswith("sphinx.ext.")}
    used = {re.sub("[._]", "-", name) for name in extensions | {config["html_theme"]}}
    assert packages == used | {"sphinx"}
    assert ("myst-nb" in packages) == notebooks
    assert ("lab" in pixi["environments"]) == notebooks


def test_license(tmp_path: Path):
    config = generate(tmp_path / "default", author_name="Jane Doe")
    text = (tmp_path / "default/LICENSE").read_text(encoding="utf-8")
    assert config["project"]["license"] == "MIT"
    assert "Copyright (c) Jane Doe" in text

    config = generate(tmp_path / "none", license="none")
    assert "license" not in config["project"]
    assert not (tmp_path / "none/LICENSE").exists()


def test_real_projects_upload_to_public_targets_by_default(tmp_path: Path):
    config = generate(tmp_path)
    tasks = config["tool"]["pixi"]["feature"]["build"]["tasks"]
    assert "test.pypi.org" not in tasks["upload-pypi"]["cmd"]
    assert "https://anaconda.org/hydrocomputing" in tasks["upload-conda"]["cmd"]


def test_packages_are_only_built_from_files_in_git(tmp_path: Path):
    config = generate(tmp_path, conda_channel="https://prefix.dev/my-channel")
    tasks = config["tool"]["pixi"]["feature"]["build"]["tasks"]
    script = "python scripts/release.py"
    assert tasks["build-dist"]["cmd"] == f"{script} build"
    assert tasks["build-conda"]["cmd"] == f"{script} build-conda conda-dist"
    upload = f"{script} build-conda https://prefix.dev/my-channel"
    assert tasks["upload-conda"]["cmd"] == upload
    assert tasks["upload-pypi"]["depends-on"] == ["tag-check", "build-dist"]
    assert not [t for t in tasks.values() if "uv build" in t["cmd"]]
    assert not [t for t in tasks.values() if "pixi publish" in t["cmd"]]


def test_reference_project_never_uploads_to_public_targets():
    config = tomllib.loads((ROOT / "pyproject.toml").read_text(encoding="utf-8"))
    for task in config["tool"]["pixi"]["feature"]["build"]["tasks"].values():
        assert "https://pypi.org" not in task["cmd"]
        assert "anaconda.org" not in task["cmd"]
        if "uv publish" in task["cmd"]:
            assert "--publish-url https://test.pypi.org/legacy/" in task["cmd"]


def test_conda_channel_must_be_a_url(tmp_path: Path):
    # Otherwise, the package would only be built into a directory of this name.
    with pytest.raises(ValueError, match="conda-dist"):
        generate(tmp_path, conda_channel="hydrocomputing")


@pytest.mark.parametrize("name", ["My-Project", "1project", "my_project", "a--b"])
def test_invalid_project_names_are_rejected(tmp_path: Path, name: str):
    with pytest.raises(ValueError):
        generate(tmp_path, project_name=name)
