"""Sphinx configuration."""

from importlib.metadata import version as get_version

project = "sample-project"
author = "Mike Müller"
release = version = get_version("sample-project")

extensions = ["myst_nb"]

nb_execution_mode = "auto"
nb_execution_raise_on_error = True
