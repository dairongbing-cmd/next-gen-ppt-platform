"""SVG slide templates — professional layouts at 1280×720.

All templates output clean SVG with only standard elements (rect, text, image, path)
that ppt-master's drawingml_converter can translate to native PowerPoint shapes.

Template types:
  - cover:    Title slide with large heading + subtitle
  - content:  Title bar + bullet point list
  - divider:  Section break with big number
  - ending:   Conclusion / thank-you slide
"""

from __future__ import annotations

import html
from textwrap import dedent

W = 1280
H = 720

# Color palettes by style
PALETTES = {
    "magazine": {
        "bg": "#FFFFFF",
        "accent": "#1A1A2E",
        "text": "#1A1A2E",
        "muted": "#666666",
        "bar": "#E63946",
        "light": "#F5F5F5",
    },
    "swiss": {
        "bg": "#FAFAFA",
        "accent": "#000000",
        "text": "#111111",
        "muted": "#777777",
        "bar": "#0055FF",
        "light": "#EEEEEE",
    },
    "glassmorphism": {
        "bg": "#0F0F23",
        "accent": "#FFFFFF",
        "text": "#FFFFFF",
        "muted": "#AAAACC",
        "bar": "#6C63FF",
        "light": "#1a1a35",
    },
    "brutalist": {
        "bg": "#FFDD00",
        "accent": "#000000",
        "text": "#000000",
        "muted": "#333333",
        "bar": "#FF0055",
        "light": "#FFFFAA",
    },
}


def _pal(style: str) -> dict:
    return PALETTES.get(style, PALETTES["magazine"])


# Default overlay colors per style (rgba for semi-transparent overlay on background images)
STYLE_OVERLAYS = {
    "magazine": "rgba(26,26,46,0.45)",
    "swiss": "rgba(0,0,0,0.40)",
    "glassmorphism": "rgba(15,15,35,0.50)",
    "brutalist": "rgba(0,0,0,0.35)",
}


def _overlay(style: str) -> str:
    return STYLE_OVERLAYS.get(style, STYLE_OVERLAYS["magazine"])


def _resolve_palette(style: str, spec_lock: dict | None = None) -> dict:
    """Merge spec_lock color_scheme into the style palette.

    When spec_lock is provided, its 60-30-10 color scheme overrides the
    style's default palette — this is the visual anchor that prevents
    color drift across long presentations.
    """
    p = dict(_pal(style))  # Start with style defaults
    if spec_lock:
        cs = spec_lock.get("color_scheme", {})
        if cs:
            if cs.get("primary"):
                p["accent"] = cs["primary"]
            if cs.get("secondary"):
                p["light"] = cs["secondary"]
            if cs.get("accent"):
                p["bar"] = cs["accent"]
    return p


def _resolve_font(spec_lock: dict | None = None) -> str:
    """Return the font-family string based on spec_lock typography_trend."""
    if not spec_lock:
        return "sans-serif"
    trend = spec_lock.get("typography_trend", "sans-serif")
    font_map = {
        "serif": "Georgia, 'Times New Roman', serif",
        "mono": "'Courier New', 'Fira Code', monospace",
        "mixed": "sans-serif",
        "sans-serif": "sans-serif",
    }
    return font_map.get(trend, "sans-serif")


def _render_bg_image(background_image: str, overlay_color: str, img_id: str = "img-bg") -> str:
    """Render a full-frame background image + optional overlay rect for SVG embedding."""
    lines = [
        f'  <image x="0" y="0" width="{W}" height="{H}" '
        f'preserveAspectRatio="xMidYMid slice" href="{background_image}" id="{img_id}" />',
    ]
    if overlay_color:
        lines.append(f'  <rect x="0" y="0" width="{W}" height="{H}" fill="{overlay_color}" />')
    return "\n".join(lines)


def _esc(text: str) -> str:
    return html.escape(str(text))


def _wrap_text(text: str, max_chars_per_line: int = 55) -> list[str]:
    """Rough line-wrap for long text strings."""
    words = text.split()
    lines: list[str] = []
    current: list[str] = []
    current_len = 0
    for w in words:
        if current_len + len(w) + 1 > max_chars_per_line and current:
            lines.append(" ".join(current))
            current = [w]
            current_len = len(w)
        else:
            current.append(w)
            current_len += len(w) + 1
    if current:
        lines.append(" ".join(current))
    return lines


# ---------------------------------------------------------------------------
# Template: Cover Slide
# ---------------------------------------------------------------------------

def cover_slide(
    title: str,
    subtitle: str = "",
    author: str = "",
    date_str: str = "",
    style: str = "magazine",
    background_image: str = "",
    overlay_color: str = "",
    spec_lock: dict | None = None,
) -> str:
    """Generate a cover/title slide SVG.

    When background_image is provided (base64 data URI), renders a full-frame
    image + semi-transparent overlay behind all content — the "full-bleed
    background" mode reserved for cover and transition slides only.
    """
    p = _resolve_palette(style, spec_lock)
    esc_title = _esc(title)
    esc_subtitle = _esc(subtitle)
    esc_author = _esc(author)
    esc_date = _esc(date_str)

    bg_block = ""
    if background_image:
        bg_block = _render_bg_image(background_image, overlay_color, img_id="slide-0-img-bg")

    # Large accent bar on the left
    return dedent(f"""\
<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W} {H}" width="{W}" height="{H}">
  <rect x="0" y="0" width="{W}" height="{H}" fill="{p['bg']}" />
{bg_block}
  <rect x="0" y="0" width="12" height="{H}" fill="{p['bar']}" />
  <rect x="80" y="160" width="4" height="400" fill="{p['accent']}" opacity="0.15" />
  <text x="120" y="280" font-family="sans-serif" font-size="52" font-weight="bold" fill="{p['text']}">
    {esc_title}
  </text>
  <text x="120" y="340" font-family="sans-serif" font-size="24" fill="{p['muted']}">
    {esc_subtitle}
  </text>
  <line x1="120" y1="380" x2="380" y2="380" stroke="{p['bar']}" stroke-width="3" />
  <text x="120" y="430" font-family="sans-serif" font-size="18" fill="{p['muted']}">
    {esc_author}
  </text>
  <text x="120" y="460" font-family="sans-serif" font-size="16" fill="{p['muted']}">
    {esc_date}
  </text>
  <rect x="0" y="{H - 4}" width="{W}" height="4" fill="{p['bar']}" />
</svg>""")


