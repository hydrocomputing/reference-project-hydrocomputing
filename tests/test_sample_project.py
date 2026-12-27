import tomllib
from pathlib import Path

import pytest

import sample_project


def test_version_matches_pyproject():
    path = Path(__file__).parents[1] / "pyproject.toml"
    project = tomllib.loads(path.read_text(encoding="utf-8"))["project"]
    assert sample_project.__version__ == project["version"]


def test_main(capsys: pytest.CaptureFixture[str]):
    sample_project.main()
    assert sample_project.__version__ in capsys.readouterr().out
