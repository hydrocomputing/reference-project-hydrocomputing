"""Reference project for released pure Python packages"""

from importlib.metadata import version

__version__ = version("reference-project-hydrocomputing")


def main() -> None:
    """Run the command-line entry point."""
    print(f"Hello from reference-project-hydrocomputing! (version {__version__})")