# ---------------------------------------------------------------------------
# Template: Content Slide (title + bullets)
# ---------------------------------------------------------------------------

def content_slide(
    slide_title: str,
    bullets: list[str],
    slide_num: int = 1,
    total: int = 1,
    style: str = "magazine",
    background_image: str = "",
    overlay_color: str = "",
    spec_lock: dict | None = None,
) -> str:
    """Generate a standard content slide with title bar and bullet points.

    When background_image is provided (base64 data URI), renders a full-frame
    image + semi-transparent overlay behind all slide content.
    """
    p = _resolve_palette(style, spec_lock)
    esc_title = _esc(slide_title)

    bg_block = ""
    if background_image:
        bg_block = _render_bg_image(background_image, overlay_color, img_id=f"slide-{slide_num}-img-bg")

    bullet_svgs: list[str] = []
    y = 220
    for i, bullet in enumerate(bullets):
        lines = _wrap_text(bullet, max_chars_per_line=55)
        esc_bullet = _esc(lines[0])
        bullet_svgs.append(
            f'  <circle cx="140" cy="{y + 8}" r="6" fill="{p["bar"]}" />\n'
            f'  <text x="170" y="{y + 16}" font-family="sans-serif" font-size="20" fill="{p["text"]}">'
            f"{esc_bullet}</text>"
        )
        y += 36
        # Additional lines for this bullet
        for extra_line in lines[1:]:
            esc_extra = _esc(extra_line)
            bullet_svgs.append(
                f'  <text x="170" y="{y + 16}" font-family="sans-serif" font-size="18" fill="{p["muted"]}">'
                f"{esc_extra}</text>"
            )
            y += 30

    bullet_block = "\n".join(bullet_svgs)

    return dedent(f"""\
<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W} {H}" width="{W}" height="{H}">
  <rect x="0" y="0" width="{W}" height="{H}" fill="{p['bg']}" />
{bg_block}
  <rect x="80" y="80" width="{W - 160}" height="80" fill="{p['light']}" rx="4" />
  <rect x="80" y="80" width="8" height="80" fill="{p['bar']}" />
  <text x="110" y="130" font-family="sans-serif" font-size="30" font-weight="bold" fill="{p['text']}">
    {esc_title}
  </text>
{bullet_block}
  <text x="{W - 120}" y="{H - 40}" font-family="sans-serif" font-size="14" fill="{p['muted']}" text-anchor="end">
    {slide_num} / {total}
  </text>
  <rect x="0" y="{H - 3}" width="{W}" height="3" fill="{p['bar']}" opacity="0.5" />
</svg>""")


# ---------------------------------------------------------------------------
# Template: Section Divider
# ---------------------------------------------------------------------------

def divider_slide(
    section_num: int,
    section_title: str,
    style: str = "magazine",
    background_image: str = "",
    overlay_color: str = "",
    spec_lock: dict | None = None,
) -> str:
    """Generate a section divider / transition slide with a large number.

    Supports full-bleed background image + overlay for transition slides.
    """
    p = _resolve_palette(style, spec_lock)
    esc_title = _esc(section_title)

    bg_block = ""
    if background_image:
        ov = overlay_color or _overlay(style)
        bg_block = _render_bg_image(background_image, ov, img_id=f"slide-divider-{section_num}-img-bg")

    return dedent(f"""\
<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W} {H}" width="{W}" height="{H}">
  <rect x="0" y="0" width="{W}" height="{H}" fill="{p['bg']}" />
{bg_block}
  <rect x="0" y="0" width="{W}" height="{H}" fill="{p['bar']}" opacity="0.04" />
  <text x="640" y="280" font-family="sans-serif" font-size="160" font-weight="bold"
        fill="{p['bar']}" opacity="0.15" text-anchor="middle">
    {section_num:02d}
  </text>
  <text x="640" y="380" font-family="sans-serif" font-size="36" font-weight="bold"
        fill="{p['text']}" text-anchor="middle">
    {esc_title}
  </text>
  <line x1="440" y1="420" x2="840" y2="420" stroke="{p['bar']}" stroke-width="2" />
</svg>""")


# ---------------------------------------------------------------------------
# Template: Ending / Conclusion Slide
# ---------------------------------------------------------------------------

def ending_slide(
    main_text: str = "Thank You",
    subtitle: str = "",
    contact: str = "",
    style: str = "magazine",
    spec_lock: dict | None = None,
) -> str:
    """Generate a closing / thank-you slide."""
    p = _resolve_palette(style, spec_lock)
    esc_main = _esc(main_text)
    esc_sub = _esc(subtitle)
    esc_contact = _esc(contact)

    return dedent(f"""\
<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W} {H}" width="{W}" height="{H}">
  <rect x="0" y="0" width="{W}" height="{H}" fill="{p['bg']}" />
  <rect x="0" y="0" width="{W}" height="{H}" fill="{p['bar']}" opacity="0.03" />
  <text x="640" y="280" font-family="sans-serif" font-size="52" font-weight="bold"
        fill="{p['text']}" text-anchor="middle">
    {esc_main}
  </text>
  <text x="640" y="340" font-family="sans-serif" font-size="22" fill="{p['muted']}" text-anchor="middle">
    {esc_sub}
  </text>
  <line x1="440" y1="380" x2="840" y2="380" stroke="{p['bar']}" stroke-width="3" />
  <text x="640" y="430" font-family="sans-serif" font-size="18" fill="{p['muted']}" text-anchor="middle">
    {esc_contact}
  </text>
  <rect x="0" y="{H - 6}" width="{W}" height="6" fill="{p['bar']}" />
</svg>""")


