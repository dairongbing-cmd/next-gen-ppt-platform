"""SSE (Server-Sent Events) wire-format models, replicating presenton's pattern."""

import json
from pydantic import BaseModel


class SSEResponse(BaseModel):
    event: str
    data: str

    def to_string(self) -> str:
        return f"event: {self.event}\ndata: {self.data}\n\n"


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
