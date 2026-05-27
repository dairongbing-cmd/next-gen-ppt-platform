"""Core state machine engine for the multi-phase HITL presentation pipeline.

Manages the full lifecycle of a presentation generation session:
  Phase 0 (input normalization) → Phase 1 (strategist) → HITL intercept
  → Phase 2 (page-by-page streaming) → Phase 3 (quality gate + compile)

Sessions are stored in-memory. Each HITL intercept uses an asyncio.Event
so the SSE generator can block without polling.
"""

from __future__ import annotations

import asyncio
import logging
import uuid
from datetime import datetime, timezone

from models.presentation import (
    SessionPhase,
    DesignSpec,
    PresentationSession,
    CreateSessionRequest,
    OutlineConfirmRequest,
)

logger = logging.getLogger("ppt-platform.state_machine")

# ---------------------------------------------------------------------------
# In-memory session store
# ---------------------------------------------------------------------------

_sessions: dict[str, PresentationSession] = {}
_hitl_events: dict[str, asyncio.Event] = {}

# Valid forward transitions (strict — no skipping, no going backward)
_VALID_TRANSITIONS: dict[SessionPhase, SessionPhase] = {
    SessionPhase.phase_0_input: SessionPhase.phase_1_strategy,
    SessionPhase.phase_1_strategy: SessionPhase.hitl_waiting,
    SessionPhase.hitl_waiting: SessionPhase.phase_2_streaming,
    SessionPhase.phase_2_streaming: SessionPhase.phase_3_compiling,
    SessionPhase.phase_3_compiling: SessionPhase.complete,
}


# ---------------------------------------------------------------------------
# Session lifecycle
# ---------------------------------------------------------------------------


def create_session(req: CreateSessionRequest) -> PresentationSession:
    """Create a new presentation session and enter Phase 0."""
    session_id = uuid.uuid4().hex[:12]
    session = PresentationSession(
        session_id=session_id,
        phase=SessionPhase.phase_0_input,
        raw_input=req.prompt,
        content_provider=req.content_provider,
        content_api_key=req.content_api_key,
        content_model=req.content_model,
        vision_provider=req.vision_provider,
        vision_api_key=req.vision_api_key,
        pexels_api_key=req.pexels_api_key,
        pixabay_api_key=req.pixabay_api_key,
        language=req.language,
        tone=req.tone,
        design_spec=DesignSpec(
            page_count=req.n_slides,
            visual_style="magazine",
            image_behavior=req.image_mode,
        ),
        total_slides=req.n_slides,
        created_at=datetime.now(timezone.utc).isoformat(),
    )
    _sessions[session_id] = session
    _hitl_events[session_id] = asyncio.Event()
    logger.info(f"Session {session_id} created — entering Phase 0")
    return session


def get_session(session_id: str) -> PresentationSession | None:
    """Retrieve a session by ID. Returns None if not found."""
    return _sessions.get(session_id)


def transition_to(session_id: str, target: SessionPhase) -> PresentationSession:
    """Advance a session to the target phase.

    Raises ValueError if the transition is invalid or the session is missing.
    On transition into error phase, sets the hitl_event to unblock any waiter.
    """
    session = _sessions.get(session_id)
    if session is None:
        raise ValueError(f"Session not found: {session_id}")

    current = session.phase

    # Terminal states cannot transition
    if current in (SessionPhase.complete, SessionPhase.error):
        raise ValueError(f"Session {session_id} is in terminal state {current.value}")

    # Error is always a valid target from any non-terminal state
    if target == SessionPhase.error:
        session.phase = target
        _signal_hitl(session_id)  # Unblock any waiting coroutine
        logger.warning(f"Session {session_id}: {current.value} → error")
        return session

    # Validate forward transition
    expected_next = _VALID_TRANSITIONS.get(current)
    if target != expected_next:
        raise ValueError(
            f"Invalid transition for session {session_id}: "
            f"{current.value} → {target.value} (expected → {expected_next.value if expected_next else 'terminal'})"
        )

    session.phase = target
    logger.info(f"Session {session_id}: {current.value} → {target.value}")

    # On entering hitl_waiting, ensure the event is clear (not yet signaled)
    if target == SessionPhase.hitl_waiting:
        _hitl_events[session_id].clear()

    return session


def set_error(session_id: str, message: str) -> PresentationSession:
    """Transition a session to error state with a message."""
    session = _sessions.get(session_id)
    if session:
        session.error_message = message
    return transition_to(session_id, SessionPhase.error)


# ---------------------------------------------------------------------------
# HITL (Human-in-the-Loop) intercept
# ---------------------------------------------------------------------------