# ---------------------------------------------------------------------------
# Template: Split Text-Image Slide (左文右图 / 右文左图)
# ---------------------------------------------------------------------------

# Image region dimensions for split_text_image layout
INLINE_IMAGE_W = 520   # ~40% of slide width
INLINE_IMAGE_H = 400   # ~55% of slide height
INLINE_IMAGE_X_RIGHT = 720  # x origin when image is on the right
INLINE_IMAGE_X_LEFT = 40    # x origin when image is on the left
INLINE_IMAGE_Y = 170        # vertical center of the available content area
INLINE_TEXT_X_LEFT = 80
INLINE_TEXT_X_RIGHT = 760
INLINE_TEXT_W = 600


def split_text_image_slide(
    slide_title: str,
    bullets: list[str],
    slide_num: int = 1,
    total: int = 1,
    style: str = "magazine",
    inline_image: str = "",
    image_position: str = "right",
    spec_lock: dict | None = None,
) -> str:
    """Generate a split text-image slide with text on one side, image on the other.

    The image is placed in a bounded local region (NOT full-bleed) and is
    displayed at its original brightness — no semi-transparent overlay.
    """
    p = _resolve_palette(style, spec_lock)
    esc_title = _esc(slide_title)

    # Determine image and text positions
    if image_position == "left":
        img_x = INLINE_IMAGE_X_LEFT
        text_x = INLINE_TEXT_X_RIGHT
    else:
        img_x = INLINE_IMAGE_X_RIGHT
        text_x = INLINE_TEXT_X_LEFT

    # Build image block (no overlay for inline images)
    image_block = ""
    if inline_image:
        image_block = (
            f'  <rect x="{img_x}" y="{INLINE_IMAGE_Y}" width="{INLINE_IMAGE_W}" '
            f'height="{INLINE_IMAGE_H}" fill="{p["light"]}" rx="8" />\n'
            f'  <image x="{img_x}" y="{INLINE_IMAGE_Y}" width="{INLINE_IMAGE_W}" '
            f'height="{INLINE_IMAGE_H}" preserveAspectRatio="xMidYMid slice" '
            f'href="{inline_image}" id="slide-{slide_num}-img-inline" />'
        )

    # Build bullet text block
    bullet_svgs: list[str] = []
    y = 220
    for bullet in bullets:
        lines = _wrap_text(bullet, max_chars_per_line=40)
        esc_bullet = _esc(lines[0])
        bullet_svgs.append(
            f'  <circle cx="{text_x + 20}" cy="{y + 8}" r="5" fill="{p["bar"]}" />\n'
            f'  <text x="{text_x + 40}" y="{y + 16}" font-family="sans-serif" font-size="19" fill="{p["text"]}">'
            f"{esc_bullet}</text>"
        )
        y += 36
        for extra_line in lines[1:]:
            esc_extra = _esc(extra_line)
            bullet_svgs.append(
                f'  <text x="{text_x + 40}" y="{y + 16}" font-family="sans-serif" font-size="17" fill="{p["muted"]}">'
                f"{esc_extra}</text>"
            )
            y += 28

    bullet_block = "\n".join(bullet_svgs)

    return dedent(f"""\
<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W} {H}" width="{W}" height="{H}">
  <rect x="0" y="0" width="{W}" height="{H}" fill="{p['bg']}" />
  <rect x="80" y="80" width="{W - 160}" height="70" fill="{p['light']}" rx="4" />
  <rect x="80" y="80" width="8" height="70" fill="{p['bar']}" />
  <text x="110" y="124" font-family="sans-serif" font-size="28" font-weight="bold" fill="{p['text']}">
    {esc_title}
  </text>
{image_block}
{bullet_block}
  <text x="{W - 120}" y="{H - 40}" font-family="sans-serif" font-size="14" fill="{p['muted']}" text-anchor="end">
    {slide_num} / {total}
  </text>
  <rect x="0" y="{H - 3}" width="{W}" height="3" fill="{p['bar']}" opacity="0.5" />
</svg>""")


# ---------------------------------------------------------------------------
# Template: Multi-Column Cards Slide
# ---------------------------------------------------------------------------

CARD_IMAGE_W = 300
CARD_IMAGE_H = 170
CARD_WIDTH = 340
CARD_GAP = 20


def multi_column_cards_slide(
    slide_title: str,
    cards: list[dict],
    slide_num: int = 1,
    total: int = 1,
    style: str = "magazine",
    spec_lock: dict | None = None,
) -> str:
    """Generate a multi-column card layout slide.

    Each card has an optional image header, a card title, and body text.
    Images are displayed cleanly — no overlay.
    """
    p = _resolve_palette(style, spec_lock)
    esc_title = _esc(slide_title)

    n_cards = max(len(cards), 1)
    # Dynamically size columns to fit
    total_card_w = n_cards * CARD_WIDTH + (n_cards - 1) * CARD_GAP
    start_x = (W - total_card_w) // 2

    card_svgs: list[str] = []
    for i, card in enumerate(cards):
        cx = start_x + i * (CARD_WIDTH + CARD_GAP)
        card_title = _esc(card.get("title", f"Card {i + 1}"))
        card_text = _esc(card.get("text", ""))
        card_image = card.get("image", "")

        # Card background
        card_svgs.append(
            f'  <rect x="{cx}" y="200" width="{CARD_WIDTH}" height="440" '
            f'fill="{p["light"]}" rx="8" />'
        )

        # Card image
        if card_image:
            card_svgs.append(
                f'  <image x="{cx}" y="200" width="{CARD_WIDTH}" height="{CARD_IMAGE_H}" '
                f'preserveAspectRatio="xMidYMid slice" href="{card_image}" '
                f'id="slide-{slide_num}-img-card-{i}" />'
            )

        # Card title
        title_y = 220 + CARD_IMAGE_H if card_image else 230
        card_svgs.append(
            f'  <text x="{cx + 20}" y="{title_y}" font-family="sans-serif" '
            f'font-size="20" font-weight="bold" fill="{p["text"]}">'
            f"{card_title}</text>"
        )

        # Card body text (wrapped)
        body_lines = _wrap_text(card_text, max_chars_per_line=25)
        body_y = title_y + 30
        for line in body_lines:
            esc_line = _esc(line)
            card_svgs.append(
                f'  <text x="{cx + 20}" y="{body_y}" font-family="sans-serif" '
                f'font-size="15" fill="{p["muted"]}">{esc_line}</text>'
            )
            body_y += 24

    card_block = "\n".join(card_svgs)

    return dedent(f"""\
<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W} {H}" width="{W}" height="{H}">
  <rect x="0" y="0" width="{W}" height="{H}" fill="{p['bg']}" />
  <rect x="80" y="80" width="{W - 160}" height="70" fill="{p['light']}" rx="4" />
  <rect x="80" y="80" width="8" height="70" fill="{p['bar']}" />
  <text x="110" y="124" font-family="sans-serif" font-size="28" font-weight="bold" fill="{p['text']}">
    {esc_title}
  </text>
{card_block}
  <text x="{W - 120}" y="{H - 40}" font-family="sans-serif" font-size="14" fill="{p['muted']}" text-anchor="end">
    {slide_num} / {total}
  </text>
  <rect x="0" y="{H - 3}" width="{W}" height="3" fill="{p['bar']}" opacity="0.5" />
</svg>""")


