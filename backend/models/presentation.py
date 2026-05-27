"""Pydantic models for presentation requests, responses, and state machine sessions."""

from enum import Enum
from datetime import datetime
from pydantic import BaseModel, Field


# ---------------------------------------------------------------------------
# State machine phase enum
# ---------------------------------------------------------------------------


class SessionPhase(str, Enum):
    phase_0_input = "phase_0_input"         # Normalizing source input → Markdown
    phase_1_strategy = "phase_1_strategy"   # Strategist LLM → outline + design params
    hitl_waiting = "hitl_waiting"           # Blocked — waiting for user confirmation
    phase_2_streaming = "phase_2_streaming" # Page-by-page SSE generation active
    phase_3_compiling = "phase_3_compiling" # SVG quality gate + DrawingML compile
    complete = "complete"
    error = "error"


# ---------------------------------------------------------------------------
# Design specification (8 core parameters from Phase 1 Strategist)
# ---------------------------------------------------------------------------


class DesignSpec(BaseModel):
    """Eight design parameters locked at Phase 1, enforced throughout Phase 2."""
    canvas_ratio: str = Field(
        default="16:9",
        description="Slide aspect ratio (16:9, 4:3, 16:10)",
    )
    page_count: int = Field(default=6, ge=1, le=30)
    target_audience: str = Field(
        default="通用",
        description="Target audience description",
    )
    visual_style: str = Field(
        default="magazine",
        description="Visual style: magazine, swiss, glassmorphism, brutalist",
    )
    color_scheme: dict = Field(
        default_factory=lambda: {
            "primary": "#1A1A2E",
            "secondary": "#E2E8F0",
            "accent": "#3B82F6",
        },
        description="60-30-10 color rule: primary (60%), secondary (30%), accent (10%)",
    )
    icon_library: str = Field(
        default="lucide",
        description="Icon library preference: lucide, material, custom",
    )
    typography_trend: str = Field(
        default="sans-serif",
        description="Typography direction: sans-serif, serif, mono, mixed",
    )
    image_behavior: str = Field(
        default="ai_smart",
        description="Image sourcing: ai_smart, gallery_direct, no_image",
    )


# ---------------------------------------------------------------------------
# Presentation session (state machine core record)
# ---------------------------------------------------------------------------


class PresentationSession(BaseModel):
    """In-memory session tracking the full lifecycle of one presentation generation."""
    session_id: str
    phase: SessionPhase = SessionPhase.phase_0_input

    # Phase 0: normalized input
    raw_input: str = ""
    normalized_markdown: str = ""

    # Phase 1: strategist output
    outline: dict | None = None
    design_spec: DesignSpec | None = None

    # Phase 2: streaming progress
    slides_rendered: int = 0
    total_slides: int = 0
    slide_svgs: dict[int, str] = Field(default_factory=dict)  # page_index → svg_content

    # Image pipeline per-page state (Task 3)
    image_pools: dict[int, list[dict]] = Field(
        default_factory=dict,
        description="page_index → raw 10 candidates from stock search (pre-CLIP/Vision)",
    )
    image_pipeline_state: dict[int, str] = Field(
        default_factory=dict,
        description="page_index → pipeline stage: searching / clip_scoring / vision_selecting / done / failed",
    )
    page_hashes: dict[int, str] = Field(
        default_factory=dict,
        description="page_index → SHA256 hash of the current SVG for incremental hot-update detection",
    )

    # Phase 3: compilation result
    pptx_path: str | None = None

    # Metadata
    created_at: str = ""
    error_message: str = ""

    # API keys (carried through pipeline stages)
    content_provider: str = "claude"
    content_api_key: str = ""
    content_model: str = ""
    vision_provider: str = "claude"
    vision_api_key: str = ""
    pexels_api_key: str = ""
    pixabay_api_key: str = ""
    language: str = "zh-CN"
    tone: str = "professional"


# ---------------------------------------------------------------------------
# API request / response models
# ---------------------------------------------------------------------------


class CreateSessionRequest(BaseModel):
    """Phase 0 entry: create a new presentation session."""
    prompt: str = Field(default="", max_length=5000)
    n_slides: int = Field(default=6, ge=1, le=30)
    language: str = Field(default="zh-CN")
    tone: str = Field(default="professional")

    content_provider: str = Field(default="claude")
    content_api_key: str = Field(default="")
    content_model: str = Field(default="")

    image_mode: str = Field(default="ai_smart")
    pexels_api_key: str = Field(default="")
    pixabay_api_key: str = Field(default="")
    vision_provider: str = Field(default="claude")
    vision_api_key: str = Field(default="")


class OutlineConfirmRequest(BaseModel):
    """HITL intercept: user confirms (and optionally modifies) the outline + design spec."""
    session_id: str
    outline: dict  # Full outline JSON — may contain user modifications
    design_spec: DesignSpec  # 8 design parameters — may contain user modifications


class SlideImageReplaceRequest(BaseModel):
    """Manual image replacement for a single slide (Task 3)."""
    page_index: int = Field(ge=0)
    image_url: str


class SessionStatusResponse(BaseModel):
    """Lightweight status poll response."""
    session_id: str
    phase: SessionPhase
    slides_rendered: int = 0
    total_slides: int = 0
    error_message: str = ""


# ---------------------------------------------------------------------------
# Legacy models (kept for backward compatibility during migration)
# ---------------------------------------------------------------------------


class GeneratePresentationRequest(BaseModel):
    prompt: str = Field(
        default="",
        description="Topic or prompt for the presentation content",
        max_length=5000,
    )
    n_slides: int = Field(default=6, ge=1, le=30, description="Number of slides to generate")
    style: str = Field(
        default="magazine",
        description="Design style: magazine, swiss, glassmorphism, brutalist",
    )
    language: str = Field(default="zh-CN", description="Presentation language")
    tone: str = Field(
        default="professional",
        description="Tone: professional, casual, educational, sales_pitch",
    )
    image_mode: str = Field(
        default="ai_smart",
        description="Image sourcing: ai_smart (full CLIP+Vision pipeline), gallery_direct (first search result, no AI), no_image (no images)",
    )
    include_title_slide: bool = Field(default=True)

    # Content LLM provider
    content_provider: str = Field(
        default="claude",
        description="Content generation LLM: claude, openai, deepseek, qwen, zhipu",
    )
    content_api_key: str = Field(default="", description="API key for the content LLM provider")
    content_model: str = Field(default="", description="Model override for content LLM (empty = use default)")

    # Image pipeline
    pexels_api_key: str = Field(default="", description="Pexels API key")
    pixabay_api_key: str = Field(default="", description="Pixabay API key")
    vision_provider: str = Field(default="claude", description="Vision LLM provider for image selection")
    vision_api_key: str = Field(default="", description="API key for vision LLM provider")

    # API key overrides (legacy)
    anthropic_api_key: str | None = Field(default=None, description="Anthropic API key override")


class PresentationResponse(BaseModel):
    id: str
    title: str
    n_slides: int
    pptx_path: str | None = None
    status: str
