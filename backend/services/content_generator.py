"""AI content generation service — LLM-powered slide outline + SVG rendering.

Replaces the demo-project-copy approach with real AI-generated content.
Supports multiple LLM providers via the same multi-provider pattern as the Vision pipeline.

Flow:
  1. Call LLM → structured JSON outline (slide titles, types, body text)
  2. Render each slide → SVG using svg_templates
  3. Write SVG files + metadata to a project directory
  4. Feed to ppt-master's pptx_builder for native .pptx compilation
"""

from __future__ import annotations

import asyncio
import json
import logging
import re
import os
import uuid
from datetime import datetime
from pathlib import Path
from typing import AsyncGenerator

from services.svg_templates import render_slide
from utils.path_helpers import get_projects_dir

logger = logging.getLogger("ppt-platform.content_generator")

# ---------------------------------------------------------------------------
# Content LLM provider configuration
# ---------------------------------------------------------------------------

CONTENT_LLM_PROVIDERS: dict[str, dict] = {
    "claude": {
        "name": "Claude (Anthropic)",
        "env_key": "ANTHROPIC_API_KEY",
        "model": "claude-sonnet-4-6",
        "protocol": "anthropic",
    },
    "openai": {
        "name": "GPT-4o (OpenAI)",
        "env_key": "OPENAI_API_KEY",
        "model": "gpt-4o",
        "protocol": "openai",
    },
    "deepseek": {
        "name": "DeepSeek",
        "env_key": "DEEPSEEK_API_KEY",
        "model": "deepseek-chat",
        "protocol": "openai-compat",
        "base_url": "https://api.deepseek.com",
    },
    "qwen": {
        "name": "通义千问 (阿里)",
        "env_key": "DASHSCOPE_API_KEY",
        "model": "qwen-max",
        "protocol": "openai-compat",
        "base_url": "https://dashscope.aliyuncs.com/compatible-mode/v1",
    },
    "zhipu": {
        "name": "GLM-4 (智谱)",
        "env_key": "ZHIPU_API_KEY",
        "model": "glm-4",
        "protocol": "openai-compat",
        "base_url": "https://open.bigmodel.cn/api/paas/v4",
    },
}

# System prompt for content generation
OUTLINE_SYSTEM_PROMPT = """\
You are a professional presentation designer. Create a structured slide outline based on the user's topic.

Output MUST be a valid JSON object with this exact structure:
{
  "title": "Presentation title",
  "subtitle": "Short subtitle or tagline",
  "author": "",
  "date": "",
  "slides": [
    {
      "type": "cover",
      "title": "Main Title",
      "subtitle": "Subtitle line",
      "author": "Presenter Name",
      "date": "2026"
    },
    {
      "type": "content",
      "title": "Slide title",
      "bullets": ["Point 1", "Point 2", "Point 3"]
    },
    {
      "type": "divider",
      "title": "Section Name",
      "section_num": 1
    },
    {
      "type": "ending",
      "title": "Thank You",
      "subtitle": "Q&A",
      "contact": "email@example.com"
    }
  ]
}

Slide types: "cover", "content", "divider", "ending"

Rules:
- First slide MUST be type "cover"
- Last slide MUST be type "ending"
- Use "content" for regular content slides (3-5 bullets each)
- Use "divider" sparingly between major sections
- Write ALL text in the language specified by the user
- Each content slide should have 3-5 concise bullet points (not full sentences)
- Keep bullet points short — max 15 words each
- Include the presentation title, subtitle, author, and date in the cover slide

Return ONLY the JSON object. No other text."""


def _build_outline_prompt(prompt: str, n_slides: int, tone: str, language: str) -> str:
    """Build the user prompt for outline generation."""
    lang_name = "Chinese" if language.startswith("zh") else "English"
    return (
        f'Topic: "{prompt}"\n'
        f"Number of slides: {n_slides} (including cover and ending)\n"
        f"Tone: {tone}\n"
        f"Language: {lang_name}\n\n"
        f"Generate a complete slide outline in {lang_name}."
    )


# ---------------------------------------------------------------------------
# LLM call helpers (reuse pattern from image_processor)
# ---------------------------------------------------------------------------


async def _call_anthropic(api_key: str, model: str, user_prompt: str) -> str:
    """Call Anthropic Claude for content generation."""
    import anthropic

    client = anthropic.AsyncAnthropic(api_key=api_key, max_retries=2)
    response = await client.messages.create(
        model=model,
        max_tokens=4096,
        system=OUTLINE_SYSTEM_PROMPT,
        messages=[{"role": "user", "content": user_prompt}],
    )
    return response.content[0].text.strip()


