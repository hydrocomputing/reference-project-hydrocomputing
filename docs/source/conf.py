"""Sphinx configuration."""

from importlib.metadata import version as get_version

project = "sample-project-hydrocomputing"
author = "Mike Müller"
release = version = get_version("sample-project-hydrocomputing")

extensions = ["myst_nb"]

nb_execution_mode = "auto"
nb_execution_raise_on_error = True
