"""Dynamic layout engine — geometry calculator for the free-track排版 system.

Implements the PPTist "Primary + Modifier" cascade: content weights are
mapped to pixel-precise region coordinates on a 1280×720 canvas.

Safe track (固定模板): cover, transition, text_only, split_text_image, etc.
Free track (动态排版): LLM outputs weights → engine computes axes → SVG assembled.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Literal

# ---------------------------------------------------------------------------
# Layout region — a rectangular zone on the canvas
# ---------------------------------------------------------------------------


@dataclass
class LayoutRegion:
    """A rectangular region with a semantic role."""
    x: int
    y: int
    w: int
    h: int
    role: str  # "title", "body", "image", "decoration", "header", "footer"
    padding: int = 32
    sub_regions: list[LayoutRegion] = field(default_factory=list)

    @property
    def right(self) -> int:
        return self.x + self.w

    @property
    def bottom(self) -> int:
        return self.y + self.h

    @property
    def content_x(self) -> int:
        return self.x + self.padding

    @property
    def content_y(self) -> int:
        return self.y + self.padding

    @property
    def content_w(self) -> int:
        return max(0, self.w - 2 * self.padding)

    @property
    def content_h(self) -> int:
        return max(0, self.h - 2 * self.padding)

    def to_dict(self) -> dict:
        return {
            "x": self.x, "y": self.y, "w": self.w, "h": self.h,
            "role": self.role, "padding": self.padding,
        }


# ---------------------------------------------------------------------------
# Canvas constants
# ---------------------------------------------------------------------------

CANVAS_W = 1280
CANVAS_H = 720
CANVAS_MARGIN = 60  # Outer margin for free layouts

# ---------------------------------------------------------------------------
# Layout calculators
# ---------------------------------------------------------------------------


def calculate_layout(
    direction: Literal["horizontal", "vertical", "sidebar_left", "sidebar_right",
                        "golden_ratio", "centered", "grid_2x2", "top_title_body"],
    weights: list[float] | None = None,
    canvas_w: int = CANVAS_W,
    canvas_h: int = CANVAS_H,
    margin: int = CANVAS_MARGIN,
    gap: int = 24,
) -> list[LayoutRegion]:
    """Calculate region coordinates from a layout direction and optional weights.

    Args:
        direction: Layout pattern name.
        weights: Content weight ratios (e.g. [0.4, 0.6]). Auto-derived if None.
        canvas_w, canvas_h: Canvas dimensions.
        margin: Outer margin from canvas edges.
        gap: Spacing between adjacent regions.

    Returns:
        List of LayoutRegion objects with absolute pixel coordinates.
    """
    if direction == "horizontal":
        return _horizontal_split(weights or [0.5, 0.5], canvas_w, canvas_h, margin, gap)
    elif direction == "vertical":
        return _vertical_split(weights or [0.5, 0.5], canvas_w, canvas_h, margin, gap)
    elif direction == "sidebar_left":
        return _horizontal_split([0.28, 0.72], canvas_w, canvas_h, margin, gap)
    elif direction == "sidebar_right":
        return _horizontal_split([0.72, 0.28], canvas_w, canvas_h, margin, gap)
    elif direction == "golden_ratio":
        return _golden_ratio_split(canvas_w, canvas_h, margin, gap)
    elif direction == "centered":
        return _centered_layout(weights[0] if weights else 0.6, canvas_w, canvas_h, margin)
    elif direction == "grid_2x2":
        return _grid_layout(2, 2, canvas_w, canvas_h, margin, gap)
    elif direction == "top_title_body":
        return _vertical_split([0.18, 0.82], canvas_w, canvas_h, margin, gap)
    else:
        # Fallback: single full region
        return [LayoutRegion(
            x=margin, y=margin,
            w=canvas_w - 2 * margin, h=canvas_h - 2 * margin,
            role="body",
        )]


def _horizontal_split(
    weights: list[float],
    canvas_w: int, canvas_h: int,
    margin: int, gap: int,
) -> list[LayoutRegion]:
    """Left-to-right split. weights=[0.3, 0.7] → left 30%, right 70%."""
    inner_w = canvas_w - 2 * margin
    inner_h = canvas_h - 2 * margin
    total_weight = sum(weights)

    regions = []
    x = margin
    for i, w in enumerate(weights):
        is_last = (i == len(weights) - 1)
        region_w = int(inner_w * w / total_weight) - (0 if is_last else gap // 2)
        if not is_last:
            region_w = max(region_w, 100)  # Min width
        regions.append(LayoutRegion(
            x=x, y=margin, w=region_w, h=inner_h,
            role=_role_for_index(i, len(weights)),
        ))
        x += region_w + gap

    return regions


def _vertical_split(
    weights: list[float],
    canvas_w: int, canvas_h: int,
    margin: int, gap: int,
) -> list[LayoutRegion]:
    """Top-to-bottom split."""
    inner_w = canvas_w - 2 * margin
    inner_h = canvas_h - 2 * margin
    total_weight = sum(weights)

    regions = []
    y = margin
    for i, w in enumerate(weights):
        is_last = (i == len(weights) - 1)
        region_h = int(inner_h * w / total_weight) - (0 if is_last else gap // 2)
        if not is_last:
            region_h = max(region_h, 80)
        regions.append(LayoutRegion(
            x=margin, y=y, w=inner_w, h=region_h,
            role=_role_for_index(i, len(weights)),
        ))
        y += region_h + gap

    return regions


def _golden_ratio_split(
    canvas_w: int, canvas_h: int,
    margin: int, gap: int,
) -> list[LayoutRegion]:
    """Golden ratio (φ ≈ 1.618) horizontal split — larger region first."""
    phi = 1.618
    return _horizontal_split([phi, 1.0], canvas_w, canvas_h, margin, gap)


def _centered_layout(
    content_ratio: float,
    canvas_w: int, canvas_h: int,
    margin: int,
) -> list[LayoutRegion]:
    """Single centered content block occupying content_ratio of the canvas."""
    inner_w = canvas_w - 2 * margin
    inner_h = canvas_h - 2 * margin
    cw = int(inner_w * content_ratio)
    ch = int(inner_h * content_ratio)
    cx = margin + (inner_w - cw) // 2
    cy = margin + (inner_h - ch) // 2
    return [LayoutRegion(x=cx, y=cy, w=cw, h=ch, role="body")]


def _grid_layout(
    rows: int, cols: int,
    canvas_w: int, canvas_h: int,
    margin: int, gap: int,
) -> list[LayoutRegion]:
    """Uniform grid layout."""
    inner_w = canvas_w - 2 * margin
    inner_h = canvas_h - 2 * margin
    cell_w = (inner_w - (cols - 1) * gap) // cols
    cell_h = (inner_h - (rows - 1) * gap) // rows

    regions = []
    for row in range(rows):
        for col in range(cols):
            regions.append(LayoutRegion(
                x=margin + col * (cell_w + gap),
                y=margin + row * (cell_h + gap),
                w=cell_w, h=cell_h,
                role="body",
            ))
    return regions


def _role_for_index(i: int, total: int) -> str:
    """Assign a semantic role based on position in the sequence."""
    if total == 1:
        return "body"
    if i == 0:
        return "primary"
    elif i == total - 1:
        return "secondary"
    return "body"


# ---------------------------------------------------------------------------
# SVG assembly helpers (free track)
# ---------------------------------------------------------------------------


def render_region_rect(region: LayoutRegion, fill: str = "none", stroke: str = "", rx: int = 8) -> str:
    """Render a LayoutRegion as an SVG <rect> element."""
    stroke_attr = f' stroke="{stroke}" stroke-width="1"' if stroke else ""
    return f'<rect x="{region.x}" y="{region.y}" width="{region.w}" height="{region.h}" rx="{rx}" fill="{fill}"{stroke_attr}/>'


def render_region_text(
    region: LayoutRegion,
    text: str,
    font_size: int = 20,
    fill: str = "#ffffff",
    font_family: str = "sans-serif",
    text_anchor: str = "start",
    dy: int = 0,
) -> str:
    """Render text inside a LayoutRegion."""
    if text_anchor == "middle":
        x = region.x + region.w // 2
        y = region.y + region.h // 2 + dy
    else:
        x = region.content_x
        y = region.content_y + font_size + dy

    return (
        f'<text x="{x}" y="{y}" font-family="{font_family}" font-size="{font_size}" '
        f'fill="{fill}" text-anchor="{text_anchor}">{_escape_xml(text)}</text>'
    )


def render_region_image(region: LayoutRegion, base64_data_uri: str, img_id: str = "img-region") -> str:
    """Render a base64 image inside a LayoutRegion (cover-fit)."""
    return (
        f'<image x="{region.x}" y="{region.y}" width="{region.w}" height="{region.h}" '
        f'preserveAspectRatio="xMidYMid slice" href="{_escape_xml(base64_data_uri)}" id="{img_id}"/>'
    )


def _escape_xml(text: str) -> str:
    """Escape special XML characters."""
    return text.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;").replace('"', "&quot;")
