"""Presentation SSE streaming endpoint.

Two-generation API surface:
  - Legacy: POST/GET /api/v1/presentations/stream (single-shot, no HITL)
  - V2 State Machine: /api/v1/presentations/session/* (multi-phase HITL pipeline)

The V2 pipeline implements REFACTOR_SPEC_V2:
  Phase 0 (input normalization) → Phase 1 (strategist) → HITL intercept
  → Phase 2 (page-by-page streaming) → Phase 3 (quality gate + compile)
"""

from pathlib import Path

import httpx

from fastapi import APIRouter, HTTPException, Query
from fastapi.responses import StreamingResponse, FileResponse
from starlette.background import BackgroundTask

from models.presentation import (
    GeneratePresentationRequest,
    CreateSessionRequest,
    OutlineConfirmRequest,
    SlideImageReplaceRequest,
    SessionPhase,
)
from models.sse import (
    SSEStatusResponse,
    SSELogChunk,
    SSEErrorResponse,
    SSECompleteResponse,
    SSEOutlineReady,
    SSEAwaitingConfirmation,
    SSESlidePageComplete,
    SSEImagePoolFetched,
    SSEClipScored,
    SSEVisionFinalist,
)
from services.ppt_pipeline import run_svg_to_pptx_stream
from services.content_generator import generate_slide_content, test_connection, list_models
from services.image_processor import run_image_pipeline, preload_clip_model
from services.state_machine import (
    create_session,
    get_session,
    transition_to,
    set_error,
    confirm_session,
    reject_session,
    wait_for_confirmation,
    record_slide_rendered,
    cache_image_candidates,
    get_cached_candidates,
    set_pipeline_state,
    set_page_hash,
    get_page_hash,
    delete_session,
)
from services.document_parser import normalize_input, InputMode
from services.strategist import run_strategist
from utils.path_helpers import get_exports_dir

router = APIRouter(prefix="/api/v1/presentations", tags=["presentations"])


# ===========================================================================
# Legacy single-shot endpoints (kept for backward compatibility)
# ===========================================================================


@router.post("/stream")
async def generate_presentation_stream(request: GeneratePresentationRequest):
    """Generate a presentation and stream slide progress via SSE.

    Two-phase pipeline:
      1. Content generation — LLM → structured outline → SVG slides
      2. PPTX compilation — ppt-master native DrawingML engine

    Each event is a JSON payload with a `type` discriminator:
    - `status`: human-readable progress message
    - `slide_chunk`: SVG content for one slide
    - `log`: informational log line
    - `error`: fatal error detail
    - `complete`: final result with pptx_url
    """
    async def inner():
        # Phase 1: AI content generation → SVG slides
        result: list[Path] = []
        async for event in generate_slide_content(
            prompt=request.prompt,
            n_slides=request.n_slides,
            style=request.style,
            tone=request.tone,
            language=request.language,
            content_provider=request.content_provider,
            content_api_key=request.content_api_key,
            content_model=request.content_model or None,
            image_mode=request.image_mode,
            pexels_api_key=request.pexels_api_key,
            pixabay_api_key=request.pixabay_api_key,
            vision_provider=request.vision_provider,
            vision_api_key=request.vision_api_key,
            _result=result,
        ):
            yield event

        if not result:
            yield SSEErrorResponse(detail="Content generation returned no project directory").to_string()
            return

        project_dir = result[0]

        # Phase 2: PPTX compilation via ppt-master
        async for sse_event in run_svg_to_pptx_stream(
            project_path=project_dir,
            svg_source_dir="svg_final",
        ):
            yield sse_event

    return StreamingResponse(
        inner(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
            "X-Accel-Buffering": "no",
        },
    )


@router.get("/stream")
async def generate_presentation_stream_get(
    prompt: str = Query(default="", description="Presentation topic"),
    n_slides: int = Query(default=6, ge=1, le=30),
    style: str = Query(default="magazine"),
    tone: str = Query(default="professional"),
    language: str = Query(default="zh-CN"),
    content_provider: str = Query(default="claude"),
    content_api_key: str = Query(default=""),
    content_model: str = Query(default=""),
    image_mode: str = Query(default="none"),
    pexels_api_key: str = Query(default=""),
    pixabay_api_key: str = Query(default=""),
    vision_provider: str = Query(default="claude"),
    vision_api_key: str = Query(default=""),
):
    """GET variant for ease of testing in Swagger UI and EventSource from browser."""
    request = GeneratePresentationRequest(
        prompt=prompt,
        n_slides=n_slides,
        style=style,
        tone=tone,
        language=language,
        content_provider=content_provider,
        content_api_key=content_api_key,
        content_model=content_model,
        image_mode=image_mode,
        pexels_api_key=pexels_api_key,
        pixabay_api_key=pixabay_api_key,
        vision_provider=vision_provider,
        vision_api_key=vision_api_key,
    )
    return await generate_presentation_stream(request)