async def _call_openai(api_key: str, model: str, user_prompt: str, base_url: str | None = None) -> str:
    """Call OpenAI or OpenAI-compatible API."""
    from openai import AsyncOpenAI

    client_kwargs: dict = {"api_key": api_key}
    if base_url:
        client_kwargs["base_url"] = base_url

    client = AsyncOpenAI(**client_kwargs)
    response = await client.chat.completions.create(
        model=model,
        max_tokens=4096,
        messages=[
            {"role": "system", "content": OUTLINE_SYSTEM_PROMPT},
            {"role": "user", "content": user_prompt},
        ],
    )
    return response.choices[0].message.content or ""


async def _call_content_llm(
    provider: str, api_key: str, user_prompt: str, model: str | None = None
) -> str:
    """Dispatch content generation to the appropriate LLM provider."""
    cfg = CONTENT_LLM_PROVIDERS.get(provider)
    if not cfg:
        raise ValueError(f"Unknown content LLM provider: {provider}")

    key = api_key or os.environ.get(cfg["env_key"], "")
    if not key:
        raise ValueError(f"No API key for {cfg['name']} ({cfg['env_key']})")

    model = model or cfg["model"]
    protocol = cfg["protocol"]

    logger.info(f"Calling {cfg['name']} ({model}) for content generation...")

    if protocol == "anthropic":
        return await _call_anthropic(key, model, user_prompt)
    elif protocol == "openai":
        return await _call_openai(key, model, user_prompt)
    elif protocol == "openai-compat":
        return await _call_openai(key, model, user_prompt, base_url=cfg.get("base_url"))
    else:
        raise ValueError(f"Unknown protocol: {protocol}")


# ---------------------------------------------------------------------------
# JSON extraction (robust parsing of LLM output)
# ---------------------------------------------------------------------------


def _extract_json(text: str) -> dict:
    """Extract JSON from LLM output, handling markdown code blocks and trailing commas."""
    # Remove markdown code fences
    text = re.sub(r"```(?:json)?\s*", "", text)
    text = re.sub(r"```\s*$", "", text)

    # Find the outermost { ... }
    match = re.search(r"\{.*\}", text, re.DOTALL)
    if not match:
        raise ValueError(f"No JSON object found in LLM response: {text[:200]}...")

    json_str = match.group(0)

    # Fix trailing commas (common LLM mistake)
    json_str = re.sub(r",\s*([}\]])", r"\1", json_str)

    return json.loads(json_str)


# ---------------------------------------------------------------------------
# Main content generation orchestrator
# ---------------------------------------------------------------------------


async def generate_slide_content(
    prompt: str,
    n_slides: int = 8,
    style: str = "magazine",
    tone: str = "professional",
    language: str = "zh-CN",
    content_provider: str = "claude",
    content_api_key: str = "",
    content_model: str | None = None,
    _result: list[Path] | None = None,
) -> AsyncGenerator[str, None]:
    """Generate slide content via LLM, render SVGs, write project directory.

    Yields SSE event strings. Writes the project directory Path into _result[0]
    before the final yield (since Python async generators cannot use return value).
    """
    from models.sse import SSEStatusResponse, SSELogChunk, SSEErrorResponse, SSEResponse

    yield SSELogChunk(
        message=f"Content generation starting: provider={content_provider}, slides={n_slides}"
    ).to_string()
    yield SSEStatusResponse(status=f"Calling {content_provider} to generate slide outline...").to_string()

    # Step 1: Generate outline via LLM
    try:
        user_prompt = _build_outline_prompt(prompt, n_slides, tone, language)
        raw_response = await _call_content_llm(content_provider, content_api_key, user_prompt, model=content_model)
        outline = _extract_json(raw_response)
    except Exception as exc:
        yield SSEErrorResponse(detail=f"Content generation failed: {exc}").to_string()
        return

    title = outline.get("title", prompt)
    slides = outline.get("slides", [])
    author = outline.get("author", "")
    date_str = outline.get("date", datetime.now().strftime("%Y-%m-%d"))

    yield SSELogChunk(message=f"Outline generated: {len(slides)} slides, title='{title}'").to_string()

    # Step 2: Create project directory
    project_id = uuid.uuid4().hex[:12]
    project_dir = get_projects_dir() / f"gen_{project_id}"
    svg_dir = project_dir / "svg_final"
    svg_dir.mkdir(parents=True, exist_ok=True)

    yield SSELogChunk(message=f"Project directory: {project_dir.name}").to_string()

    # Step 3: Render each slide to SVG
    for i, slide_data in enumerate(slides):
        slide_num = i + 1
        slide_type = slide_data.get("type", "content")
        slide_title = slide_data.get("title", f"Slide {slide_num}")

        # Inject global metadata into cover
        if slide_type == "cover":
            slide_data.setdefault("author", author)
            slide_data.setdefault("date", date_str)
            if "subtitle" not in slide_data:
                slide_data["subtitle"] = outline.get("subtitle", "")

        yield SSEStatusResponse(status=f"Rendering slide {slide_num}/{len(slides)}: {slide_title}").to_string()

        # Render SVG from template
        svg_content = render_slide(
            template_type=slide_type,
            data=slide_data,
            style=style,
            slide_num=slide_num,
            total=len(slides),
        )

        # Write SVG file
        filename = f"{slide_num:02d}_{slide_type}.svg"
        svg_path = svg_dir / filename
        await asyncio.to_thread(svg_path.write_text, svg_content, encoding="utf-8")

        yield SSELogChunk(message=f"  [{slide_num}/{len(slides)}] {filename} — {slide_type}").to_string()

    # Step 4: Write design_spec.md for ppt-master compatibility
    spec_path = project_dir / "design_spec.md"
    spec_content = f"# {title}\n\n- Style: {style}\n- Tone: {tone}\n- Language: {language}\n- Generated: {datetime.now().isoformat()}\n"
    await asyncio.to_thread(spec_path.write_text, spec_content, encoding="utf-8")

    yield SSEStatusResponse(status=f"Content generation complete: {len(slides)} slides ready").to_string()

    if _result is not None:
        _result.append(project_dir)


