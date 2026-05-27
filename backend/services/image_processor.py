"""Multi-modal image pipeline: Search → CLIP screening → Claude Vision → PPTist layout.

Implements the strict "10→3→1" filtering protocol:
  1. Batch fetch 10 candidates from Pexels / Pixabay
  2. Local CLIP-ViT-B-32 scores and picks top 3
  3. Claude 3.5 Sonnet Vision selects the best 1
  4. PPTist-compliant Cover crop + semi-transparent theme overlay
"""

from __future__ import annotations

import os
import sys
import json
import logging
import asyncio
import hashlib
from io import BytesIO
from pathlib import Path
from dataclasses import dataclass, field
from typing import AsyncGenerator

import requests
from PIL import Image, ImageFilter, ImageDraw

from utils.path_helpers import get_projects_dir, get_ppt_master_scripts

logger = logging.getLogger("ppt-platform.image_processor")

# Ensure ppt-master scripts are importable (to reuse existing providers)
_PPT_MASTER_SCRIPTS = str(get_ppt_master_scripts())
if _PPT_MASTER_SCRIPTS not in sys.path:
    sys.path.insert(0, _PPT_MASTER_SCRIPTS)


# ---------------------------------------------------------------------------
# Data classes
# ---------------------------------------------------------------------------

@dataclass
class ImageCandidate:
    """A single image candidate from a stock provider."""

    provider: str
    download_url: str
    thumbnail_url: str = ""
    title: str = ""
    author: str = ""
    width: int = 0
    height: int = 0
    source_page_url: str = ""
    image_data: bytes | None = field(default=None, repr=False)
    clip_score: float = 0.0


@dataclass
class ProcessedImage:
    """Final result from the image pipeline."""

    candidate: ImageCandidate
    processed_image_bytes: bytes  # Cover-cropped + overlay-applied PNG
    base64_svg_embed: str  # Ready to embed in SVG <image href="data:image/png;base64,..."
    css_overlay: str  # CSS rgba() string for the semi-transparent overlay layer


# ---------------------------------------------------------------------------
# Stage 1: Batch search (10 candidates)
# ---------------------------------------------------------------------------

PEXELS_API = "https://api.pexels.com/v1/search"
PIXABAY_API = "https://pixabay.com/api/"

_SEARCH_TIMEOUT = 15


def _fetch_pexels(keyword: str, api_key: str, count: int = 10) -> list[dict]:
    """Fetch candidates from Pexels. Returns raw photo dicts."""
    if not api_key:
        logger.warning("Pexels API key not set, skipping")
        return []
    try:
        resp = requests.get(
            PEXELS_API,
            params={
                "query": keyword,
                "per_page": min(count, 20),
                "size": "large",
                "orientation": "landscape",
            },
            headers={"Authorization": api_key, "User-Agent": "NextGenPPT/1.0"},
            timeout=_SEARCH_TIMEOUT,
        )
        resp.raise_for_status()
        photos = resp.json().get("photos", [])
        logger.info(f"Pexels returned {len(photos)} results for '{keyword}'")
        return photos
    except Exception as exc:
        logger.warning(f"Pexels search failed: {exc}")
        return []


def _fetch_pixabay(keyword: str, api_key: str, count: int = 10) -> list[dict]:
    """Fetch candidates from Pixabay. Returns raw hit dicts."""
    if not api_key:
        logger.warning("Pixabay API key not set, skipping")
        return []
    try:
        resp = requests.get(
            PIXABAY_API,
            params={
                "key": api_key,
                "q": keyword,
                "per_page": min(count, 20),
                "image_type": "photo",
                "orientation": "horizontal",
                "safesearch": "true",
            },
            timeout=_SEARCH_TIMEOUT,
        )
        resp.raise_for_status()
        hits = resp.json().get("hits", [])
        logger.info(f"Pixabay returned {len(hits)} results for '{keyword}'")
        return hits
    except Exception as exc:
        logger.warning(f"Pixabay search failed: {exc}")
        return []