@router.get("/download/{filename}")
async def download_pptx(filename: str):
    """Download a generated PPTX file by filename."""
    file_path = get_exports_dir() / filename
    if not file_path.is_file():
        raise HTTPException(status_code=404, detail=f"File not found: {filename}")

    return FileResponse(
        path=str(file_path),
        media_type="application/vnd.openxmlformats-officedocument.presentationml.presentation",
        filename=filename,
    )


@router.get("/image-pipeline")
async def run_image_pipeline_endpoint_get(
    keyword: str = Query(default="business meeting", description="Search keyword for background image"),
    theme_color: str = Query(default="#0f0f23", description="Hex theme color for overlay"),
    overlay_opacity: float = Query(default=0.40, ge=0.0, le=1.0),
    pexels_api_key: str = Query(default=""),
    pixabay_api_key: str = Query(default=""),
    vision_provider: str = Query(default="claude", description="Vision LLM: claude, openai, qwen, zhipu, deepseek"),
    vision_api_key: str = Query(default="", description="API key for the selected vision provider"),
):
    """GET variant for Swagger UI testing convenience."""
    return await run_image_pipeline_endpoint(
        keyword=keyword,
        theme_color=theme_color,
        overlay_opacity=overlay_opacity,
        pexels_api_key=pexels_api_key,
        pixabay_api_key=pixabay_api_key,
        vision_provider=vision_provider,
        vision_api_key=vision_api_key,
    )


@router.post("/image-pipeline")
async def run_image_pipeline_endpoint(
    keyword: str = Query(default="business meeting", description="Search keyword for background image"),
    theme_color: str = Query(default="#0f0f23", description="Hex theme color for overlay"),
    overlay_opacity: float = Query(default=0.40, ge=0.0, le=1.0),
    pexels_api_key: str = Query(default=""),
    pixabay_api_key: str = Query(default=""),
    vision_provider: str = Query(default="claude", description="Vision LLM: claude, openai, qwen, zhipu, deepseek"),
    vision_api_key: str = Query(default="", description="API key for the selected vision provider"),
):
    """Run the complete 10→3→1 image pipeline and stream progress via SSE.

    Four stages:
    1. Batch search Pexels + Pixabay (10 candidates)
    2. Local CLIP-ViT-B-32 scoring (10 → 3)
    3. Multi-provider Vision LLM selection (3 → 1)
    4. PPTist Cover crop + semi-transparent overlay

    Supported vision providers: claude, openai, qwen (通义千问), zhipu (智谱), deepseek.
    The final event (type: 'image_ready') contains the processed image as
    a base64 data URI ready for SVG embedding.
    """
    async def inner():
        async for sse_event in run_image_pipeline(
            keyword=keyword,
            pexels_api_key=pexels_api_key,
            pixabay_api_key=pixabay_api_key,
            vision_provider=vision_provider,
            vision_api_key=vision_api_key,
            theme_color=theme_color,
            overlay_opacity=overlay_opacity,
        ):
            yield sse_event

    return StreamingResponse(
        inner(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
            "X-Accel-Buffering": "no",
        },
    )


# ===========================================================================
# V2 State Machine endpoints (REFACTOR_SPEC_V2)
# ===========================================================================


