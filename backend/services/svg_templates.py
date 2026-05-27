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
) -> str:
    """Generate a cover/title slide SVG."""
    p = _pal(style)
    esc_title = _esc(title)
    esc_subtitle = _esc(subtitle)
    esc_author = _esc(author)
    esc_date = _esc(date_str)

    # Large accent bar on the left
    return dedent(f"""\
<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W} {H}" width="{W}" height="{H}">
  <rect x="0" y="0" width="{W}" height="{H}" fill="{p['bg']}" />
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
) -> str:
    """Generate a standard content slide with title bar and bullet points."""
    p = _pal(style)
    esc_title = _esc(slide_title)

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
) -> str:
    """Generate a section divider slide with a large number."""
    p = _pal(style)
    esc_title = _esc(section_title)

    return dedent(f"""\
<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W} {H}" width="{W}" height="{H}">
  <rect x="0" y="0" width="{W}" height="{H}" fill="{p['bg']}" />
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
# Template dispatcher
# ---------------------------------------------------------------------------

def render_slide(
    template_type: str,
    data: dict,
    style: str = "magazine",
    slide_num: int = 1,
    total: int = 1,
) -> str:
    """Render a single slide SVG from a template type and data dict."""
    if template_type == "cover":
        return cover_slide(
            title=data.get("title", ""),
            subtitle=data.get("subtitle", ""),
            author=data.get("author", ""),
            date_str=data.get("date", ""),
            style=style,
        )
    elif template_type == "content":
        return content_slide(
            slide_title=data.get("title", ""),
            bullets=data.get("bullets", []),
            slide_num=slide_num,
            total=total,
            style=style,
        )
    elif template_type == "divider":
        return divider_slide(
            section_num=data.get("section_num", 1),
            section_title=data.get("title", ""),
            style=style,
        )
    elif template_type == "ending":
        return ending_slide(
            main_text=data.get("title", "Thank You"),
            subtitle=data.get("subtitle", ""),
            contact=data.get("contact", ""),
            style=style,
        )
    else:
        # Fallback: render as content slide
        return content_slide(
            slide_title=data.get("title", template_type),
            bullets=data.get("bullets", [str(data)]),
            slide_num=slide_num,
            total=total,
            style=style,
        )
