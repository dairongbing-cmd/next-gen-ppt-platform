"""Presentation SSE streaming endpoint.

Implements the /api/v1/presentations/stream endpoint that wraps
ppt-master's SVG-to-PPTX compilation pipeline behind a Server-Sent Events stream.
"""

from pathlib import Path

import httpx

from fastapi import APIRouter, HTTPException, Query
from fastapi.responses import StreamingResponse, FileResponse
from starlette.background import BackgroundTask

from models.presentation import GeneratePresentationRequest
from models.sse import SSEStatusResponse, SSEErrorResponse
from services.ppt_pipeline import run_svg_to_pptx_stream
from services.content_generator import generate_slide_content, test_connection, list_models
from services.image_processor import run_image_pipeline, preload_clip_model
from utils.path_helpers import get_exports_dir

router = APIRouter(prefix="/api/v1/presentations", tags=["presentations"])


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

    # Clean up temp project after download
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