@router.post("/session/create")
async def create_presentation_session(request: CreateSessionRequest):
    """Create a new presentation session and run Phase 0 → Phase 1.

    Phase 0: Normalizes input (text prompt → Markdown).
    Phase 1: Strategist LLM → outline JSON + 8 design parameters.

    Returns the outline and design_spec for HITL review.
    The session is left in `hitl_waiting` phase — the frontend must
    call /session/{id}/confirm to proceed, or /session/{id}/reject to abort.
    """
    # Phase 0: create session
    session = create_session(request)

    try:
        # Phase 0: normalize input
        markdown = await normalize_input(InputMode.text, request.prompt)
        session.normalized_markdown = markdown
        transition_to(session.session_id, SessionPhase.phase_1_strategy)

        # Phase 1: strategist
        outline, design_spec = await run_strategist(
            markdown_content=markdown,
            n_slides=request.n_slides,
            tone=request.tone,
            language=request.language,
            content_provider=request.content_provider,
            content_api_key=request.content_api_key,
            content_model=request.content_model or None,
        )

        session.outline = outline
        session.design_spec = design_spec
        session.total_slides = len(outline.get("slides", []))
        transition_to(session.session_id, SessionPhase.hitl_waiting)

        return {
            "session_id": session.session_id,
            "phase": session.phase.value,
            "outline": outline,
            "design_spec": design_spec.model_dump(),
            "total_slides": session.total_slides,
        }

    except Exception as exc:
        set_error(session.session_id, str(exc))
        raise HTTPException(status_code=500, detail=str(exc))


@router.post("/session/{session_id}/confirm")
async def confirm_outline(session_id: str, request: OutlineConfirmRequest):
    """HITL confirmation: user approves (and optionally modifies) the outline.

    Advances the session from hitl_waiting → phase_2_streaming.
    The frontend should then connect to GET /session/{id}/stream
    to receive page-by-page SSE events.
    """
    if session_id != request.session_id:
        raise HTTPException(status_code=400, detail="session_id mismatch")

    try:
        session = confirm_session(request)
        return {
            "session_id": session.session_id,
            "phase": session.phase.value,
            "total_slides": session.total_slides,
            "message": "Outline confirmed. Phase 2 streaming is ready.",
        }
    except ValueError as exc:
        raise HTTPException(status_code=409, detail=str(exc))


@router.post("/session/{session_id}/reject")
async def reject_outline(session_id: str, reason: str = Query(default="User rejected the outline")):
    """HITL rejection: user declines the outline. Session moves to error state."""
    try:
        session = reject_session(session_id, reason)
        return {
            "session_id": session.session_id,
            "phase": session.phase.value,
            "message": reason,
        }
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc))


@router.get("/session/{session_id}/stream")
async def stream_session_slides(
    session_id: str,
    ppt_style: str = Query(default="", description="Override visual style (empty = use design_spec)"),
):
    """Phase 2 SSE stream: generate and stream slides page-by-page.

    Connects to an already-confirmed session and streams:
      - slide_page_complete events (SVG + metadata per page)
      - image_pool_fetched / clip_scored / vision_finalist (per-slide image pipeline)
      - log events (progress)
      - complete event (with pptx_url at end)

    The session must be in phase_2_streaming (confirmed via /session/{id}/confirm).
    """
    session = get_session(session_id)
    if session is None:
        raise HTTPException(status_code=404, detail=f"Session not found: {session_id}")

    if session.phase != SessionPhase.phase_2_streaming:
        raise HTTPException(
            status_code=409,
            detail=f"Session is in {session.phase.value}, not phase_2_streaming. Confirm first.",
        )

    outline = session.outline
    design_spec = session.design_spec
    if outline is None or design_spec is None:
        raise HTTPException(status_code=500, detail="Session has no outline or design_spec")

    style = ppt_style or design_spec.visual_style

    async def inner():
        import uuid
        from utils.path_helpers import get_projects_dir
        from services.content_generator import render_slides_batch

        slides = outline.get("slides", [])
        total = len(slides)

        yield SSELogChunk(message=f"Phase 2 streaming: {total} slides, style={style}").to_string()

        # Create project directory
        project_id = uuid.uuid4().hex[:12]
        project_dir = get_projects_dir() / f"gen_{project_id}"
        svg_dir = project_dir / "svg_final"
        svg_dir.mkdir(parents=True, exist_ok=True)

        # Build spec_lock from Phase 1 design_spec
        spec_lock = design_spec.model_dump() if design_spec else None

        # Page-by-page rendering via shared batch executor
        async for event in render_slides_batch(
            outline=outline,
            style=style,
            language=session.language,
            image_mode=design_spec.image_behavior,
            pexels_api_key=session.pexels_api_key,
            pixabay_api_key=session.pixabay_api_key,
            vision_provider=session.vision_provider,
            vision_api_key=session.vision_api_key,
            project_dir=project_dir,
            svg_dir=svg_dir,
            spec_lock=spec_lock,
            session_id=session_id,
            on_slide_rendered=lambda idx, svg: record_slide_rendered(session_id, idx, svg),
        ):
            yield event

        # Phase 3: Quality gate + PPTX compile
        transition_to(session_id, SessionPhase.phase_3_compiling)
        yield SSEStatusResponse(status="Running SVG quality audit + PPTX compilation...").to_string()

        async for sse_event in run_svg_to_pptx_stream(
            project_path=project_dir,
            svg_source_dir="svg_final",
        ):
            yield sse_event

        transition_to(session_id, SessionPhase.complete)

    return StreamingResponse(
        inner(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
            "X-Accel-Buffering": "no",
        },
    )


