# Safer Releases Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Bring what worked in the PhreeqPy releases 0.7.0 and 0.7.1 into the template, as conventions 0.5.0.

**Architecture:** `scripts/release.py` builds all packages from a temporary copy of the files in Git and compares each wheel with Git. The Pixi tasks call it instead of `uv build` and `pixi publish`. Everything else is a small addition to the template.

**Tech Stack:** Copier, Pixi, uv, pytest, GitHub Actions

**Spec:** None. The section "Decisions" takes its place. The code to port is in PhreeqPy at `v0.7.1`: `scripts/release.py`, `scripts/check_package.py`, `CONTRIBUTING.md`.

## Decisions

| Decision | Reason |
| --- | --- |
| Packages contain only files in Git | Today, an ignored file in `src` gets into the wheel and the conda package, although `git status` is clean. This happened in PhreeqPy 0.6.2. |
| Python `>=3.11`: all versions that still get security fixes | Requiring 3.13 excluded users of PhreeqPy 0.7.0 without a technical reason |
| Tests on 3.11, 3.14, and 3.15 | The oldest, the development, and the newest version find nearly everything, with as many CI jobs as now |
| PyPI also gets a source archive | conda-forge builds from it |
| `CHANGELOG.md` in Markdown, with one heading `## <version>` per version | PhreeqPy keeps its older format, but the docs here use Markdown |
| The release steps move from `README.md` to `CONTRIBUTING.md` | PyPI shows the README to users |
| `build-wheel` becomes `build-dist` | It builds two files now, and PhreeqPy uses this name |
| Docs get their own CI job, only on Linux | A failure is easier to find. macOS still builds them in its single job. |

Not part of this plan: `github-release` and the conda-forge recipe. They go to the branch `experiment/conda-forge` and are adopted after the next PhreeqPy release has used them.

## Global Constraints

- Edit `template/`, then run `pixi run template-sync`. Never edit generated files at the root.
- All combinations of the options `cli`, `docs`, `notebooks`, and `conda` keep working.
- The reference project never uploads to PyPI or a public conda channel.
- CI has no secrets and uploads nothing.
- Pushing, merging, and tagging need Mike's explicit yes.

## Review Focus

- A file name with spaces or umlauts in `src`: it is packaged. `git ls-files` needs `-z`, otherwise it quotes such names.
- An executable file in `src`: it stays executable in the copy.
- A new file that is not in Git yet: the error names it and does not only say that an import fails.
- A project without a command-line entry point: `package-test` does not look for a command.
- An upload that fails: the message lists only tasks that the project has.

---

### Task 1: Build only from files in Git

**Files:**
- Modify: `template/scripts/release.py`, `template/pyproject.toml.jinja`
- Test: `tests_template/test_release.py`, `tests_template/test_template.py`

**Interfaces:**
- Produces in `release.py`:
  - `git_files(*paths: str) -> list[str]`, from `git ls-files -z`
  - `source_copy() -> Iterator[Path]`, a context manager with the temporary copy
  - `build() -> None`, builds source archive and wheel into `dist` and checks the wheel
  - `check_wheel(wheel: Path) -> None`, raises `ReleaseError` with additional and missing files
  - `check_new_files() -> None`, raises `ReleaseError` with the files in `src` that are neither in Git nor ignored
  - `build_conda(target: str) -> None`: a target with `://` becomes `--target-channel <target>`, any other `--target-dir <ROOT/target> --force`
- Commands: `release.py build` and `release.py build-conda <target>`
- Tasks: `build-dist` replaces `build-wheel`. `build-conda` calls `build-conda conda-dist`. `upload-conda` calls `build-conda {{ conda_channel }}`.

- [ ] **Step 1:** Write the tests, with real Git repositories in `tmp_path`:
  - `test_copy_contains_only_files_in_git`: `src/my_project/ignored.py` is missing, `src/my_project/größe 1.txt` is there, and an executable file stays executable (not on Windows)
  - `test_wheel_with_additional_file_is_refused` and `test_wheel_with_missing_file_is_refused`: the message names the file
  - `test_new_file_stops_build`: the message names `src/my_project/new.py`
  - `test_build_conda_target`: `https://anaconda.org/x` and `conda-dist` give the options above, and `--path` is not `ROOT`
  - In `test_template.py`: `upload-conda` still contains the channel chosen in Copier
- [ ] **Step 2:** Run `pixi run template-test`. Expected: the new tests fail because the functions are missing.
- [ ] **Step 3:** Implement. `test_packages()` calls `build()`, and `test_conda()` calls `build_conda()`. `build()` and `build_conda()` start with `check_new_files()`.
- [ ] **Step 4:** Run `template-sync`, `template-test`, `template-check`, and `package-test`. Expected: all pass, and `dist` contains one `.tar.gz` and one `.whl`.
- [ ] **Step 5:** Repeat the original mistake: ignore `src/reference_project_hydrocomputing/unfinished.py` in `.git/info/exclude`, create it, and run `build-dist` and `build-conda`. Expected: the file is in neither package. Remove both again.
- [ ] **Step 6:** Commit: `Build packages only from the files in Git`

### Task 2: Changelog, failed uploads, and installed command

