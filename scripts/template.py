"""Keep the root project identical to what the template generates."""

import argparse
import os
import shutil
import subprocess
import sys
import tempfile
import tomllib
import warnings
from pathlib import Path

import copier
from copier.errors import DirtyLocalWarning

ROOT = Path(__file__).resolve().parents[1]

ANSWERS = {
    "project_name": "reference-project-hydrocomputing",
    "description": "Reference project for released pure Python packages",
    "license": "MIT",
    "cli": True,
    "docs": True,
    "notebooks": True,
    "pypi_target": "testpypi",
    "conda": True,
    "conda_channel": "conda-dist",
}

# Generated, but the root project has none or its own.
NOT_COMPARED = {".copier-answers.yml", "CHANGELOG.md", "README.md"}

# Files and directories that exist only in this repository.
REPOSITORY_ONLY = (
    "CHANGELOG.md",
    "GLOSSARY.md",
    "README.md",
    "copier.yml",
    "docs/adr/",
    "docs/superpowers/",
    "pixi.lock",
    "scripts/template.py",
    "template/",
    "tests_template/",
)


def generate(target: Path) -> set[str]:
    """Generate the root project into `target` and return its files."""
    pyproject = (ROOT / "pyproject.toml").read_text(encoding="utf-8")
    # The root project owns its version, everything else comes from the template.
    version = tomllib.loads(pyproject)["project"]["version"]
    with warnings.catch_warnings():
        warnings.simplefilter("ignore", DirtyLocalWarning)
        copier.run_copy(
            str(ROOT),
            target,
            data=ANSWERS | {"version": version},
            defaults=True,
            quiet=True,
            vcs_ref="HEAD",
        )
    files = {p.relative_to(target).as_posix() for p in target.rglob("*") if p.is_file()}
    return files - NOT_COMPARED


def root_files() -> set[str]:
    """Return the files of the root project that Git does not ignore."""
    command = ["git", "ls-files", "--cached", "--others", "--exclude-standard"]
    output = subprocess.run(
        command, cwd=ROOT, check=True, capture_output=True, encoding="utf-8"
    ).stdout
    return {
        name
        for name in output.splitlines()
        if (ROOT / name).is_file() and not name.startswith(REPOSITORY_ONLY)
    }


def is_same(first: Path, second: Path) -> bool:
    """Compare the content and the executable bit of two files."""
    return (
        second.is_file()
        and first.read_bytes() == second.read_bytes()
        and os.access(first, os.X_OK) == os.access(second, os.X_OK)
    )


def main() -> None:
    """Check or synchronize the root project."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("command", choices=["check", "sync"])
    command = parser.parse_args().command
    with tempfile.TemporaryDirectory() as directory:
        target = Path(directory) / "project"
        generated = generate(target)
        changed = sorted(n for n in generated if not is_same(target / n, ROOT / n))
        extra = sorted(root_files() - generated)
        if command == "sync":
            for name in changed:
                (ROOT / name).parent.mkdir(parents=True, exist_ok=True)
                shutil.copy(target / name, ROOT / name)
                print(f"updated {name}")
            changed = []
    for name in changed:
        print(f"differs from the template: {name}")
    for name in extra:
        print(f"not in the template: {name}")
    if changed or extra:
        sys.exit(
            "Edit template/, run `pixi run template-sync`, and remove extra files."
        )


if __name__ == "__main__":
    main()