# ---------------------------------------------------------------------------
# Template: Timeline Slide (时间线 / 发展历程)
# ---------------------------------------------------------------------------

TIMELINE_AXIS_Y = 400
TIMELINE_AXIS_START_X = 160
TIMELINE_AXIS_END_X = 1120
TIMELINE_NODE_R = 7
TIMELINE_CARD_W = 210
TIMELINE_CARD_H = 100
TIMELINE_ABOVE_Y = 175
TIMELINE_BELOW_Y = 470


def timeline_slide(
    slide_title: str,
    timeline_items: list[dict],
    slide_num: int = 1,
    total: int = 1,
    style: str = "magazine",
    spec_lock: dict | None = None,
) -> str:
    """Generate a timeline / milestone slide with alternating items along a central axis.

    Milestones alternate above and below the axis for visual rhythm (wave pattern).
    Each item has a year badge, title, and short description, connected to the axis
    by a thin vertical line.
    """
    p = _resolve_palette(style, spec_lock)
    esc_title = _esc(slide_title)

    n_items = max(len(timeline_items), 1)
    items = timeline_items[:6]  # Max 6 for readability

    # Calculate evenly-spaced positions along the axis
    if n_items == 1:
        positions = [(TIMELINE_AXIS_START_X + TIMELINE_AXIS_END_X) // 2]
    else:
        step = (TIMELINE_AXIS_END_X - TIMELINE_AXIS_START_X) / (n_items - 1)
        positions = [TIMELINE_AXIS_START_X + i * step for i in range(n_items)]

    item_svgs: list[str] = []
    for i, item in enumerate(items):
        cx = int(positions[i])
        year = _esc(str(item.get("year", "")))
        item_title = _esc(item.get("title", f"Milestone {i + 1}"))
        item_text = _esc(item.get("text", ""))

        # Alternate above/below
        is_above = (i % 2 == 0)
        card_y = TIMELINE_ABOVE_Y if is_above else TIMELINE_BELOW_Y

        # Connector line from axis to card center
        line_y1 = TIMELINE_AXIS_Y + TIMELINE_NODE_R if is_above else TIMELINE_AXIS_Y - TIMELINE_NODE_R
        line_y2 = card_y + TIMELINE_CARD_H if is_above else card_y
        item_svgs.append(
            f'  <line x1="{cx}" y1="{line_y1}" x2="{cx}" y2="{line_y2}" '
            f'stroke="{p["muted"]}" stroke-width="1" opacity="0.25" />'
        )

        # Card background
        card_left = cx - TIMELINE_CARD_W // 2
        rx = 6
        item_svgs.append(
            f'  <rect x="{card_left}" y="{card_y}" width="{TIMELINE_CARD_W}" '
            f'height="{TIMELINE_CARD_H}" fill="{p["light"]}" rx="{rx}" />'
        )

        # Year badge — positioned overlapping the card's top edge
        badge_w = 72
        badge_h = 26
        badge_x = cx - badge_w // 2
        badge_y = card_y - badge_h // 2
        item_svgs.append(
            f'  <rect x="{badge_x}" y="{badge_y}" width="{badge_w}" height="{badge_h}" '
            f'fill="{p["bar"]}" rx="4" />'
        )
        item_svgs.append(
            f'  <text x="{cx}" y="{badge_y + 18}" font-family="sans-serif" '
            f'font-size="14" font-weight="bold" fill="#FFFFFF" text-anchor="middle">'
            f"{year}</text>"
        )

        # Card title
        title_y = card_y + 32
        item_svgs.append(
            f'  <text x="{cx}" y="{title_y}" font-family="sans-serif" '
            f'font-size="17" font-weight="bold" fill="{p["text"]}" text-anchor="middle">'
            f"{item_title}</text>"
        )

        # Card body text (wrapped)
        body_lines = _wrap_text(item_text, max_chars_per_line=22)
        body_y = title_y + 22
        for line in body_lines[:2]:  # Max 2 lines in card
            esc_line = _esc(line)
            item_svgs.append(
                f'  <text x="{cx}" y="{body_y}" font-family="sans-serif" '
                f'font-size="13" fill="{p["muted"]}" text-anchor="middle">{esc_line}</text>'
            )
            body_y += 18

    timeline_block = "\n".join(item_svgs)

    return dedent(f"""\
<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W} {H}" width="{W}" height="{H}">
  <rect x="0" y="0" width="{W}" height="{H}" fill="{p['bg']}" />
  <rect x="80" y="80" width="{W - 160}" height="70" fill="{p['light']}" rx="4" />
  <rect x="80" y="80" width="8" height="70" fill="{p['bar']}" />
  <text x="110" y="124" font-family="sans-serif" font-size="28" font-weight="bold" fill="{p['text']}">
    {esc_title}
  </text>
  <!-- Central axis -->
  <line x1="{TIMELINE_AXIS_START_X}" y1="{TIMELINE_AXIS_Y}" x2="{TIMELINE_AXIS_END_X}" y2="{TIMELINE_AXIS_Y}"
        stroke="{p['bar']}" stroke-width="2" opacity="0.4" />
  <!-- Axis start/end caps -->
  <circle cx="{TIMELINE_AXIS_START_X}" cy="{TIMELINE_AXIS_Y}" r="4" fill="{p['bar']}" opacity="0.6" />
  <circle cx="{TIMELINE_AXIS_END_X}" cy="{TIMELINE_AXIS_Y}" r="4" fill="{p['bar']}" opacity="0.6" />
  <!-- Milestone nodes -->
{chr(10).join(f'  <circle cx="{int(positions[i])}" cy="{TIMELINE_AXIS_Y}" r="{TIMELINE_NODE_R}" fill="{p["bar"]}" />' for i in range(n_items))}
{timeline_block}
  <text x="{W - 120}" y="{H - 40}" font-family="sans-serif" font-size="14" fill="{p['muted']}" text-anchor="end">
    {slide_num} / {total}
  </text>
  <rect x="0" y="{H - 3}" width="{W}" height="3" fill="{p['bar']}" opacity="0.5" />
</svg>""")


# ---------------------------------------------------------------------------
# Template: Comparison Slide (两栏对比)
# ---------------------------------------------------------------------------

COMPARISON_LEFT_X = 80
COMPARISON_RIGHT_X = 680
COMPARISON_COL_W = 520
COMPARISON_COL_CONTENT_Y = 210
COMPARISON_CENTER_X = 640


def comparison_slide(
    slide_title: str,
    left: dict,
    right: dict,
    comparison_label: str = "VS",
    slide_num: int = 1,
    total: int = 1,
    style: str = "magazine",
    spec_lock: dict | None = None,
) -> str:
    """Generate a side-by-side comparison slide with two columns and a center divider.

    Each column has a colored top bar, a label heading, and bullet points.
    A center badge with the comparison_label (e.g., "VS") separates the two sides.
    """
    p = _resolve_palette(style, spec_lock)
    esc_title = _esc(slide_title)

    left_label = _esc(left.get("label", "A"))
    right_label = _esc(right.get("label", "B"))
    left_bullets = left.get("bullets", [])
    right_bullets = right.get("bullets", [])
    esc_comp = _esc(comparison_label)

    def _render_column(cx: int, label: str, bullets: list[str], top_bar_color: str) -> str:
        lines: list[str] = []
        # Top accent bar
        lines.append(
            f'  <rect x="{cx}" y="{COMPARISON_COL_CONTENT_Y - 20}" width="{COMPARISON_COL_W}" '
            f'height="6" fill="{top_bar_color}" rx="2" />'
        )
        # Column label
        col_title_y = COMPARISON_COL_CONTENT_Y + 18
        lines.append(
            f'  <text x="{cx + COMPARISON_COL_W // 2}" y="{col_title_y}" font-family="sans-serif" '
            f'font-size="24" font-weight="bold" fill="{p["text"]}" text-anchor="middle">'
            f"{label}</text>"
        )
        # Bullet points
        bullet_y = col_title_y + 36
        for bullet_text in bullets:
            esc_bullet = _esc(bullet_text)
            lines.append(
                f'  <circle cx="{cx + 20}" cy="{bullet_y - 4}" r="4" fill="{p["bar"]}" />'
            )
            lines.append(
                f'  <text x="{cx + 40}" y="{bullet_y}" font-family="sans-serif" '
                f'font-size="17" fill="{p["text"]}">{esc_bullet}</text>'
            )
            bullet_y += 34
        return "\n".join(lines)

    left_block = _render_column(COMPARISON_LEFT_X, left_label, left_bullets, p["bar"])
    # Right column uses a complementary color derived from bar with shifted hue
    right_bar = p.get("accent", p["bar"])
    right_block = _render_column(COMPARISON_RIGHT_X, right_label, right_bullets, right_bar)

    return dedent(f"""\
<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W} {H}" width="{W}" height="{H}">
  <rect x="0" y="0" width="{W}" height="{H}" fill="{p['bg']}" />
  <rect x="80" y="80" width="{W - 160}" height="70" fill="{p['light']}" rx="4" />
  <rect x="80" y="80" width="8" height="70" fill="{p['bar']}" />
  <text x="110" y="124" font-family="sans-serif" font-size="28" font-weight="bold" fill="{p['text']}">
    {esc_title}
  </text>
  <!-- Center divider line -->
  <line x1="{COMPARISON_CENTER_X}" y1="{COMPARISON_COL_CONTENT_Y - 20}" x2="{COMPARISON_CENTER_X}" y2="620"
        stroke="{p['muted']}" stroke-width="1" opacity="0.3" />
  <!-- Center VS badge -->
  <circle cx="{COMPARISON_CENTER_X}" cy="400" r="24" fill="{p['bar']}" />
  <text x="{COMPARISON_CENTER_X}" y="406" font-family="sans-serif" font-size="14"
        font-weight="bold" fill="#FFFFFF" text-anchor="middle">{esc_comp}</text>
{left_block}
{right_block}
  <text x="{W - 120}" y="{H - 40}" font-family="sans-serif" font-size="14" fill="{p['muted']}" text-anchor="end">
    {slide_num} / {total}
  </text>
  <rect x="0" y="{H - 3}" width="{W}" height="3" fill="{p['bar']}" opacity="0.5" />
</svg>""")


# ---------------------------------------------------------------------------
# Template: Metric Cards Slide (大数字指标卡片)
# ---------------------------------------------------------------------------

def metric_cards_slide(
    slide_title: str,
    metrics: list[dict],
    slide_num: int = 1,
    total: int = 1,
    style: str = "magazine",
    spec_lock: dict | None = None,
) -> str:
    """Generate a KPI/metrics dashboard slide with large hero numbers.

    Each metric card features a giant number as the focal point, a descriptive label,
    and an optional trend indicator with green (up) or red (down) coloring.
    """
    p = _resolve_palette(style, spec_lock)
    esc_title = _esc(slide_title)

    n = min(max(len(metrics), 3), 4)  # 3-4 cards
    metrics = metrics[:n]

    # Dynamically size cards
    if n == 3:
        card_w = 370
        gap = 20
    else:
        card_w = 275
        gap = 20

    total_w = n * card_w + (n - 1) * gap
    start_x = (W - total_w) // 2
    card_y = 200
    card_h = 420
    hero_y = card_y + 100
    label_y = hero_y + 48
    trend_y = label_y + 50

    card_svgs: list[str] = []
    for i, m in enumerate(metrics):
        cx = start_x + i * (card_w + gap)
        value = _esc(str(m.get("value", "--")))
        label = _esc(str(m.get("label", "")))
        trend = _esc(str(m.get("trend", "")))
        trend_up = m.get("trend_up", True)

        # Determine font size for hero number (shorter values get larger fonts)
        vlen = len(m.get("value", ""))
        hero_size = "52" if vlen <= 5 else ("44" if vlen <= 8 else "36")

        # Card background
        card_svgs.append(
            f'  <rect x="{cx}" y="{card_y}" width="{card_w}" height="{card_h}" '
            f'fill="{p["light"]}" rx="10" />'
        )

        # Top accent bar with decreasing opacity
        bar_opacity = round(1.0 - i * 0.25, 2)
        card_svgs.append(
            f'  <rect x="{cx}" y="{card_y}" width="{card_w}" height="4" '
            f'fill="{p["bar"]}" opacity="{bar_opacity}" rx="2" />'
        )

        # Hero number
        card_svgs.append(
            f'  <text x="{cx + card_w // 2}" y="{hero_y}" font-family="sans-serif" '
            f'font-size="{hero_size}" font-weight="bold" fill="{p["accent"]}" text-anchor="middle">'
            f"{value}</text>"
        )

        # Label
        card_svgs.append(
            f'  <text x="{cx + card_w // 2}" y="{label_y}" font-family="sans-serif" '
            f'font-size="16" fill="{p["muted"]}" text-anchor="middle">{label}</text>'
        )

        # Trend indicator (if provided)
        if trend:
            trend_color = "#27AE60" if trend_up else "#E74C3C"
            arrow = "▲" if trend_up else "▼"
            card_svgs.append(
                f'  <text x="{cx + card_w // 2}" y="{trend_y}" font-family="sans-serif" '
                f'font-size="18" font-weight="bold" fill="{trend_color}" text-anchor="middle">'
                f"{arrow} {trend}</text>"
            )

    card_block = "\n".join(card_svgs)

    return dedent(f"""\
<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W} {H}" width="{W}" height="{H}">
  <rect x="0" y="0" width="{W}" height="{H}" fill="{p['bg']}" />
  <rect x="80" y="80" width="{W - 160}" height="70" fill="{p['light']}" rx="4" />
  <rect x="80" y="80" width="8" height="70" fill="{p['bar']}" />
  <text x="110" y="124" font-family="sans-serif" font-size="28" font-weight="bold" fill="{p['text']}">
    {esc_title}
  </text>
{card_block}
  <text x="{W - 120}" y="{H - 40}" font-family="sans-serif" font-size="14" fill="{p['muted']}" text-anchor="end">
    {slide_num} / {total}
  </text>
  <rect x="0" y="{H - 3}" width="{W}" height="3" fill="{p['bar']}" opacity="0.5" />
</svg>""")


# ---------------------------------------------------------------------------
# Template: SWOT Matrix Slide (四象限分析)
# ---------------------------------------------------------------------------

SWOT_LEFT = 160
SWOT_RIGHT = 1120
SWOT_MID_X = 640
SWOT_TOP = 180
SWOT_BOTTOM = 620
SWOT_MID_Y = 400
SWOT_Q_W = 480
SWOT_Q_H = 220

# Quadrant tint colors (low-opacity fills — 60-30-10 proportions scaled to subtle tints)
SWOT_TINTS = {
    "top-left": "#27AE60",      # Strengths → green
    "top-right": "#E74C3C",     # Weaknesses → red
    "bottom-left": "#2196F3",   # Opportunities → blue
    "bottom-right": "#FF9800",  # Threats → orange
}


def swot_matrix_slide(
    slide_title: str,
    quadrants: list[dict],
    axis_labels: dict | None = None,
    slide_num: int = 1,
    total: int = 1,
    style: str = "magazine",
    spec_lock: dict | None = None,
) -> str:
    """Generate a 2×2 SWOT / quadrant analysis slide.

    Four colored quadrants are arranged in a matrix with labeled axes crossing
    at the center. Each quadrant contains a bold label and bullet points.
    The quadrants list should have 4 items with positions:
    "top-left", "top-right", "bottom-left", "bottom-right".
    """
    p = _resolve_palette(style, spec_lock)
    esc_title = _esc(slide_title)

    axis = axis_labels or {}
    h_label = _esc(axis.get("horizontal", ""))
    v_label = _esc(axis.get("vertical", ""))

    quadrant_svgs: list[str] = []
    for q in quadrants[:4]:
        pos = q.get("position", "top-left")
        label = _esc(q.get("label", pos))
        bullets = q.get("bullets", [])
        tint = SWOT_TINTS.get(pos, p.get("bar", "#6C63FF"))

        # Determine quadrant origin
        if pos == "top-left":
            qx, qy = SWOT_LEFT, SWOT_TOP
        elif pos == "top-right":
            qx, qy = SWOT_MID_X, SWOT_TOP
        elif pos == "bottom-left":
            qx, qy = SWOT_LEFT, SWOT_MID_Y
        else:  # bottom-right
            qx, qy = SWOT_MID_X, SWOT_MID_Y

        # Quadrant tint background
        quadrant_svgs.append(
            f'  <rect x="{qx + 1}" y="{qy + 1}" width="{SWOT_Q_W - 2}" height="{SWOT_Q_H - 2}" '
            f'fill="{tint}" opacity="0.08" />'
        )

        # Quadrant label
        label_x = qx + SWOT_Q_W // 2
        label_y = qy + 36
        quadrant_svgs.append(
            f'  <text x="{label_x}" y="{label_y}" font-family="sans-serif" '
            f'font-size="20" font-weight="bold" fill="{p["text"]}" text-anchor="middle">'
            f"{label}</text>"
        )

        # Bullet points
        bullet_start_y = label_y + 28
        for j, bullet_text in enumerate(bullets[:4]):
            esc_bullet = _esc(bullet_text)
            by = bullet_start_y + j * 30
            quadrant_svgs.append(
                f'  <circle cx="{qx + 24}" cy="{by - 4}" r="3" fill="{p["bar"]}" opacity="0.6" />'
            )
            quadrant_svgs.append(
                f'  <text x="{qx + 40}" y="{by}" font-family="sans-serif" '
                f'font-size="14" fill="{p["text"]}">{esc_bullet}</text>'
            )

    quadrants_block = "\n".join(quadrant_svgs)

    # Axis labels
    axis_lines = ""
    if h_label:
        axis_lines += (
            f'  <text x="{SWOT_RIGHT - 10}" y="{SWOT_MID_Y - 14}" font-family="sans-serif" '
            f'font-size="13" fill="{p["muted"]}" text-anchor="end">{h_label}</text>\n'
        )
    if v_label:
        # Vertical label rendered as rotated text (using writing-mode or transform)
        # For simplicity, place at top of vertical axis
        axis_lines += (
            f'  <text x="{SWOT_LEFT + 14}" y="{SWOT_TOP + 24}" font-family="sans-serif" '
            f'font-size="13" fill="{p["muted"]}">{v_label}</text>\n'
        )

    return dedent(f"""\
<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W} {H}" width="{W}" height="{H}">
  <rect x="0" y="0" width="{W}" height="{H}" fill="{p['bg']}" />
  <rect x="80" y="80" width="{W - 160}" height="70" fill="{p['light']}" rx="4" />
  <rect x="80" y="80" width="8" height="70" fill="{p['bar']}" />
  <text x="110" y="124" font-family="sans-serif" font-size="28" font-weight="bold" fill="{p['text']}">
    {esc_title}
  </text>
  <!-- Quadrant matrix -->
{quadrants_block}
  <!-- Cross axis lines -->
  <line x1="{SWOT_MID_X}" y1="{SWOT_TOP}" x2="{SWOT_MID_X}" y2="{SWOT_BOTTOM}"
        stroke="{p['muted']}" stroke-width="1.5" opacity="0.4" />
  <line x1="{SWOT_LEFT}" y1="{SWOT_MID_Y}" x2="{SWOT_RIGHT}" y2="{SWOT_MID_Y}"
        stroke="{p['muted']}" stroke-width="1.5" opacity="0.4" />
  <!-- Axis labels -->
{axis_lines}  <text x="{W - 120}" y="{H - 40}" font-family="sans-serif" font-size="14" fill="{p['muted']}" text-anchor="end">
    {slide_num} / {total}
  </text>
  <rect x="0" y="{H - 3}" width="{W}" height="3" fill="{p['bar']}" opacity="0.5" />
</svg>""")


# ---------------------------------------------------------------------------
# Template: Free Layout Slide (自由轨动态排版)
# ---------------------------------------------------------------------------


def free_layout_slide(
    data: dict,
    style: str = "magazine",
    slide_num: int = 1,
    total: int = 1,
    spec_lock: dict | None = None,
) -> str:
    """Generate a dynamically-laid-out slide from weight ratios and region specs.

    This is the free-track template — instead of a fixed layout, the LLM
    provides content regions with weight ratios, and the geometry engine
    calculates exact pixel positions.

    Expected data keys:
      - title: Slide title (rendered in a top bar)
      - direction: Layout direction (horizontal, vertical, sidebar_left, etc.)
      - weights: Optional list of weight ratios (e.g. [0.4, 0.6])
      - regions: List of region dicts, each with:
          - role: "title", "body", "image", "decoration"
          - content: For text regions — {"title": "...", "bullets": [...]}
          - image_keyword: For image regions (image data passed via inline_image keys)
          - inline_image: Base64 data URI for image regions
    """
    from services.layout_engine import calculate_layout, render_region_rect, render_region_text, render_region_image

    p = _resolve_palette(style, spec_lock)
    font = _resolve_font(spec_lock)
    esc_title = _esc(data.get("title", ""))

    direction = data.get("direction", "horizontal")
    weights = data.get("weights")
    regions_spec = data.get("regions", [])

    # Calculate geometry
    layout_regions = calculate_layout(
        direction=direction,
        weights=weights,
    )

    # Render each region
    region_svgs: list[str] = []
    for i, region in enumerate(layout_regions):
        # Get corresponding spec if available
        spec = regions_spec[i] if i < len(regions_spec) else {}
        role = spec.get("role", region.role)

        if role == "image":
            inline_img = spec.get("inline_image", "")
            if inline_img:
                region_svgs.append(
                    render_region_image(region, inline_img, img_id=f"slide-{slide_num}-img-region-{i}")
                )
            else:
                # Placeholder rect
                region_svgs.append(render_region_rect(region, fill=p["light"], rx=8))
                region_svgs.append(
                    render_region_text(region, "[Image]", font_size=16, fill=p["muted"],
                                       font_family=font, text_anchor="middle")
                )

        elif role in ("title", "body", "primary", "secondary"):
            content = spec.get("content", {})
            region_title = _esc(content.get("title", "") if isinstance(content, dict) else "")
            bullets = content.get("bullets", []) if isinstance(content, dict) else []

            # Region background
            region_svgs.append(render_region_rect(region, fill=p.get("light", "#f5f5f5"), rx=6))

            # Region title
            if region_title:
                region_svgs.append(
                    render_region_text(region, region_title, font_size=22, fill=p["text"],
                                       font_family=font, dy=-20)
                )

            # Bullet points
            if bullets:
                bullet_y_offset = 10 if region_title else -10
                for j, bullet in enumerate(bullets[:5]):
                    esc_bullet = _esc(bullet)
                    region_svgs.append(
                        render_region_text(region, f"• {esc_bullet}", font_size=16,
                                           fill=p["muted"], font_family=font,
                                           dy=bullet_y_offset + j * 28)
                    )

        elif role == "decoration":
            region_svgs.append(render_region_rect(region, fill=p.get("bar", "#6C63FF"), rx=4))

    regions_block = "\n".join(region_svgs)

    return dedent(f"""\
<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W} {H}" width="{W}" height="{H}">
  <rect x="0" y="0" width="{W}" height="{H}" fill="{p['bg']}" />
  <!-- Title bar -->
  <rect x="80" y="40" width="{W - 160}" height="56" fill="{p['light']}" rx="4" />
  <rect x="80" y="40" width="6" height="56" fill="{p['bar']}" />
  <text x="106" y="76" font-family="{font}" font-size="22" font-weight="bold" fill="{p['text']}">
    {esc_title}
  </text>
  <!-- Dynamic regions -->
{regions_block}
  <text x="{W - 120}" y="{H - 40}" font-family="{font}" font-size="14" fill="{p['muted']}" text-anchor="end">
    {slide_num} / {total}
  </text>
  <rect x="0" y="{H - 3}" width="{W}" height="3" fill="{p['bar']}" opacity="0.5" />
</svg>""")

def render_slide(
    template_type: str,
    data: dict,
    style: str = "magazine",
    slide_num: int = 1,
    total: int = 1,
    background_image: str = "",
    overlay_color: str = "",
    spec_lock: dict | None = None,
) -> str:
    """Render a single slide SVG from a layout type and data dict.

    Layout types (11 total):
      - cover:               Title slide, optional full-bleed bg + overlay
      - transition / divider: Section break, optional full-bleed bg + overlay
      - text_only / content:  Plain color bg, title + bullets, no image
      - split_text_image:     Text on one side, local inset image on the other
      - multi_column_cards:   Card grid with small image headers
      - timeline:             Chronological milestones along a central axis
      - comparison:           Two-column side-by-side with center VS badge
      - metric_cards:         Large hero-number KPI cards with trend indicators
      - swot_matrix:          2x2 quadrant analysis with colored tints
      - free_layout:          Dynamic layout from weight ratios (free track)
      - ending:               Conclusion slide, no image

    When spec_lock (DesignSpec from Phase 1) is provided, its color_scheme
    and typography_trend override the style defaults for all templates.
    """
    tp = template_type

    # --- Full-bleed background layouts ---
    if tp == "cover":
        return cover_slide(
            title=data.get("title", ""),
            subtitle=data.get("subtitle", ""),
            author=data.get("author", ""),
            date_str=data.get("date", ""),
            style=style,
            background_image=background_image,
            overlay_color=overlay_color,
            spec_lock=spec_lock,
        )

    if tp in ("transition", "divider"):
        return divider_slide(
            section_num=data.get("section_num", 1),
            section_title=data.get("title", ""),
            style=style,
            background_image=background_image,
            overlay_color=overlay_color,
            spec_lock=spec_lock,
        )

    if tp == "ending":
        return ending_slide(
            main_text=data.get("title", "Thank You"),
            subtitle=data.get("subtitle", ""),
            contact=data.get("contact", ""),
            style=style,
            spec_lock=spec_lock,
        )

    # --- Inline-image layouts (NO overlay, local placement) ---
    if tp == "split_text_image":
        return split_text_image_slide(
            slide_title=data.get("title", ""),
            bullets=data.get("bullets", []),
            slide_num=slide_num,
            total=total,
            style=style,
            inline_image=data.get("inline_image", ""),
            image_position=data.get("image_position", "right"),
            spec_lock=spec_lock,
        )

    if tp == "multi_column_cards":
        return multi_column_cards_slide(
            slide_title=data.get("title", ""),
            cards=data.get("cards", []),
            slide_num=slide_num,
            total=total,
            style=style,
            spec_lock=spec_lock,
        )

    # --- Structural / informational layouts (no image) ---
    if tp == "timeline":
        return timeline_slide(
            slide_title=data.get("title", ""),
            timeline_items=data.get("timeline_items", []),
            slide_num=slide_num,
            total=total,
            style=style,
            spec_lock=spec_lock,
        )

    if tp == "comparison":
        return comparison_slide(
            slide_title=data.get("title", ""),
            left=data.get("left", {"label": "A", "bullets": []}),
            right=data.get("right", {"label": "B", "bullets": []}),
            comparison_label=data.get("comparison_label", "VS"),
            slide_num=slide_num,
            total=total,
            style=style,
            spec_lock=spec_lock,
        )

    if tp == "metric_cards":
        return metric_cards_slide(
            slide_title=data.get("title", ""),
            metrics=data.get("metrics", []),
            slide_num=slide_num,
            total=total,
            style=style,
            spec_lock=spec_lock,
        )

    if tp == "swot_matrix":
        return swot_matrix_slide(
            slide_title=data.get("title", ""),
            quadrants=data.get("quadrants", []),
            axis_labels=data.get("axis_labels"),
            slide_num=slide_num,
            total=total,
            style=style,
            spec_lock=spec_lock,
        )

    # --- Free-track dynamic layout ---
    if tp == "free_layout":
        return free_layout_slide(
            data=data,
            style=style,
            slide_num=slide_num,
            total=total,
            spec_lock=spec_lock,
        )

    # --- Plain text layouts (no image) ---
    return content_slide(
        slide_title=data.get("title", template_type),
        bullets=data.get("bullets", [str(data)]),
        slide_num=slide_num,
        total=total,
        style=style,
        spec_lock=spec_lock,
    )