**Files:**
- Create: `template/CHANGELOG.md.jinja`, `template/CONTRIBUTING.md.jinja`, `template/{% if docs %}docs{% endif %}/source/changelog.md`, `CHANGELOG.md`
- Modify: `template/scripts/release.py`, `template/README.md.jinja`, `template/{% if docs %}docs{% endif %}/source/index.md.jinja`, `scripts/template.py`
- Test: `tests_template/test_release.py`, `tests_template/test_template.py`

**Interfaces:**
- Consumes: `build()` and `build_conda()` from Task 1
- Produces:
  - `check_changelog(version: str) -> None`, called by `check_release()`
  - `check_code(name: str, version: str, commands: list[str]) -> str`, replaces `import_code()`. `commands` are the names in `project.scripts`.

- [ ] **Step 1:** Write the tests:
  - `test_changelog_must_start_with_version`: `## 1.0.0` passes. `## 0.9.0`, `## 1.0.0rc1`, an empty section, and a missing file raise `ReleaseError` that names `CHANGELOG.md`.
  - `test_failed_upload_tells_how_to_continue`: if `upload-pypi` fails, the message contains `pixi run upload-pypi`, `pixi run upload-conda`, and `git push origin v1.0.0`, and says not to start `release` again. Without a conda package, `upload-conda` is missing.
  - `test_check_code_runs_commands`: a missing command and one that ends with an error fail. Without commands, nothing is looked up.
  - In `test_template.py`: each generated project has `CONTRIBUTING.md` and a `CHANGELOG.md` that `check_changelog()` accepts. `docs/source/changelog.md` exists only with docs.
- [ ] **Step 2:** Run `pixi run template-test`. Expected: only the new tests fail.
- [ ] **Step 3:** Implement. The commands run with `--help`, from the `scripts` directory of the tested environment, so that another installation on `PATH` is not used by mistake.
- [ ] **Step 4:** Move "Development" and "Releasing" from the README of the template to `CONTRIBUTING.md`. The README keeps a link. "Releasing" covers the PyPI token, the login for anaconda.org, the changelog, and what to do after a failed upload.
- [ ] **Step 5:** The root gets its own `CHANGELOG.md` with the changes of the conventions, starting with 0.5.0. Add it to `NOT_COMPARED` and `REPOSITORY_ONLY`.
- [ ] **Step 6:** Run `template-sync`, `template-test`, `template-check`, `docs-build`, and `package-test`. Expected: all pass.
- [ ] **Step 7:** Commit: `Check the changelog and the installed command before a release`

### Task 3: Python 3.11 and CI

**Files:**
- Modify: `template/pyproject.toml.jinja`, `template/.github/workflows/ci.yml.jinja`, `template/.github/workflows/macos.yml.jinja`, `template/{% if docs %}docs{% endif %}/source/conf.py.jinja`, `template/CONTRIBUTING.md.jinja`, `pixi.lock`
- Test: `tests_template/test_template.py`

**Interfaces:**
- Produces: the environment `test-py311` instead of `test-py313`, and the CI job `docs`

- [ ] **Step 1:** Change the tests:
  - The tested versions are `3.11.*`, `3.14.*`, and `3.15.*`, and `requires-python` is `>=3.11`
  - The CI jobs are `lint`, `test`, `package`, and, only with docs, `docs`
  - The macOS job has `timeout-minutes: 30`
  - `nb_execution_timeout` is 300 with notebooks and missing without
- [ ] **Step 2:** Run `pixi run template-test`. Expected: only the changed checks fail.
- [ ] **Step 3:** Implement, sync, and update the lock file.
- [ ] **Step 4:** Run `test` in all three environments, `lint`, `pylint`, `template-check`, `template-test`, `docs-build`, `package-test`, and `pixi lock --check`. Expected: all pass.
- [ ] **Step 5:** Commit: `Support Python 3.11 and give the docs their own CI job`

### Task 4: Conventions 0.5.0

**Files:**
- Modify: `README.md`, `CHANGELOG.md`, `pyproject.toml` (version), `pixi.lock`

- [ ] **Step 1:** Update the table of conventions, the migration stages, and the task names in `README.md`. New rows: packages only from files in Git, source archive, changelog. Changed rows: Python version, CI.
- [ ] **Step 2:** `CHANGELOG.md` says what existing projects have to do after `copier update`: replace the generated changelog with their own, and use `build-dist` instead of `build-wheel`. Raising or lowering `requires-python` is their own decision.
- [ ] **Step 3:** Set the version to 0.5.0 and run all tasks from Task 3 again. Expected: all pass.
- [ ] **Step 4:** Generate a project with all options and one with none, each as a new Git repository with one commit. Run `test`, `lint`, and `package-test` in both. Expected: all pass.
- [ ] **Step 5:** Commit: `Release conventions 0.5.0`
- [ ] **Step 6:** Have a fresh reviewer check the whole branch. Then ask Mike before pushing and opening the pull request.

## After the merge

1. Mike agrees to the tag `v0.5.0` on `main`.
2. Update igwp with `copier update` on its own branch. It has the same packaging problem.
3. Start `experiment/conda-forge` with `github-release`, the recipe, and the guide for conda-forge.
