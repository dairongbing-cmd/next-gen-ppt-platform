"""Path helpers for resolving reference assets within the project."""

from pathlib import Path


def get_project_root() -> Path:
    """Return the absolute path to next-gen-ppt-platform/."""
    return Path(__file__).resolve().parent.parent.parent


def get_ppt_master_root() -> Path:
    """Return the absolute path to the ppt-master skill directory."""
    return get_project_root() / "reference" / "ppt-master" / "skills" / "ppt-master"


def get_ppt_master_scripts() -> Path:
    """Return the absolute path to ppt-master scripts directory."""
    return get_ppt_master_root() / "scripts"


def get_projects_dir() -> Path:
    """Return the writable projects output directory."""
    p = get_project_root() / "projects"
    p.mkdir(parents=True, exist_ok=True)
    return p


def get_exports_dir() -> Path:
    """Return the writable exports directory for generated PPTX files."""
    p = get_project_root() / "exports"
    p.mkdir(parents=True, exist_ok=True)
    return p
