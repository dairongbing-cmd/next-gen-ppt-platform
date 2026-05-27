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
        "light": "rgba(255,255,255,0.08)",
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


def _render_bg_image(background_image: str, overlay_color: str) -> str:
    """Render a full-frame background image + optional overlay rect for SVG embedding."""
    lines = [
        f'  <image x="0" y="0" width="{W}" height="{H}" '
        f'preserveAspectRatio="xMidYMid slice" href="{background_image}" />',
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
) -> str:
    """Generate a cover/title slide SVG.

    When background_image is provided (base64 data URI), renders a full-frame
    image + semi-transparent overlay behind all content — the "full-bleed
    background" mode reserved for cover and transition slides only.
    """
    p = _pal(style)
    esc_title = _esc(title)
    esc_subtitle = _esc(subtitle)
    esc_author = _esc(author)
    esc_date = _esc(date_str)

    bg_block = ""
    if background_image:
        bg_block = _render_bg_image(background_image, overlay_color)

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
) -> str:
    """Generate a standard content slide with title bar and bullet points.

    When background_image is provided (base64 data URI), renders a full-frame
    image + semi-transparent overlay behind all slide content.
    """
    p = _pal(style)
    esc_title = _esc(slide_title)

    bg_block = ""
    if background_image:
        bg_block = _render_bg_image(background_image, overlay_color)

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
) -> str:
    """Generate a section divider / transition slide with a large number.

    Supports full-bleed background image + overlay for transition slides.
    """
    p = _pal(style)
    esc_title = _esc(section_title)

    bg_block = ""
    if background_image:
        ov = overlay_color or _overlay(style)
        bg_block = _render_bg_image(background_image, ov)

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
) -> str:
    """Generate a closing / thank-you slide."""
    p = _pal(style)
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
) -> str:
    """Generate a split text-image slide with text on one side, image on the other.

    The image is placed in a bounded local region (NOT full-bleed) and is
    displayed at its original brightness — no semi-transparent overlay.
    """
    p = _pal(style)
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
            f'href="{inline_image}" />'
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
) -> str:
    """Generate a multi-column card layout slide.

    Each card has an optional image header, a card title, and body text.
    Images are displayed cleanly — no overlay.
    """
    p = _pal(style)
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
                f'preserveAspectRatio="xMidYMid slice" href="{card_image}" />'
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
# Template dispatcher
# ---------------------------------------------------------------------------

def render_slide(
    template_type: str,
    data: dict,
    style: str = "magazine",
    slide_num: int = 1,
    total: int = 1,
    background_image: str = "",
    overlay_color: str = "",
) -> str:
    """Render a single slide SVG from a layout type and data dict.

    Layout types:
      - cover:               Title slide, optional full-bleed bg + overlay
      - transition / divider: Section break, optional full-bleed bg + overlay
      - text_only / content:  Plain color bg, title + bullets, no image
      - split_text_image:     Text on one side, local inset image on the other
      - multi_column_cards:   Card grid with small image headers
      - ending:               Conclusion slide, no image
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
        )

    if tp in ("transition", "divider"):
        return divider_slide(
            section_num=data.get("section_num", 1),
            section_title=data.get("title", ""),
            style=style,
            background_image=background_image,
            overlay_color=overlay_color,
        )

    if tp == "ending":
        return ending_slide(
            main_text=data.get("title", "Thank You"),
            subtitle=data.get("subtitle", ""),
            contact=data.get("contact", ""),
            style=style,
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
        )

    if tp == "multi_column_cards":
        return multi_column_cards_slide(
            slide_title=data.get("title", ""),
            cards=data.get("cards", []),
            slide_num=slide_num,
            total=total,
            style=style,
        )

    # --- Plain text layouts (no image) ---
    # text_only, content, or any unknown type → standard bullet slide
    return content_slide(
        slide_title=data.get("title", template_type),
        bullets=data.get("bullets", [str(data)]),
        slide_num=slide_num,
        total=total,
        style=style,
    )