def _normalize_pexels(photo: dict) -> ImageCandidate:
    """Normalize a Pexels photo dict into an ImageCandidate."""
    src = photo.get("src", {})
    return ImageCandidate(
        provider="pexels",
        download_url=src.get("original") or src.get("large2x") or src.get("large", ""),
        thumbnail_url=src.get("medium") or src.get("small", ""),
        title=photo.get("alt", ""),
        author=photo.get("photographer", ""),
        width=photo.get("width", 0),
        height=photo.get("height", 0),
        source_page_url=photo.get("url", ""),
    )


def _normalize_pixabay(hit: dict) -> ImageCandidate:
    """Normalize a Pixabay hit dict into an ImageCandidate."""
    return ImageCandidate(
        provider="pixabay",
        download_url=hit.get("largeImageURL") or hit.get("webformatURL", ""),
        thumbnail_url=hit.get("webformatURL") or hit.get("previewURL", ""),
        title=hit.get("tags", ""),
        author=hit.get("user", ""),
        width=hit.get("imageWidth", 0),
        height=hit.get("imageHeight", 0),
        source_page_url=hit.get("pageURL", ""),
    )


async def search_images(
    keyword: str,
    pexels_api_key: str = "",
    pixabay_api_key: str = "",
    target_count: int = 10,
) -> list[ImageCandidate]:
    """Fetch up to `target_count` image candidates from stock providers.

    Queries Pexels and Pixabay concurrently, normalizes results, and
    deduplicates by URL. Returns at most `target_count` candidates.
    """
    loop = asyncio.get_running_loop()

    pexels_raw, pixabay_raw = await asyncio.gather(
        loop.run_in_executor(None, _fetch_pexels, keyword, pexels_api_key, target_count),
        loop.run_in_executor(None, _fetch_pixabay, keyword, pixabay_api_key, target_count),
    )

    candidates: list[ImageCandidate] = []
    seen_urls: set[str] = set()

    for photo in pexels_raw:
        c = _normalize_pexels(photo)
        if c.download_url and c.download_url not in seen_urls:
            seen_urls.add(c.download_url)
            candidates.append(c)

    for hit in pixabay_raw:
        c = _normalize_pixabay(hit)
        if c.download_url and c.download_url not in seen_urls:
            seen_urls.add(c.download_url)
            candidates.append(c)

    # Interleave providers for diversity
    pexels_candidates = [c for c in candidates if c.provider == "pexels"]
    pixabay_candidates = [c for c in candidates if c.provider == "pixabay"]
    interleaved: list[ImageCandidate] = []
    max_len = max(len(pexels_candidates), len(pixabay_candidates))
    for i in range(max_len):
        if i < len(pexels_candidates):
            interleaved.append(pexels_candidates[i])
        if i < len(pixabay_candidates):
            interleaved.append(pixabay_candidates[i])

    return interleaved[:target_count]


# ---------------------------------------------------------------------------
# Stage 2: Local CLIP scoring (10 → 3)
# ---------------------------------------------------------------------------

_clip_model = None
_clip_lock = asyncio.Lock()


def _get_clip_model():
    """Lazy-load CLIP-ViT-B-32 model (thread-safe via preload)."""
    global _clip_model
    if _clip_model is None:
        from sentence_transformers import SentenceTransformer

        logger.info("Loading CLIP-ViT-B-32 model (first run, ~600MB download if not cached)...")
        _clip_model = SentenceTransformer("clip-ViT-B-32")
        logger.info("CLIP model loaded successfully")
    return _clip_model


async def preload_clip_model():
    """Preload the CLIP model at application startup."""
    async with _clip_lock:
        await asyncio.to_thread(_get_clip_model)


