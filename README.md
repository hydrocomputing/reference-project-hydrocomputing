# Sample Python Project

## Purpose

This project serves several purposes:

1. It can be used as a template for a new project.
2. It can provide guidelines for updating old projects that where created
   before many of tools and common practices mentioned in this project did not
   exist yet.
3. I can be used as test ground to play with new tools. workflows, and
   concepts.

## Principles

This project is work in progress. It will change over time to account for new
developments. Since there are different kind of projects in terms of scope and
purpose, rarely all topics listed here apply.

## Tools

### Pixi and uv

This projects uses Pixi as much as possible. Pixi provides many features for
installing und managing packages, building cond packages, running tasks etc.
In addition, uv will be used for task Pixi does not support. This includes
building wheel and unlading them to PyPi.

### Tests with Pytest

Pytest is the quasi-standard for testing. We will use it. New projects will
use TDD. Old projects might have no or minimal test. Updating these old
projects will typically add test and will eventually make the use TDD too.

So far, no old project use coverage yet. But it should be a mid-to-long-term
goal to use coverage, and maybe more similar tools, for tests.

### Documentation with Sphinx

Documentation will be created with Sphinx. Old projects still use
ReStructuredText. New project should start with markdown and Myst. For several
projects substantial parts of the documentation is in Jupyter Notebooks.
The documentation of some projects is hosted on ReadtheDocs (RTD). Some are on
hosted with a provider as static cites. Eventually, hosting ob RTD should be
the final stage.

### Git

Version control is done with Git. Worktrees are an important tool.

### Linting

The main tool for linting is Ruff. Pylint will also be used because Ruff

## Workflows

### New projects

New projects will preferably created with `uv init <project_name>`, followed
by `pixi init --format pyproject <project_name>`. Alternatively,
`pixi init --format pixi <project_name>` that creates a `pixi.toml` maybe
applicable.

Conda packages for pure Python projects are build with `pixi-build-python`.
PyPi packages are build with `uv build --wheel`.

I also build Python extensions in Fortran. This process needs to be updated to
run in CI on GitHub to support all major operating systems. This currently out
of scope here.

### CI

So far projects don't use CI yet. We will use GitHub Actions later.

### Pixi tasks

Tasks with Pixi are the preferred way to automate workflows. Tasks essentially
replace Makefiles.

### Pixi environments

Building docs and tests are run in their own Pixi environments.

### Versioning

The single truth is the version in `pyproject.toml`:

```toml
[project]
version = "0.1.0"
```

The library, Sphinx, and other tools that can execute Python code will use
`importlib.metadata.version`:

```python
from importlib.metadata import version
```

A solutions needs to be found if future tools need a version at different
place.