@router.get("/session/{session_id}/status")
async def get_session_status(session_id: str):
    """Poll current session phase and progress."""
    session = get_session(session_id)
    if session is None:
        raise HTTPException(status_code=404, detail=f"Session not found: {session_id}")

    return {
        "session_id": session.session_id,
        "phase": session.phase.value,
        "slides_rendered": session.slides_rendered,
        "total_slides": session.total_slides,
        "error_message": session.error_message,
    }


@router.delete("/session/{session_id}")
async def delete_presentation_session(session_id: str):
    """Delete a session and free its memory."""
    if not delete_session(session_id):
        raise HTTPException(status_code=404, detail=f"Session not found: {session_id}")
    return {"session_id": session_id, "deleted": True}


@router.patch("/session/{session_id}/slides/replace-image")
async def replace_slide_image(session_id: str, request: SlideImageReplaceRequest):
    """Manual image replacement for a single slide (Task 3).

    Replaces the <image> href attribute in the cached SVG with a new
    base64 data URI derived from the provided image URL. Uses regex-based
    XML manipulation for reliability with SVG namespace content.

    After replacement, the page hash is updated for incremental
    hot-update detection, enabling re-compilation of only this slide.
    """
    import base64
    import hashlib
    import re

    session = get_session(session_id)
    if session is None:
        raise HTTPException(status_code=404, detail=f"Session not found: {session_id}")

    page_index = request.page_index
    if page_index not in session.slide_svgs:
        raise HTTPException(status_code=404, detail=f"Slide {page_index} not found in session")

    svg_content = session.slide_svgs[page_index]

    # Download the replacement image and convert to base64 data URI
    new_image_url = request.image_url
    try:
        async with httpx.AsyncClient(timeout=30) as client:
            resp = await client.get(new_image_url, follow_redirects=True)
            resp.raise_for_status()
            img_bytes = resp.content
    except Exception as exc:
        raise HTTPException(status_code=400, detail=f"Failed to download replacement image: {exc}")

    # Detect content type from response headers or magic bytes
    content_type = resp.headers.get("content-type", "image/jpeg")
    if "png" in content_type:
        mime = "image/png"
    elif "webp" in content_type:
        mime = "image/webp"
    else:
        mime = "image/jpeg"
    data_uri = f"data:{mime};base64,{base64.b64encode(img_bytes).decode('ascii')}"

    # Replace href in <image> elements via regex
    # Pattern: matches href="..." inside <image ... /> tags
    # We target the primary image (id="slide-{page_index}-img-*")
    img_id_pattern = rf'id="slide-{page_index}-img-[^"]*"'

    replaced_count = 0
    def replace_href(match):
        nonlocal replaced_count
        tag = match.group(0)
        # Replace the href value
        new_tag = re.sub(r'href="[^"]*"', f'href="{data_uri}"', tag)
        if new_tag != tag:
            replaced_count += 1
        return new_tag

    # Find <image ... /> tags (self-closing or with closing tag)
    updated_svg = re.sub(
        r'<image\s[^>]*/?>',
        replace_href,
        svg_content,
    )

    if replaced_count == 0:
        raise HTTPException(
            status_code=404,
            detail=f"No <image> elements found in slide {page_index} SVG",
        )

    # Store updated SVG and recompute page hash
    session.slide_svgs[page_index] = updated_svg
    new_hash = hashlib.sha256(updated_svg.encode()).hexdigest()[:16]
    session.page_hashes[page_index] = new_hash

    # Retrieve available candidates for the frontend image review panel
    candidates = get_cached_candidates(session_id, page_index)

    return {
        "session_id": session_id,
        "page_index": page_index,
        "replaced_count": replaced_count,
        "new_hash": new_hash,
        "svg_content": updated_svg,
        "available_candidates": candidates,
    }