async def score_images_with_clip(
    keyword: str,
    candidates: list[ImageCandidate],
    top_k: int = 3,
) -> list[ImageCandidate]:
    """Score candidates against the search keyword using local CLIP model.

    Downloads each candidate's thumbnail, embeds both image and text,
    computes cosine similarity, and returns the top_k candidates sorted
    by descending score.
    """
    if not candidates:
        return []

    model = await asyncio.to_thread(_get_clip_model)

    # Download thumbnails
    images_for_clip: list[Image.Image] = []
    valid_indices: list[int] = []

    for i, c in enumerate(candidates):
        # Use pre-loaded image_data if available, otherwise download from URL
        if c.image_data:
            try:
                img = Image.open(BytesIO(c.image_data)).convert("RGB")
                images_for_clip.append(img)
                valid_indices.append(i)
                continue
            except Exception as exc:
                logger.warning(f"Failed to decode cached image for {c.provider}/{c.title}: {exc}")
        thumb_url = c.thumbnail_url or c.download_url
        if not thumb_url:
            continue
        try:
            resp = requests.get(thumb_url, timeout=10)
            resp.raise_for_status()
            img = Image.open(BytesIO(resp.content)).convert("RGB")
            c.image_data = resp.content
            images_for_clip.append(img)
            valid_indices.append(i)
        except Exception as exc:
            logger.warning(f"Failed to download thumbnail for {c.provider}/{c.title}: {exc}")

    if not images_for_clip:
        logger.warning("No thumbnails could be downloaded, returning all candidates unsorted")
        return candidates[:top_k]

    logger.info(f"Scoring {len(images_for_clip)} images with CLIP for keyword '{keyword}'")

    # Compute text and image embeddings, then cosine similarity
    def _compute_scores():
        import torch

        text_emb = model.encode([keyword], convert_to_tensor=True)
        img_embs = model.encode(images_for_clip, convert_to_tensor=True)

        # Cosine similarity: dot product of normalized vectors
        text_emb = text_emb / text_emb.norm(dim=-1, keepdim=True)
        img_embs = img_embs / img_embs.norm(dim=-1, keepdim=True)
        scores = (text_emb @ img_embs.T).squeeze(0)
        return scores.cpu().tolist()

    scores = await asyncio.to_thread(_compute_scores)

    for idx, pos in enumerate(valid_indices):
        candidates[pos].clip_score = float(scores[idx])

    scored = sorted(candidates, key=lambda c: c.clip_score, reverse=True)
    top = scored[:top_k]

    logger.info(
        f"CLIP top {top_k}: "
        + " | ".join(f"#{i+1} {c.provider} score={c.clip_score:.4f}" for i, c in enumerate(top))
    )
    return top


# ---------------------------------------------------------------------------
# Stage 3: Multi-provider Vision final selection (3 → 1)
# ---------------------------------------------------------------------------

VISION_SYSTEM_PROMPT = """\
You are an image selection expert for professional presentation design.

From the three images provided, select the single best image to use as a
slide background for a business/professional presentation.

Evaluation criteria (in order of importance):
1. Visual clarity — no distracting clutter, sharp focus
2. Text-safe zones — sufficient negative space or smooth areas for white text overlay
3. Modern aesthetic — clean, contemporary feel suitable for a professional deck
4. Color compatibility — colors that work well with a dark semi-transparent overlay

You MUST respond with ONLY the image number (1, 2, or 3). No other text.
Example response: 2"""

# Multi-provider Vision API configuration
# OpenAI-compatible providers can share the same code path via custom base_url.
VISION_PROVIDERS: dict[str, dict] = {
    "claude": {
        "name": "Claude (Anthropic)",
        "env_key": "ANTHROPIC_API_KEY",
        "model": "claude-sonnet-4-6",
        "protocol": "anthropic",  # Uses Anthropic SDK
    },
    "openai": {
        "name": "GPT-4V (OpenAI)",
        "env_key": "OPENAI_API_KEY",
        "model": "gpt-4o",
        "protocol": "openai",  # Uses OpenAI SDK
    },
    "qwen": {
        "name": "通义千问 VL (阿里)",
        "env_key": "DASHSCOPE_API_KEY",
        "model": "qwen-vl-max",
        "protocol": "openai-compat",
        "base_url": "https://dashscope.aliyuncs.com/compatible-mode/v1",
    },
    "zhipu": {
        "name": "GLM-4V (智谱)",
        "env_key": "ZHIPU_API_KEY",
        "model": "glm-4v",
        "protocol": "openai-compat",
        "base_url": "https://open.bigmodel.cn/api/paas/v4",
    },
    "deepseek": {
        "name": "DeepSeek",
        "env_key": "DEEPSEEK_API_KEY",
        "model": "deepseek-chat",
        "protocol": "openai-compat",
        "base_url": "https://api.deepseek.com",
    },
}


