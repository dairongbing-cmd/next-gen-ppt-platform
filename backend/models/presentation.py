"""Pydantic models for presentation requests and responses."""

from pydantic import BaseModel, Field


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
