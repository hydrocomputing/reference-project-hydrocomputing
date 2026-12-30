# Changelog

The versions of the conventions. Projects get them with `copier update`.

## 0.5.0

* Packages contain only files that are in Git. Before, ignored files in `src` got into
  the wheel and the conda package.
* PyPI also gets a source archive. The task `build-dist` replaces `build-wheel`.
* A release needs a `CHANGELOG.md` that starts with its version
* The package test also runs the commands of the package with `--help`
* If an upload fails, `release` shows how to continue
* The development and release steps are in `CONTRIBUTING.md` instead of `README.md`