def _build_vision_content(keyword: str, top3: list[ImageCandidate]) -> list[dict]:
    """Build the multi-modal content array (text + 3 base64 images)."""
    import base64

    content: list[dict] = [
        {
            "type": "text",
            "text": f'Keyword: "{keyword}"\n\nPlease select the best image for a professional presentation background from these three options.',
        }
    ]

    for i, c in enumerate(top3):
        img_data = c.image_data
        if not img_data and c.thumbnail_url:
            try:
                resp = requests.get(c.thumbnail_url, timeout=10)
                resp.raise_for_status()
                img_data = resp.content
            except Exception:
                pass

        if img_data:
            b64 = base64.b64encode(img_data).decode("ascii")
            content.append(
                {
                    "type": "image_url",
                    "image_url": {"url": f"data:image/jpeg;base64,{b64}"},
                }
            )
        elif c.download_url:
            content.append(
                {
                    "type": "image_url",
                    "image_url": {"url": c.download_url},
                }
            )

    return content


def _parse_vision_response(text: str, top3: list[ImageCandidate], provider: str) -> ImageCandidate:
    """Parse the LLM response and return the winning candidate."""
    import re

    match = re.search(r"[123]", text)
    if match:
        idx = int(match.group()) - 1
        winner = top3[idx]
        logger.info(
            f"{provider} selected #{idx + 1}: {winner.provider} "
            f"(CLIP score={winner.clip_score:.4f}, title={winner.title[:60]})"
        )
        return winner

    logger.warning(f"Could not parse {provider} response: '{text}', using CLIP #1")
    return top3[0]


async def _vision_anthropic(
    api_key: str,
    model: str,
    content: list[dict],
) -> str:
    """Call Anthropic Claude Vision API."""
    import anthropic

    # Anthropic uses a different image format — convert content
    anthropic_content: list[dict] = []
    for item in content:
        if item["type"] == "text":
            anthropic_content.append(item)
        elif item["type"] == "image_url":
            url = item["image_url"]["url"]
            if url.startswith("data:image/jpeg;base64,"):
                b64 = url[len("data:image/jpeg;base64,"):]
                anthropic_content.append(
                    {
                        "type": "image",
                        "source": {"type": "base64", "media_type": "image/jpeg", "data": b64},
                    }
                )
            else:
                anthropic_content.append(
                    {"type": "image", "source": {"type": "url", "url": url}}
                )

    client = anthropic.AsyncAnthropic(api_key=api_key, max_retries=0)
    response = await client.messages.create(
        model=model,
        max_tokens=10,
        system=VISION_SYSTEM_PROMPT,
        messages=[{"role": "user", "content": anthropic_content}],
    )
    return response.content[0].text.strip()


async def _vision_openai(
    api_key: str,
    model: str,
    content: list[dict],
    base_url: str | None = None,
) -> str:
    """Call OpenAI or OpenAI-compatible Vision API (GPT-4V, Qwen, Zhipu, DeepSeek)."""
    from openai import AsyncOpenAI

    client_kwargs: dict = {"api_key": api_key}
    if base_url:
        client_kwargs["base_url"] = base_url

    client = AsyncOpenAI(**client_kwargs)
    response = await client.chat.completions.create(
        model=model,
        max_tokens=10,
        messages=[
            {"role": "system", "content": VISION_SYSTEM_PROMPT},
            {"role": "user", "content": content},
        ],
    )
    return response.choices[0].message.content or ""


