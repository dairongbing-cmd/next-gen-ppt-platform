"""SSE (Server-Sent Events) wire-format models.

Covers both legacy single-shot events and the new state-machine-driven
multi-phase protocol introduced in REFACTOR_SPEC_V2.
"""

from __future__ import annotations

import json
from pydantic import BaseModel


# ---------------------------------------------------------------------------
# Base SSE envelope
# ---------------------------------------------------------------------------


class SSEResponse(BaseModel):
    event: str
    data: str

    def to_string(self) -> str:
        return f"event: {self.event}\ndata: {self.data}\n\n"


# ---------------------------------------------------------------------------
# Legacy event types (kept for backward compat)
# ---------------------------------------------------------------------------


class SSEStatusResponse(BaseModel):
    status: str

    def to_string(self) -> str:
        return SSEResponse(
            event="response",
            data=json.dumps({"type": "status", "status": self.status}, ensure_ascii=False),
        ).to_string()


class SSESlideChunk(BaseModel):
    slide_index: int
    total_slides: int
    svg_content: str | None = None
    slide_title: str | None = None

    def to_string(self) -> str:
        return SSEResponse(
            event="response",
            data=json.dumps(
                {
                    "type": "slide_chunk",
                    "slide_index": self.slide_index,
                    "total_slides": self.total_slides,
                    "svg_content": self.svg_content,
                    "slide_title": self.slide_title,
                },
                ensure_ascii=False,
            ),
        ).to_string()


class SSELogChunk(BaseModel):
    message: str
    level: str = "info"

    def to_string(self) -> str:
        return SSEResponse(
            event="response",
            data=json.dumps(
                {"type": "log", "message": self.message, "level": self.level},
                ensure_ascii=False,
            ),
        ).to_string()


class SSEErrorResponse(BaseModel):
    detail: str

    def to_string(self) -> str:
        return SSEResponse(
            event="response",
            data=json.dumps({"type": "error", "detail": self.detail}, ensure_ascii=False),
        ).to_string()


class SSECompleteResponse(BaseModel):
    pptx_url: str | None = None
    slide_count: int = 0

    def to_string(self) -> str:
        return SSEResponse(
            event="response",
            data=json.dumps(
                {"type": "complete", "pptx_url": self.pptx_url, "slide_count": self.slide_count},
                ensure_ascii=False,
            ),
        ).to_string()


# ---------------------------------------------------------------------------
# V2 state-machine event types (REFACTOR_SPEC_V2)
# ---------------------------------------------------------------------------


class SSEOutlineReady(BaseModel):
    """Phase 1 complete — outline + 8 design params ready for HITL review."""
    session_id: str
    outline: dict
    design_spec: dict  # Serialized DesignSpec
    total_slides: int

    def to_string(self) -> str:
        return SSEResponse(
            event="response",
            data=json.dumps(
                {
                    "type": "outline_ready",
                    "session_id": self.session_id,
                    "outline": self.outline,
                    "design_spec": self.design_spec,
                    "total_slides": self.total_slides,
                },
                ensure_ascii=False,
            ),
        ).to_string()


class SSEAwaitingConfirmation(BaseModel):
    """HITL intercept active — backend paused, waiting for user action."""
    session_id: str
    message: str = "Please review the outline and design parameters before proceeding."

    def to_string(self) -> str:
        return SSEResponse(
            event="response",
            data=json.dumps(
                {
                    "type": "awaiting_confirmation",
                    "session_id": self.session_id,
                    "message": self.message,
                },
                ensure_ascii=False,
            ),
        ).to_string()


class SSESlidePageComplete(BaseModel):
    """Single slide fully rendered — includes image pipeline status."""
    session_id: str
    page_index: int          # 0-based
    total_pages: int
    slide_title: str
    svg_content: str
    layout_type: str = ""
    image_status: str = ""   # "full_bleed", "inline", "card", "skipped", "failed"

    def to_string(self) -> str:
        return SSEResponse(
            event="response",
            data=json.dumps(
                {
                    "type": "slide_page_complete",
                    "session_id": self.session_id,
                    "page_index": self.page_index,
                    "total_pages": self.total_pages,
                    "slide_title": self.slide_title,
                    "svg_content": self.svg_content,
                    "layout_type": self.layout_type,
                    "image_status": self.image_status,
                },
                ensure_ascii=False,
            ),
        ).to_string()


class SSEImagePoolFetched(BaseModel):
    """Stage 1 of image pipeline: 10 candidates retrieved from stock libraries."""
    session_id: str
    page_index: int
    candidates: list[dict]  # [{url, thumb_url, provider, width, height, title}, ...]
    total_found: int

    def to_string(self) -> str:
        return SSEResponse(
            event="response",
            data=json.dumps(
                {
                    "type": "image_pool_fetched",
                    "session_id": self.session_id,
                    "page_index": self.page_index,
                    "candidates": self.candidates,
                    "total_found": self.total_found,
                },
                ensure_ascii=False,
            ),
        ).to_string()


class SSEClipScored(BaseModel):
    """Stage 2 of image pipeline: CLIP-ViT-B-32 has scored and selected top 3."""
    session_id: str
    page_index: int
    top3: list[dict]  # [{url, thumb_url, clip_score, provider, title}, ...]

    def to_string(self) -> str:
        return SSEResponse(
            event="response",
            data=json.dumps(
                {
                    "type": "clip_scored",
                    "session_id": self.session_id,
                    "page_index": self.page_index,
                    "top3": self.top3,
                },
                ensure_ascii=False,
            ),
        ).to_string()


class SSEVisionFinalist(BaseModel):
    """Stage 3 of image pipeline: Vision LLM has selected the winner."""
    session_id: str
    page_index: int
    winner: dict  # {url, clip_score, provider, title, vision_reasoning}
    runner_up_urls: list[str] = []

    def to_string(self) -> str:
        return SSEResponse(
            event="response",
            data=json.dumps(
                {
                    "type": "vision_finalist",
                    "session_id": self.session_id,
                    "page_index": self.page_index,
                    "winner": self.winner,
                    "runner_up_urls": self.runner_up_urls,
                },
                ensure_ascii=False,
            ),
        ).to_string()
