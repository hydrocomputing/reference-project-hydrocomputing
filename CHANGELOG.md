# Changelog

The versions of the conventions. Projects get them with `copier update`.

## 0.6.0

* New task `github-release`: after the tag is pushed, it publishes the release on GitHub
  with the changes from `CHANGELOG.md`

After `copier update`:

* Run `pixi lock`
* Log in to GitHub once with `pixi run -e build gh auth login`

## 0.5.0

* Packages contain only files that are in Git. Before, ignored files in `src` got into
  the wheel and the conda package.
* PyPI also gets a source archive. The task `build-dist` replaces `build-wheel`.
* A release needs a `CHANGELOG.md` that starts with its version
* The package test also runs the commands of the package with `--help`
* If an upload fails, `release` shows how to continue
* The development and release steps are in `CONTRIBUTING.md` instead of `README.md`
* Python 3.11 and 3.12 are supported. CI tests Python 3.11, 3.14, and 3.15.
* The docs have their own CI job on Linux
* The CI job on macOS stops after 30 minutes
* Notebooks have 300 seconds for each cell when the docs are built

After `copier update`:

* Put your own changes into the new `CHANGELOG.md`. Later updates do not touch it.
* Move your own additions to the README sections "Development" and "Releasing" to
  `CONTRIBUTING.md`
* Decide which Python versions your project supports. If it needs more than 3.11, change
  `requires-python` and the environment `test-py311`.
* Run `pixi lock`