# ---------------------------------------------------------------------------
# Connection test and model listing (used by settings endpoints)
# ---------------------------------------------------------------------------


def test_connection(provider: str, api_key: str, model: str | None = None) -> dict:
    """Test connectivity to a content LLM provider with a minimal ping call.

    Returns dict with provider, model (resolved), and success message.
    Raises ValueError on auth/network failure.
    """
    cfg = CONTENT_LLM_PROVIDERS.get(provider)
    if not cfg:
        raise ValueError(f"Unknown provider: {provider}")

    key = api_key or os.environ.get(cfg["env_key"], "")
    if not key:
        raise ValueError(f"No API key for {cfg['name']} ({cfg['env_key']})")

    resolved_model = model or cfg["model"]
    protocol = cfg["protocol"]

    if protocol == "anthropic":
        import anthropic

        client = anthropic.Anthropic(api_key=key, max_retries=1)
        response = client.messages.create(
            model=resolved_model,
            max_tokens=10,
            messages=[{"role": "user", "content": "ping"}],
        )
        _ = response.content[0].text

    elif protocol in ("openai", "openai-compat"):
        from openai import OpenAI

        client_kwargs: dict = {"api_key": key}
        if cfg.get("base_url"):
            client_kwargs["base_url"] = cfg["base_url"]
        client = OpenAI(**client_kwargs, max_retries=1)
        response = client.chat.completions.create(
            model=resolved_model,
            max_tokens=10,
            messages=[{"role": "user", "content": "ping"}],
        )
        _ = response.choices[0].message.content

    else:
        raise ValueError(f"Unknown protocol: {protocol}")

    return {
        "provider": provider,
        "model": resolved_model,
        "provider_name": cfg["name"],
        "message": f"连接成功 — {resolved_model}",
    }


def list_models(provider: str, api_key: str) -> list[dict]:
    """Fetch available models from the provider.

    Returns list of {id, name} dicts. Anthropic returns a hardcoded list
    since it does not expose a model listing API.
    """
    cfg = CONTENT_LLM_PROVIDERS.get(provider)
    if not cfg:
        raise ValueError(f"Unknown provider: {provider}")

    key = api_key or os.environ.get(cfg["env_key"], "")
    if not key:
        raise ValueError(f"No API key for {cfg['name']} ({cfg['env_key']})")

    protocol = cfg["protocol"]

    if protocol == "anthropic":
        return [
            {"id": "claude-sonnet-4-6", "name": "Claude Sonnet 4.6"},
            {"id": "claude-opus-4-7", "name": "Claude Opus 4.7"},
            {"id": "claude-haiku-4-5", "name": "Claude Haiku 4.5"},
        ]

    # OpenAI-compatible: GET /v1/models
    from openai import OpenAI

    base = cfg.get("base_url", "https://api.openai.com/v1")
    client = OpenAI(api_key=key, base_url=base, max_retries=1)
    resp = client.models.list()
    models = []
    for m in resp.data:
        models.append({"id": m.id, "name": m.id})
    # Sort: chat-capable models first
    chat_keywords = ["gpt", "claude", "deepseek", "qwen", "glm", "chat", "gemini"]
    models.sort(key=lambda m: (0 if any(k in m["id"].lower() for k in chat_keywords) else 1, m["id"]))
    return models
