"""Phase 1 Strategist Agent — generates slide outline + 8 design parameters.

Takes normalized Markdown from Phase 0 and calls a content LLM to produce:
  1. A complete slide outline (structured JSON matching the 10-layout-type schema)
  2. Eight design parameters (DesignSpec) that lock the visual direction for Phase 2

The design spec acts as a spec_lock — every page in Phase 2 reads from it to
prevent visual drift across long presentations.
"""

from __future__ import annotations

import json
import logging
import re

from models.presentation import DesignSpec
from services.content_generator import _call_content_llm

logger = logging.getLogger("ppt-platform.strategist")

# ---------------------------------------------------------------------------
# Strategist system prompt
# ---------------------------------------------------------------------------

STRATEGIST_SYSTEM_PROMPT = """\
You are a senior presentation strategist and creative director. Your job is to:
1. Analyze the user's input and design a complete slide outline
2. Define 8 locked visual design parameters that will govern the entire deck

## Output Format

Return a single JSON object with this structure:

{
  "title": "Presentation title",
  "subtitle": "Short subtitle or tagline",
  "author": "",
  "date": "",
  "design_spec": {
    "canvas_ratio": "16:9",
    "page_count": 8,
    "target_audience": "企业高管 / C-level executives",
    "visual_style": "magazine",
    "color_scheme": {
      "primary": "#1A1A2E",
      "secondary": "#E2E8F0",
      "accent": "#3B82F6"
    },
    "icon_library": "lucide",
    "typography_trend": "sans-serif",
    "image_behavior": "ai_smart"
  },
  "slides": [ ... ]
}

## Design Spec Fields (8 parameters)

1. **canvas_ratio**: "16:9" (standard), "4:3" (classic), or "16:10" (premium)
2. **page_count**: integer, 3-30. Cover + ending count as 2.
3. **target_audience**: Who is this for? e.g. "风险投资人", "企业高管", "大学本科生", "技术团队"
4. **visual_style**: "magazine" (editorial, dark navy), "swiss" (minimalist, high contrast), "glassmorphism" (frosted glass, modern), "brutalist" (bold, raw, high impact)
5. **color_scheme**: 60-30-10 rule object with:
   - **primary** (60%): dominant background/heading color — choose a sophisticated dark or muted tone
   - **secondary** (30%): body text, borders, subtle elements — choose a neutral that complements primary
   - **accent** (10%): highlights, CTAs, key data points — choose a vibrant contrasting pop color
6. **icon_library**: "lucide" (modern line icons), "material" (filled/system), or "custom" (geometric shapes)
7. **typography_trend**: "sans-serif" (clean modern), "serif" (traditional elegance), "mono" (technical/data), or "mixed" (sans headings + serif body)
8. **image_behavior**: "ai_smart" (full AI curation pipeline), "gallery_direct" (fast, cost-free, first result), or "no_image" (pure text + geometry)

## Color Scheme Guidelines

Analyze the topic and choose colors that fit the domain:
- **Tech/AI/SaaS**: Deep navy/indigo primary, cool grey secondary, electric blue or cyan accent
- **Finance/Business**: Dark charcoal primary, warm grey secondary, gold or emerald accent
- **Healthcare/Bio**: Clean white or soft blue primary, slate secondary, teal accent
- **Education/Training**: Warm off-white primary, soft brown/grey secondary, orange or green accent
- **Creative/Design**: Near-black primary, off-white secondary, bold magenta or orange accent
- **Nature/Environment**: Deep forest green primary, cream secondary, amber accent
- **Luxury/Premium**: Rich black primary, gold/champagne secondary, deep burgundy accent

## Slide Outline Schema

Each slide follows the same 10-layout-type schema exactly as described.
First slide MUST be "cover". Last slide MUST be "ending".

Layout types:
- "cover": title, subtitle, author, date — full-bleed background image
- "split_text_image": text + side photo, use image_position "left"/"right", provide image_keyword
- "text_only": title + bullets, clean background, no image
- "timeline": chronological milestones with timeline_items [{year, title, text}], max 5-6 items
- "comparison": left vs right with {label, bullets} each, optional comparison_label
- "metric_cards": 3-4 KPI cards with {value, label, trend, trend_up}
- "swot_matrix": 4 quadrants with position (top-left/top-right/bottom-left/bottom-right), label, bullets
- "transition": section divider with section_num, optional full-bleed image
- "multi_column_cards": 2-3 cards with {title, text, image_keyword}
- "free_layout": Dynamic free-track layout — provide "direction" (horizontal/vertical/sidebar_left/sidebar_right/golden_ratio/grid_2x2), optional "weights" [0.4, 0.6], and "regions" array with {{role, content: {{title, bullets}}, image_keyword}}. The geometry engine computes exact pixel positions from weights.
- "ending": thank you + contact info, no image

## Intelligent Routing

- Years/milestones/history/roadmap/phases → prefer "timeline"
- Comparison/VS/before-after/pros-cons/competitor → prefer "comparison"
- KPIs/metrics/numbers/performance/quarterly results → prefer "metric_cards"
- SWOT/quadrant/matrix/2x2/risk assessment → prefer "swot_matrix"
- Products/scenery/tangible concepts → "split_text_image" with image_keyword
- Abstract concepts or data-heavy → "text_only"
- Feature comparisons, team intros, product showcases → "multi_column_cards"
- Content that doesn't fit a fixed template, or when the user requests a unique layout → "free_layout" with custom direction + weights
- Use "transition" sparingly (max 1-2 per deck)
- 3-5 concise bullet points per content slide, max 15 words each
- image_keyword in English for stock photo search

Return ONLY the JSON object. No markdown fences, no other text."""


