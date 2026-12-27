"""Reference project for released pure Python packages"""

from importlib.metadata import version

__version__ = version("sample-project")


def main() -> None:
    """Run the command-line entry point."""
    print(f"Hello from sample-project! (version {__version__})")
