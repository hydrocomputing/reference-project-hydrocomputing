# Reference Python Project

## Purpose

This is the reference for how my released pure Python packages are set up. It is
written for me and the coding agents working for me. `main` contains only
adopted conventions; experiments live on their own branches or worktrees.

Fortran extensions, unreleased applications and models, and teaching material
are out of scope.

Terms are defined in [GLOSSARY.md](GLOSSARY.md), larger decisions are recorded
in [docs/adr](docs/adr). The
[documentation](https://reference-project-hydrocomputing.readthedocs.io) shows
what the docs setup produces.

## Start a new project

Generate it with [Copier](https://copier.readthedocs.io). Command-line entry
point, docs, notebooks, and conda package are optional:

```shell
pixi exec copier copy https://github.com/hydrocomputing/reference-project-hydrocomputing.git my-project
```

Copier uses the latest version tag. Add `--vcs-ref HEAD` to use the current
state instead. Then follow the steps that Copier prints.

For a project with docs, add this automation rule once in its settings on Read the
Docs: version type "Tag", pattern "SemVer versions", action "Activate version". It
applies only to new tags, so activate existing ones by hand.

To move a project to newer conventions, run this in its clean working tree and
review the diff:

```shell
pixi exec copier update
```

## Migrate a legacy project

Copy single pieces from the project at the root of this repository. Each stage
is usable on its own:

1. **Packaging**: Pixi, `pyproject.toml`, and a single version source.
2. **Linting**: Ruff and the pre-commit hook. Commit the reformatting
   separately.
3. **Tests**: for whatever code is being changed.
4. **Releases**: the release tasks, `scripts/release.py`, `CHANGELOG.md`, and
   `CONTRIBUTING.md`.
5. **Docs**: Read the Docs first, then reStructuredText to MyST file by file.
6. **CI**: `.gitattributes`, the environments `test-py311` and `test-py315`, and
   both files in `.github/workflows` without their `template` parts. A project
   without docs also leaves out the docs environment and `docs-build` there.

## Conventions

| Convention | Reason |
| --- | --- |
| Pixi for environments and tasks | One tool replaces environment managers and Makefiles |
| uv to build and upload to PyPI | Pixi does not support this |
| Packages contain only files in Git | Build tools also package ignored files, which `git status` does not show |
| PyPI also gets a source archive | conda-forge builds from it |
| `pixi.lock` as the only lock file | uv only builds, so `uv.lock` would be a second truth |
| Python `>=3.11`, raised yearly | Supports all versions that still get security fixes |
| Development on the version in `.python-version` | Same version for everyone |
| Environments for macOS, Linux, and Windows | Users have all three |
| GitHub Actions on Linux and Windows, with the oldest, the development, and the newest Python version | One Mac cannot show what breaks elsewhere |
| A separate workflow for macOS that may stay without a result | GitHub does not always have a machine, and the tasks also run on my Mac |
| CI only calls Pixi tasks | The same commands run locally |
| LF line endings everywhere | Windows checkouts would otherwise differ |
| Version only in `pyproject.toml` | Code reads it with `importlib.metadata.version` |
| MIT license by default | Short, permissive, and widely understood |
| TDD with pytest | Tests exist from the start |
| Branch coverage without a threshold | Realistic numbers have to come first |
| Ruff in a pre-commit hook | Finds problems before CI does |
| Pylint by hand | Finds what Ruff cannot, such as duplicate code |
| Sphinx with MyST-NB on Read the Docs | Markdown and notebooks with one parser |
| Furo theme with extensions for type hints, copy buttons, cards and tabs, and citations | Readable docs with little custom CSS |
| Docs show their version and stay online for each release at `/en/v<version>/` | Users of an older version need its docs |
| Releases run locally | CI needs no tokens and cannot publish anything |
| Releases start only after all checks pass | Uploads cannot be undone, so docs, packages, and commands are tested too |
| `CHANGELOG.md` starts with the version of the release | Users see what changed, and nobody forgets to write it |
| `github-release` publishes the changes on GitHub | GitHub notifies users who watch the releases |
| Development and release steps in `CONTRIBUTING.md` | PyPI shows the README to users |
| Tags never move | A version always means the same source |

`pixi task list` shows all tasks.

An experiment becomes a convention once it has worked in at least one real
released package. Add it to `template/` and to this table, with its reason. The
conventions of version 0.2.0 are the starting set and exempt from this rule.

## Change the conventions

The project at the root is generated from `template/`, so never edit its files
directly. The exception is the version in `pyproject.toml`.

1. Edit `template/` or `copier.yml`.
2. Run `pixi run template-sync` to regenerate the root project.
3. Run `pixi run template-check`, `pixi run template-test`, and
   `pixi run test`.
4. Describe the change in `CHANGELOG.md`, bump the version, commit, and tag the commit on `main` as `v<version>`.

This project is never published to PyPI or a public conda channel.