async def vision_select(
    keyword: str,
    top3: list[ImageCandidate],
    provider: str = "claude",
    api_key: str = "",
) -> ImageCandidate:
    """Send the top 3 candidates to a Vision LLM for final selection.

    Supports multiple providers:
    - claude: Anthropic Claude (Sonnet 4.6)
    - openai: OpenAI GPT-4V
    - qwen: Alibaba Tongyi Qwen-VL (DashScope)
    - zhipu: Zhipu GLM-4V (BigModel)
    - deepseek: DeepSeek

    Falls back gracefully if no API key is provided.
    """
    if len(top3) == 0:
        raise ValueError("No candidates to select from")
    if len(top3) == 1:
        logger.info("Only 1 candidate, skipping Vision selection")
        return top3[0]

    cfg = VISION_PROVIDERS.get(provider)
    if not cfg:
        logger.warning(f"Unknown vision provider '{provider}', using CLIP #1")
        return top3[0]

    key = api_key or os.environ.get(cfg["env_key"], "")
    if not key:
        logger.warning(f"No API key for {cfg['name']} ({cfg['env_key']}), using CLIP #1")
        return top3[0]

    content = _build_vision_content(keyword, top3)
    model = cfg["model"]
    protocol = cfg["protocol"]

    logger.info(f"Sending {len(top3)} images to {cfg['name']} ({model}) for final selection...")

    # Exponential backoff retry
    max_retries = 4
    base_delay = 2.0

    for attempt in range(max_retries):
        try:
            if protocol == "anthropic":
                text = await _vision_anthropic(key, model, content)
            elif protocol == "openai":
                text = await _vision_openai(key, model, content)
            elif protocol == "openai-compat":
                text = await _vision_openai(key, model, content, base_url=cfg.get("base_url"))
            else:
                logger.warning(f"Unknown protocol '{protocol}' for {provider}")
                return top3[0]

            return _parse_vision_response(text, top3, cfg["name"])

        except Exception as exc:
            is_rate_limit = "429" in str(exc) or "rate" in str(exc).lower()
            if is_rate_limit and attempt < max_retries - 1:
                delay = base_delay * (2**attempt)
                logger.warning(
                    f"{cfg['name']} rate limited (429), retrying in {delay:.1f}s "
                    f"(attempt {attempt + 1}/{max_retries})..."
                )
                await asyncio.sleep(delay)
                continue
            logger.warning(f"{cfg['name']} Vision call failed: {exc}, using CLIP #1")
            return top3[0]

    return top3[0]


# ---------------------------------------------------------------------------
# Stage 4: PPTist-compliant layout (Cover crop + overlay)
# ---------------------------------------------------------------------------

# Standard 16:9 slide aspect ratio
SLIDE_WIDTH = 1280
SLIDE_HEIGHT = 720
SLIDE_RATIO = SLIDE_WIDTH / SLIDE_HEIGHT  # 16:9 = ~1.778


def apply_pptist_layout(
    candidate: ImageCandidate,
    theme_color: str = "#0f0f23",
    overlay_opacity: float = 0.40,
) -> ProcessedImage:
    """Apply PPTist-compliant image layout processing.

    Two mandatory steps per the DEVELOPMENT_PLAN guardrails:
    1. **Cover mode crop**: Center-crop the source image to exactly 16:9
       (1280×720) without any stretching or distortion.
    2. **Semi-transparent overlay**: Generate a CSS rgba() string for a
       theme-colored overlay at the specified opacity, to be rendered as
       an SVG <rect> on top of the image layer, ensuring white text remains
       highly readable.

    Returns a ProcessedImage with both the processed PNG bytes and the
    ready-to-embed SVG data URI.
    """
    # --- Step 1: Load and Cover-crop to 16:9 ---
    if candidate.image_data:
        img = Image.open(BytesIO(candidate.image_data)).convert("RGB")
    else:
        try:
            resp = requests.get(candidate.download_url or candidate.thumbnail_url, timeout=15)
            resp.raise_for_status()
            img = Image.open(BytesIO(resp.content)).convert("RGB")
        except Exception as exc:
            raise RuntimeError(f"Failed to download image for processing: {exc}") from exc

    orig_w, orig_h = img.size
    logger.info(f"Original image: {orig_w}x{orig_h}, applying Cover crop to {SLIDE_WIDTH}x{SLIDE_HEIGHT}")

    cropped = _cover_crop(img, SLIDE_WIDTH, SLIDE_HEIGHT)
    cropped = cropped.resize((SLIDE_WIDTH, SLIDE_HEIGHT), Image.LANCZOS)

    # --- Step 2: Generate CSS overlay string ---
    # Parse theme_color hex to RGB
    hex_color = theme_color.lstrip("#")
    r, g, b = int(hex_color[0:2], 16), int(hex_color[2:4], 16), int(hex_color[4:6], 16)
    css_overlay = f"rgba({r}, {g}, {b}, {overlay_opacity})"

    # Also apply the overlay directly to the image for thumbnail/preview use
    overlay_layer = Image.new("RGBA", cropped.size, (r, g, b, int(overlay_opacity * 255)))
    composited = Image.new("RGBA", cropped.size)
    composited.paste(cropped.convert("RGBA"), (0, 0))
    composited.paste(overlay_layer, (0, 0), overlay_layer)

    # --- Step 3: PNG encode ---
    output_buf = BytesIO()
    composited.save(output_buf, format="PNG", optimize=True)
    output_buf.seek(0)
    png_bytes = output_buf.getvalue()

    # --- Step 4: Base64 SVG embed ---
    import base64

    b64 = base64.b64encode(png_bytes).decode("ascii")
    base64_svg_embed = f"data:image/png;base64,{b64}"

    logger.info(
        f"PPTist layout applied: Cover crop {orig_w}x{orig_h} → {SLIDE_WIDTH}x{SLIDE_HEIGHT}, "
        f"overlay={css_overlay}, PNG size={len(png_bytes) // 1024}KB"
    )

    return ProcessedImage(
        candidate=candidate,
        processed_image_bytes=png_bytes,
        base64_svg_embed=base64_svg_embed,
        css_overlay=css_overlay,
    )


