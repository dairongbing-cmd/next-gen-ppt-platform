"""Async wrapper around ppt-master's SVG-to-PPTX compilation pipeline.

Hooks into ppt-master's native DrawingML engine programmatically
rather than via CLI, so we can stream progress events upstream.
"""

from __future__ import annotations

import sys
import asyncio
from datetime import datetime
from pathlib import Path
from typing import AsyncGenerator

from models.sse import SSEStatusResponse, SSESlideChunk, SSELogChunk, SSEErrorResponse, SSECompleteResponse
from utils.path_helpers import get_ppt_master_scripts, get_exports_dir


# Ensure ppt-master scripts are importable
_PPT_MASTER_SCRIPTS = str(get_ppt_master_scripts())
if _PPT_MASTER_SCRIPTS not in sys.path:
    sys.path.insert(0, _PPT_MASTER_SCRIPTS)

# Ensure ppt-master root is also on path (for icon templates etc.)
_PPT_MASTER_ROOT = str(get_ppt_master_scripts().parent)
if _PPT_MASTER_ROOT not in sys.path:
    sys.path.insert(0, _PPT_MASTER_ROOT)


class PPTPipelineError(Exception):
    """Raised when the ppt-master pipeline encounters an error."""


async def run_svg_to_pptx_stream(
    project_path: Path,
    svg_source_dir: str = "svg_final",
    transition: str = "fade",
) -> AsyncGenerator[str, None]:
    """Convert SVGs to PPTX using ppt-master's native engine, yielding SSE events.

    This is the core streaming pipeline that wraps create_pptx_with_native_svg().
    Each slide's conversion is yielded as an SSE event so the frontend can
    render progress in real time.
    """
    from svg_to_pptx.pptx_discovery import find_svg_files, find_notes_files
    from svg_to_pptx.pptx_dimensions import get_project_info
    from svg_to_pptx.pptx_builder import create_pptx_with_native_svg
    from svg_to_pptx.pptx_narration import find_narration_files

    svg_files, source_name = find_svg_files(project_path, source=svg_source_dir)
    if not svg_files:
        yield SSEErrorResponse(detail=f"No SVG files found in {project_path / svg_source_dir}").to_string()
        return

    canvas_info = get_project_info(str(project_path))
    canvas_format = canvas_info.get("format", None)

    yield SSELogChunk(message=f"Found {len(svg_files)} SVG files ({source_name})").to_string()
    if canvas_format:
        yield SSELogChunk(message=f"Canvas format: {canvas_format}").to_string()

    output_path = get_exports_dir() / f"{project_path.name}_{datetime.now().strftime('%Y%m%d_%H%M%S')}.pptx"

    # Read SVG contents for streaming preview
    for i, svg_path in enumerate(svg_files):
        slide_index = i + 1
        try:
            svg_text = await asyncio.to_thread(svg_path.read_text, encoding="utf-8")
        except Exception:
            svg_text = None

        yield SSESlideChunk(
            slide_index=slide_index,
            total_slides=len(svg_files),
            svg_content=svg_text,
            slide_title=svg_path.stem,
        ).to_string()

        yield SSEStatusResponse(
            status=f"Processing slide {slide_index}/{len(svg_files)}: {svg_path.name}"
        ).to_string()

    # Run the actual PPTX conversion in a thread (synchronous CPU-bound work)
    yield SSELogChunk(message="Compiling native DrawingML shapes...", level="info").to_string()
    yield SSEStatusResponse(status="Building PPTX...").to_string()

    try:
        notes = find_notes_files(project_path, svg_files)
        narration_audio = find_narration_files(project_path, svg_files)
        animation_config = _try_load_animation_config(project_path)

        await asyncio.to_thread(
            create_pptx_with_native_svg,
            svg_files=svg_files,
            output_path=output_path,
            canvas_format=canvas_format,
            transition=transition,
            notes=notes,
            enable_notes=bool(notes),
            use_native_shapes=True,
            animation_config=animation_config if animation_config else None,
            narration_audio=narration_audio,
            verbose=False,
        )
    except Exception as exc:
        yield SSEErrorResponse(detail=f"PPTX compilation failed: {exc}").to_string()
        return

    yield SSELogChunk(message=f"PPTX saved: {output_path.name} ({_fmt_size(output_path)})", level="info").to_string()
    yield SSECompleteResponse(
        pptx_url=f"/api/v1/presentations/download/{output_path.name}",
        slide_count=len(svg_files),
    ).to_string()


def _try_load_animation_config(project_path: Path) -> dict | None:
    """Attempt to load animations.json if it exists."""
    anim_path = project_path / "animations.json"
    if not anim_path.is_file():
        return None
    import json
    try:
        return json.loads(anim_path.read_text())
    except Exception:
        return None


def _fmt_size(path: Path) -> str:
    size = path.stat().st_size
    for unit in ("B", "KB", "MB"):
        if size < 1024:
            return f"{size:.1f} {unit}"
        size /= 1024
    return f"{size:.1f} GB"


