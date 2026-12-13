"""Build the autonomous all-in-one `impress-again` executable via PyInstaller."""

from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
PKG = ROOT / "src" / "impress_again"


def main() -> None:
    sep = ";" if os.name == "nt" else ":"
    templates_src = PKG / "templates"
    vendor_src = PKG / "vendor"
    entry_script = PKG / "__main__.py"

    cmd = [
        sys.executable,
        "-m",
        "PyInstaller",
        "--noconfirm",
        "--clean",
        "--onefile",
        "--name",
        "impress-again",
        "--paths",
        str(ROOT / "src"),
        "--add-data",
        f"{templates_src}{sep}impress_again/templates",
        "--add-data",
        f"{vendor_src}{sep}impress_again/vendor",
        "--collect-submodules",
        "markdown.extensions",
        "--collect-submodules",
        "pygments.lexers",
        "--collect-submodules",
        "pygments.formatters",
        str(entry_script),
    ]
    print("Running:", " ".join(cmd))
    subprocess.run(cmd, cwd=str(ROOT), check=True)
    binary = ROOT / "dist" / ("impress-again.exe" if os.name == "nt" else "impress-again")
    print(f"Built autonomous executable: {binary} ({binary.stat().st_size / (1024 * 1024):.2f} MiB)")


if __name__ == "__main__":
    main()