# ---------------------------------------------------------------------------
# Settings: connection test & model listing
# ---------------------------------------------------------------------------


@router.post("/settings/test-connection")
async def test_llm_connection(
    provider: str = Query(default="claude"),
    api_key: str = Query(default=""),
    model: str = Query(default=""),
):
    """Test connectivity to a content LLM provider with a minimal ping call."""
    try:
        result = test_connection(
            provider=provider,
            api_key=api_key,
            model=model or None,
        )
        return {"ok": True, **result}
    except Exception as exc:
        raise HTTPException(status_code=400, detail=str(exc))


@router.post("/settings/list-models")
async def list_llm_models(
    provider: str = Query(default="claude"),
    api_key: str = Query(default=""),
):
    """Fetch available models for a content LLM provider."""
    try:
        models = list_models(provider=provider, api_key=api_key)
        return {"ok": True, "models": models}
    except Exception as exc:
        raise HTTPException(status_code=400, detail=str(exc))


@router.post("/settings/test-vision")
async def test_vision_connection(
    provider: str = Query(default="claude"),
    api_key: str = Query(default=""),
):
    """Test connectivity to a vision LLM provider (same as content test)."""
    try:
        result = test_connection(provider=provider, api_key=api_key)
        return {"ok": True, **result}
    except Exception as exc:
        raise HTTPException(status_code=400, detail=str(exc))


@router.post("/settings/list-vision-models")
async def list_vision_models(
    provider: str = Query(default="claude"),
    api_key: str = Query(default=""),
):
    """Fetch available models for a vision LLM provider."""
    try:
        models = list_models(provider=provider, api_key=api_key)
        return {"ok": True, "models": models}
    except Exception as exc:
        raise HTTPException(status_code=400, detail=str(exc))


@router.post("/settings/test-pexels")
async def test_pexels_connection(
    api_key: str = Query(default=""),
):
    """Test connectivity to Pexels API."""
    if not api_key:
        raise HTTPException(status_code=400, detail="No Pexels API key provided")
    try:
        async with httpx.AsyncClient(timeout=15) as client:
            resp = await client.get(
                "https://api.pexels.com/v1/curated?per_page=1",
                headers={"Authorization": api_key},
            )
            if resp.status_code == 200:
                data = resp.json()
                count = data.get("total_results", 0)
                return {
                    "ok": True,
                    "provider": "pexels",
                    "model": "pexels-api",
                    "provider_name": "Pexels",
                    "message": f"Pexels 连接成功 — {count} 张图片可用",
                }
            elif resp.status_code in (401, 403):
                raise ValueError("Pexels API key 无效 (401/403)")
            else:
                raise ValueError(f"Pexels 返回错误: HTTP {resp.status_code}")
    except httpx.TimeoutException:
        raise ValueError("Pexels 连接超时")
    except ValueError:
        raise
    except Exception as exc:
        raise ValueError(f"Pexels 连接失败: {exc}")


@router.post("/settings/test-pixabay")
async def test_pixabay_connection(
    api_key: str = Query(default=""),
):
    """Test connectivity to Pixabay API."""
    if not api_key:
        raise HTTPException(status_code=400, detail="No Pixabay API key provided")
    try:
        async with httpx.AsyncClient(timeout=15) as client:
            resp = await client.get(
                "https://pixabay.com/api/",
                params={"key": api_key, "q": "test", "per_page": 3},
            )
            if resp.status_code == 200:
                data = resp.json()
                total = data.get("totalHits", 0)
                return {
                    "ok": True,
                    "provider": "pixabay",
                    "model": "pixabay-api",
                    "provider_name": "Pixabay",
                    "message": f"Pixabay 连接成功 — {total} 张图片可用",
                }
            elif resp.status_code == 400:
                raise ValueError("Pixabay API key 无效")
            else:
                raise ValueError(f"Pixabay 返回错误: HTTP {resp.status_code}")
    except httpx.TimeoutException:
        raise ValueError("Pixabay 连接超时")
    except ValueError:
        raise
    except Exception as exc:
        raise ValueError(f"Pixabay 连接失败: {exc}")
