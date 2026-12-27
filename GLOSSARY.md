# Reference Project

A reference for how Mike's released pure Python packages are set up. It is
written for Mike and the coding agents working on his behalf.

## Language

**Reference project**:
This repository in its role as the model other projects follow. Its `main`
branch contains only adopted conventions, and its version is the version of the
conventions. It is not itself a released package.
_Avoid_: Playground, test ground

**Template**:
The part of the reference project from which new projects are generated and
later updated. It is the only place where conventions are edited.
_Avoid_: Skeleton, boilerplate, template (for the whole repository)

**Convention**:
A tool choice, setting, or workflow that the reference project prescribes for
released packages.
_Avoid_: Guideline, best practice, principle

**Experiment**:
A trial of a tool, workflow, or concept that is not yet a convention. It lives
on its own branch or worktree, never on `main`.
_Avoid_: Test, playground

**Adoption**:
The decision that turns an experiment into a convention, marked by merging it
into `main`. It requires that the experiment has worked in at least one real
released package; only the starting set of conventions, version 0.2.0, is exempt.

**Released package**:
A pure Python package published to PyPI and normally also to a conda channel.
It is the only kind of project the conventions cover; Fortran extensions,
unreleased applications and models, and teaching material are out of scope.
_Avoid_: Library, project (when the released kind is meant)

**Release**:
One version of a released package, identified by one Git tag and available
everywhere the package is published. Until every upload is up, it is incomplete;
all artifacts are built from the tagged source.
_Avoid_: Upload, publish (for the whole release)

**Legacy project**:
An existing released package that does not yet follow all conventions,
regardless of its age.
_Avoid_: Old project

**Migration**:
Bringing a legacy project into line with the conventions, possibly in stages.
_Avoid_: Update, upgrade, modernization