def apply_inline_layout(
    candidate: ImageCandidate,
    target_width: int,
    target_height: int,
) -> str:
    """Process an image for inline/local placement within a slide (NOT full-bleed).

    Center-crops the source image to match the target region's aspect ratio,
    then resizes to exact target dimensions. Returns a base64 PNG data URI
    ready for SVG <image href="..."> embedding.

    Critically, NO semi-transparent overlay is applied — inline content images
    must remain bright and clear for professional presentation layouts.
    """
    import base64

    # Load image
    if candidate.image_data:
        img = Image.open(BytesIO(candidate.image_data)).convert("RGB")
    else:
        try:
            resp = requests.get(candidate.download_url or candidate.thumbnail_url, timeout=15)
            resp.raise_for_status()
            img = Image.open(BytesIO(resp.content)).convert("RGB")
        except Exception as exc:
            raise RuntimeError(f"Failed to download image for inline processing: {exc}") from exc

    orig_w, orig_h = img.size
    logger.info(
        f"Inline layout: {orig_w}x{orig_h} → Cover crop → {target_width}x{target_height}"
    )

    # Center-crop to match target aspect ratio, then resize
    cropped = _cover_crop(img, target_width, target_height)
    resized = cropped.resize((target_width, target_height), Image.LANCZOS)

    # Encode as PNG — no overlay
    output_buf = BytesIO()
    resized.save(output_buf, format="PNG", optimize=True)
    output_buf.seek(0)

    b64 = base64.b64encode(output_buf.getvalue()).decode("ascii")
    data_uri = f"data:image/png;base64,{b64}"

    logger.info(f"Inline image ready: {target_width}x{target_height}, {len(output_buf.getvalue()) // 1024}KB")
    return data_uri


def _cover_crop(img: Image.Image, target_w: int, target_h: int) -> Image.Image:
    """Center-crop an image to match the target aspect ratio (Cover mode).

    This is the CSS `object-fit: cover` equivalent:
    - If the image is too wide, crop the left/right edges
    - If the image is too tall, crop the top/bottom edges
    - The crop is always centered (50% anchor point)
    """
    img_ratio = img.width / img.height
    target_ratio = target_w / target_h

    if abs(img_ratio - target_ratio) < 0.01:
        return img.copy()

    if img_ratio > target_ratio:
        # Image is wider than 16:9 → crop left and right
        new_width = int(img.height * target_ratio)
        offset_x = (img.width - new_width) // 2
        return img.crop((offset_x, 0, offset_x + new_width, img.height))
    else:
        # Image is taller than 16:9 → crop top and bottom
        new_height = int(img.width / target_ratio)
        offset_y = (img.height - new_height) // 2
        return img.crop((0, offset_y, img.width, offset_y + new_height))


# ---------------------------------------------------------------------------
# Full pipeline orchestrator (AsyncGenerator for SSE streaming)
# ---------------------------------------------------------------------------


