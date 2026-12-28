"""Sphinx configuration."""

from importlib.metadata import version as get_version

project = "reference-project-hydrocomputing"
author = "Mike Müller"
release = version = get_version("reference-project-hydrocomputing")

# Shown below the project name on every page
html_theme_options = {"description": f"Version {release}"}

extensions = ["myst_nb"]

nb_execution_mode = "auto"
nb_execution_raise_on_error = True
