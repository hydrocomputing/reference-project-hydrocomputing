"""Reference project for released pure Python packages"""

from importlib.metadata import version

__version__ = version("sample-project-hydrocomputing")


def main() -> None:
    """Run the command-line entry point."""
    print(f"Hello from sample-project-hydrocomputing! (version {__version__})")
