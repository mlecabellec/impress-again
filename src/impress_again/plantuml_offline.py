"""Optional build-time offline PlantUML SVG renderer for air-gapped presentations."""

from __future__ import annotations

import re
import shlex
import shutil
import subprocess

from impress_again.models import RenderingConfig

_XML_HEADER_RE = re.compile(r"<\?xml[^>]*\?>", re.IGNORECASE)
_DOCTYPE_RE = re.compile(r"<!DOCTYPE[^>]*>", re.IGNORECASE)


def _strip_svg_headers(svg_text: str) -> str:
    svg_text = _XML_HEADER_RE.sub("", svg_text)
    svg_text = _DOCTYPE_RE.sub("", svg_text)
    return svg_text.strip()


def resolve_plantuml_command(rendering: RenderingConfig) -> list[str] | None:
    """Return command argv for local PlantUML rendering if enabled and available."""
    if rendering.plantuml_local_cmd:
        parts = shlex.split(rendering.plantuml_local_cmd)
        if parts and shutil.which(parts[0]):
            return parts
        return None
    if rendering.plantuml_offline:
        exe = shutil.which("plantuml")
        if exe:
            return [exe]
    return None


def render_plantuml_offline_svg(source: str, rendering: RenderingConfig) -> str | None:
    """Render PlantUML source to an inline SVG using local CLI if configured.

    Returns SVG markup on success, or None if offline rendering is disabled/unavailable.
    """
    cmd = resolve_plantuml_command(rendering)
    if not cmd:
        return None

    full_cmd = [*cmd, "-tsvg", "-pipe"]
    try:
        proc = subprocess.run(
            full_cmd,
            input=source.encode("utf-8"),
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            timeout=30,
            check=False,
        )
    except (OSError, subprocess.SubprocessError):
        return None

    if proc.returncode != 0:
        return None

    output = proc.stdout.decode("utf-8", errors="replace").strip()
    if "<svg" not in output.lower():
        return None
    return _strip_svg_headers(output)