# ---------------------------------------------------------------------------
# Prompt builder
# ---------------------------------------------------------------------------


def _build_strategist_prompt(
    markdown_content: str,
    n_slides: int,
    tone: str,
    language: str,
    user_style_hint: str = "",
) -> str:
    """Build the user prompt for the strategist LLM call."""
    lang_name = "Chinese" if language.startswith("zh") else "English"

    parts = [
        "## Source Content\n",
        markdown_content,
        "",
        "## Requirements",
        f"- Total slides: {n_slides} (including cover and ending)",
        f"- Tone: {tone}",
        f"- Language: {lang_name}",
    ]
    if user_style_hint:
        parts.append(f"- Preferred style: {user_style_hint}")

    parts.append("")
    parts.append(
        "Analyze the content above, design a complete slide outline, "
        "and define the 8 visual design parameters. "
        f"Write ALL text in {lang_name}."
    )
    return "\n".join(parts)


# ---------------------------------------------------------------------------
# JSON extraction (robust — handles markdown fences and trailing commas)
# ---------------------------------------------------------------------------


def _extract_json(text: str) -> dict:
    """Extract and parse a JSON object from LLM output."""
    # Strip markdown code fences
    text = re.sub(r"```(?:json)?\s*", "", text)
    text = re.sub(r"```\s*$", "", text)

    # Find the outermost { ... }
    match = re.search(r"\{.*\}", text, re.DOTALL)
    if not match:
        raise ValueError(f"No JSON object found in LLM response: {text[:200]}...")

    json_str = match.group(0)

    # Fix trailing commas
    json_str = re.sub(r",\s*([}\]])", r"\1", json_str)

    return json.loads(json_str)


# ---------------------------------------------------------------------------
# Design spec extraction + validation
# ---------------------------------------------------------------------------