async def wait_for_confirmation(session_id: str, timeout_s: float = 600.0) -> bool:
    """Block until the user confirms or timeout expires.

    Returns True if confirmed, False on timeout.
    """
    event = _hitl_events.get(session_id)
    if event is None:
        return False

    try:
        await asyncio.wait_for(event.wait(), timeout=timeout_s)
        session = _sessions.get(session_id)
        return session is not None and session.phase == SessionPhase.phase_2_streaming
    except asyncio.TimeoutError:
        logger.warning(f"Session {session_id}: HITL confirmation timed out after {timeout_s}s")
        set_error(session_id, "Confirmation timed out — user did not respond within 10 minutes")
        return False


def confirm_session(req: OutlineConfirmRequest) -> PresentationSession:
    """Handle HITL confirmation: apply modified outline + design spec, advance to Phase 2.

    Raises ValueError if the session is not in hitl_waiting phase.
    """
    session = _sessions.get(req.session_id)
    if session is None:
        raise ValueError(f"Session not found: {req.session_id}")

    if session.phase != SessionPhase.hitl_waiting:
        raise ValueError(
            f"Session {req.session_id} is in {session.phase.value}, not hitl_waiting"
        )

    session.outline = req.outline
    session.design_spec = req.design_spec
    session.total_slides = len(req.outline.get("slides", []))
    session.slides_rendered = 0
    session.slide_svgs.clear()
    session.image_pools.clear()
    session.image_pipeline_state.clear()
    session.page_hashes.clear()

    transition_to(req.session_id, SessionPhase.phase_2_streaming)
    _signal_hitl(req.session_id)
    return session


def reject_session(session_id: str, reason: str = "User rejected the outline") -> PresentationSession:
    """User rejected the outline — transition to error with reason."""
    session = _sessions.get(session_id)
    if session is None:
        raise ValueError(f"Session not found: {session_id}")
    set_error(session_id, reason)
    _signal_hitl(session_id)
    return session


def _signal_hitl(session_id: str) -> None:
    """Signal the HITL event to unblock any waiting coroutine."""
    event = _hitl_events.get(session_id)
    if event:
        event.set()


# ---------------------------------------------------------------------------
# Phase 2: streaming slide-by-slide helpers
# ---------------------------------------------------------------------------


def record_slide_rendered(session_id: str, page_index: int, svg_content: str) -> None:
    """Record a completed slide SVG in the session."""
    session = _sessions.get(session_id)
    if session is None:
        return
    session.slide_svgs[page_index] = svg_content
    session.slides_rendered = max(session.slides_rendered, page_index + 1)


def cache_image_candidates(session_id: str, page_index: int, candidates: list) -> None:
    """Cache the 10 raw image candidates in session.image_pools (Task 3)."""
    session = _sessions.get(session_id)
    if session is None:
        return
    serializable = []
    for c in candidates:
        serializable.append({
            "url": getattr(c, "download_url", getattr(c, "url", "")),
            "thumb_url": getattr(c, "thumb_url", ""),
            "provider": getattr(c, "provider", ""),
            "width": getattr(c, "width", 0),
            "height": getattr(c, "height", 0),
            "title": getattr(c, "title", "")[:120],
            "clip_score": getattr(c, "clip_score", None),
        })
    session.image_pools[page_index] = serializable
    session.image_pipeline_state[page_index] = "searching"


def set_pipeline_state(session_id: str, page_index: int, state: str) -> None:
    """Update the per-page image pipeline stage."""
    session = _sessions.get(session_id)
    if session is None:
        return
    session.image_pipeline_state[page_index] = state


def get_cached_candidates(session_id: str, page_index: int) -> list[dict]:
    """Retrieve raw image candidates for a slide (for manual replacement UI)."""
    session = _sessions.get(session_id)
    if session is None:
        return []
    return session.image_pools.get(page_index, [])


def set_page_hash(session_id: str, page_index: int, svg_content: str) -> str:
    """Compute and store a SHA256 hash of the SVG for incremental hot-update detection."""
    import hashlib
    session = _sessions.get(session_id)
    if session is None:
        return ""
    h = hashlib.sha256(svg_content.encode()).hexdigest()[:16]
    session.page_hashes[page_index] = h
    return h


def get_page_hash(session_id: str, page_index: int) -> str:
    """Retrieve the stored hash for a page."""
    session = _sessions.get(session_id)
    if session is None:
        return ""
    return session.page_hashes.get(page_index, "")


# ---------------------------------------------------------------------------
# Session cleanup
# ---------------------------------------------------------------------------


def delete_session(session_id: str) -> bool:
    """Remove a session and its HITL event from memory."""
    existed = _sessions.pop(session_id, None) is not None
    _hitl_events.pop(session_id, None)
    if existed:
        logger.info(f"Session {session_id} deleted")
    return existed


def active_session_count() -> int:
    """Return the number of in-memory sessions (for monitoring)."""
    return len(_sessions)
