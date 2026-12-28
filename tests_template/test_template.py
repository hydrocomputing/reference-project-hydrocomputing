import itertools
import re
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

    workflow = read_workflow(tmp_path)
    assert set(workflow["jobs"]) == {"lint", "test", "package"}
    commands = [s.get("run", "") for s in workflow["jobs"]["package"]["steps"]]
    assert any("package-test" in c for c in commands)
    assert any("docs-build" in c for c in commands) == options["docs"]
    check_pixi_commands(workflow, pixi)

    names = [p.name for p in tmp_path.rglob("*")]
    assert not [n for n in names if "{" in n or n.endswith(".jinja") or not n]
    for python_file in tmp_path.rglob("*.py"):
        compile(python_file.read_text(encoding="utf-8"), python_file, "exec")


def read_workflow(project: Path) -> dict:
    path = project / ".github/workflows/ci.yml"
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


def test_workflow_of_reference_project():
    workflow = read_workflow(ROOT)
    config = tomllib.loads((ROOT / "pyproject.toml").read_text(encoding="utf-8"))
    assert set(workflow["jobs"]) == {"lint", "test", "package", "template"}
    check_pixi_commands(workflow, config["tool"]["pixi"])
    assert workflow["permissions"] == {"contents": "read"}
    assert all("permissions" not in job for job in workflow["jobs"].values())
    text = (ROOT / ".github/workflows/ci.yml").read_text(encoding="utf-8")
    assert "secrets" not in text
    assert "upload" not in text


def test_oldest_supported_python_is_tested(tmp_path: Path):
    config = generate(tmp_path)
    oldest = config["project"]["requires-python"].removeprefix(">=")
    pixi = config["tool"]["pixi"]
    feature = pixi["feature"][f"py{oldest.replace('.', '')}"]
    assert feature["dependencies"]["python"] == f"{oldest}.*"
    # Without this, `pixi run test` would not know which environment to use.
    assert pixi["feature"]["test"]["tasks"]["test"]["default-environment"] == "test"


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


def test_reference_project_never_uploads_to_public_targets():
    config = tomllib.loads((ROOT / "pyproject.toml").read_text(encoding="utf-8"))
    for task in config["tool"]["pixi"]["feature"]["build"]["tasks"].values():
        assert "https://pypi.org" not in task["cmd"]
        assert "anaconda.org" not in task["cmd"]
        if "uv publish" in task["cmd"]:
            assert "--publish-url https://test.pypi.org/legacy/" in task["cmd"]


@pytest.mark.parametrize("name", ["My-Project", "1project", "my_project", "a--b"])
def test_invalid_project_names_are_rejected(tmp_path: Path, name: str):
    with pytest.raises(ValueError):
        generate(tmp_path, project_name=name)