def _parse_design_spec(raw: dict) -> DesignSpec:
    """Extract and validate a DesignSpec from the LLM output dict.

    Fills sensible defaults for any missing or invalid fields so the
    pipeline never breaks on a malformed strategist response.
    """
    ds_raw = raw.get("design_spec", {}) or {}

    color_scheme = ds_raw.get("color_scheme", {}) or {}
    validated_colors = {
        "primary": _validate_hex(color_scheme.get("primary", ""), "#1A1A2E"),
        "secondary": _validate_hex(color_scheme.get("secondary", ""), "#E2E8F0"),
        "accent": _validate_hex(color_scheme.get("accent", ""), "#3B82F6"),
    }

    valid_styles = {"magazine", "swiss", "glassmorphism", "brutalist"}
    style = ds_raw.get("visual_style", "magazine")
    if style not in valid_styles:
        style = "magazine"

    valid_ratios = {"16:9", "4:3", "16:10"}
    ratio = ds_raw.get("canvas_ratio", "16:9")
    if ratio not in valid_ratios:
        ratio = "16:9"

    valid_image_behaviors = {"ai_smart", "gallery_direct", "no_image"}
    img_behavior = ds_raw.get("image_behavior", "ai_smart")
    if img_behavior not in valid_image_behaviors:
        img_behavior = "ai_smart"

    return DesignSpec(
        canvas_ratio=ratio,
        page_count=max(1, min(30, int(ds_raw.get("page_count", 6)))),
        target_audience=str(ds_raw.get("target_audience", "通用"))[:200],
        visual_style=style,
        color_scheme=validated_colors,
        icon_library=str(ds_raw.get("icon_library", "lucide"))[:50],
        typography_trend=str(ds_raw.get("typography_trend", "sans-serif"))[:50],
        image_behavior=img_behavior,
    )


def _validate_hex(value: str, fallback: str) -> str:
    """Return a valid hex color or the fallback."""
    if re.match(r"^#[0-9A-Fa-f]{6}$", value):
        return value
    if re.match(r"^#[0-9A-Fa-f]{3}$", value):
        # Expand shorthand: #ABC → #AABBCC
        return f"#{value[1]*2}{value[2]*2}{value[3]*2}"
    return fallback


# ---------------------------------------------------------------------------
# Main strategist entry point
# ---------------------------------------------------------------------------


async def run_strategist(
    markdown_content: str,
    *,
    n_slides: int = 6,
    tone: str = "professional",
    language: str = "zh-CN",
    content_provider: str = "claude",
    content_api_key: str = "",
    content_model: str | None = None,
    user_style_hint: str = "",
) -> tuple[dict, DesignSpec]:
    """Run the Phase 1 strategist: outline JSON + 8 design parameters.

    Args:
        markdown_content: Normalized input from Phase 0.
        n_slides: Target slide count (including cover and ending).
        tone: Presentation tone.
        language: Language code.
        content_provider: LLM provider key.
        content_api_key: API key for the provider.
        content_model: Optional model override.
        user_style_hint: Optional style preference from the user.

    Returns:
        (outline_dict, DesignSpec) — the complete outline and locked design spec.

    Raises:
        ValueError: If the LLM response cannot be parsed.
    """
    user_prompt = _build_strategist_prompt(
        markdown_content, n_slides, tone, language, user_style_hint
    )

    logger.info(f"Strategist: calling {content_provider} (slides={n_slides}, tone={tone})")

    raw_response = await _call_content_llm(
        provider=content_provider,
        api_key=content_api_key,
        user_prompt=user_prompt,
        model=content_model,
    )

    parsed = _extract_json(raw_response)
    design_spec = _parse_design_spec(parsed)
    outline = {
        "title": parsed.get("title", "Presentation"),
        "subtitle": parsed.get("subtitle", ""),
        "author": parsed.get("author", ""),
        "date": parsed.get("date", ""),
        "slides": parsed.get("slides", []),
    }

    slide_count = len(outline["slides"])
    logger.info(
        f"Strategist complete: {slide_count} slides, "
        f"style={design_spec.visual_style}, "
        f"colors={design_spec.color_scheme['primary']}/{design_spec.color_scheme['accent']}"
    )

    return outline, design_spec
