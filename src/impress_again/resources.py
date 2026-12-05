"""Resource path helpers compatible with both source checkouts and PyInstaller binaries."""

from __future__ import annotations

import sys
from pathlib import Path


def get_package_root() -> Path:
    """Return the root directory containing `templates/` and `vendor/`.

    When running inside a PyInstaller onefile binary, assets are unpacked to
    `sys._MEIPASS/impress_again`. Otherwise they live next to this module.
    """
    if getattr(sys, "frozen", False) and hasattr(sys, "_MEIPASS"):
        return Path(sys._MEIPASS) / "impress_again"
    return Path(__file__).resolve().parent


def get_builtin_templates_dir() -> Path:
    return get_package_root() / "templates"


def get_vendor_dir() -> Path:
    return get_package_root() / "vendor"