async def run_image_pipeline(
    keyword: str,
    pexels_api_key: str = "",
    pixabay_api_key: str = "",
    vision_provider: str = "claude",
    vision_api_key: str = "",
    theme_color: str = "#0f0f23",
    overlay_opacity: float = 0.40,
) -> AsyncGenerator[str, None]:
    """Run the complete 10→3→1 image pipeline, yielding SSE status events.

    Args:
        keyword: Search keyword for the background image.
        pexels_api_key: Pexels API key.
        pixabay_api_key: Pixabay API key.
        vision_provider: One of claude, openai, qwen, zhipu, deepseek.
        vision_api_key: API key for the selected vision provider.
        theme_color: Hex color for the semi-transparent overlay.
        overlay_opacity: Opacity of the overlay (0.0-1.0).

    Yields SSE event strings for each stage.
    """
    from models.sse import SSEStatusResponse, SSELogChunk, SSEErrorResponse, SSECompleteResponse

    # Stage 1: Search
    yield SSELogChunk(message=f"Stage 1/4: Searching images for '{keyword}'...").to_string()
    yield SSEStatusResponse(status=f"Fetching up to 10 images from Pexels + Pixabay...").to_string()

    candidates = await search_images(
        keyword=keyword,
        pexels_api_key=pexels_api_key,
        pixabay_api_key=pixabay_api_key,
        target_count=10,
    )

    if not candidates:
        yield SSEErrorResponse(detail=f"No images found for keyword: {keyword}").to_string()
        return

    yield SSELogChunk(
        message=f"Found {len(candidates)} candidates: "
        + ", ".join(f"{c.provider}({c.width}x{c.height})" for c in candidates[:5])
        + ("..." if len(candidates) > 5 else "")
    ).to_string()

    # Stage 2: CLIP screening
    yield SSELogChunk(message=f"Stage 2/4: Scoring {len(candidates)} images with local CLIP...").to_string()
    yield SSEStatusResponse(status="Running CLIP-ViT-B-32 similarity scoring...").to_string()

    top3 = await score_images_with_clip(keyword, candidates, top_k=3)

    yield SSELogChunk(
        message=f"CLIP top 3: " + " | ".join(f"#{i+1} {c.provider} {c.clip_score:.4f}" for i, c in enumerate(top3))
    ).to_string()

    # Stage 3: Multi-provider Vision
    cfg = VISION_PROVIDERS.get(vision_provider, VISION_PROVIDERS["claude"])
    yield SSELogChunk(message=f"Stage 3/4: {cfg['name']} selecting best from top 3...").to_string()
    yield SSEStatusResponse(status=f"{cfg['name']} analyzing top 3...").to_string()

    winner = await vision_select(keyword, top3, provider=vision_provider, api_key=vision_api_key)

    yield SSELogChunk(
        message=f"Winner: {winner.provider} | {winner.title[:80]} | CLIP={winner.clip_score:.4f}"
    ).to_string()

    # Stage 4: PPTist layout
    yield SSELogChunk(message="Stage 4/4: Applying PPTist Cover crop + overlay...").to_string()
    yield SSEStatusResponse(status="Processing image layout (16:9 Cover + theme overlay)...").to_string()

    try:
        processed = await asyncio.to_thread(
            apply_pptist_layout,
            winner,
            theme_color=theme_color,
            overlay_opacity=overlay_opacity,
        )
    except Exception as exc:
        yield SSEErrorResponse(detail=f"Layout processing failed: {exc}").to_string()
        return

    yield SSELogChunk(message=f"Layout ready: {SLIDE_WIDTH}x{SLIDE_HEIGHT} Cover crop, overlay={processed.css_overlay}").to_string()

    # Yield final complete event with image data
    import json as _json
    yield SSECompleteResponse(
        pptx_url=None,
        slide_count=0,
    ).to_string()
    # Also yield a custom event with the actual image processing result
    from models.sse import SSEResponse
    yield SSEResponse(
        event="image_ready",
        data=_json.dumps(
            {
                "keyword": keyword,
                "provider": winner.provider,
                "title": winner.title,
                "author": winner.author,
                "source_url": winner.source_page_url,
                "download_url": winner.download_url,
                "clip_score": winner.clip_score,
                "base64_svg_embed": processed.base64_svg_embed,
                "css_overlay": processed.css_overlay,
                "width": SLIDE_WIDTH,
                "height": SLIDE_HEIGHT,
            },
            ensure_ascii=False,
        ),
    ).to_string()
