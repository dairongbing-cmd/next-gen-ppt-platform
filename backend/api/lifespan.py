"""Application lifespan: startup and shutdown logic."""

import logging
from contextlib import asynccontextmanager
from fastapi import FastAPI

logger = logging.getLogger("ppt-platform")


@asynccontextmanager
async def app_lifespan(app: FastAPI):
    logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(name)s: %(message)s")
    logger.info("PPT Platform backend starting up")

    # Preload CLIP model at startup (non-blocking, loads in background)
    try:
        from services.image_processor import preload_clip_model
        import asyncio
        asyncio.create_task(preload_clip_model())
        logger.info("CLIP model preload initiated (background)")
    except Exception as exc:
        logger.warning(f"CLIP preload skipped: {exc}")

    yield
    logger.info("PPT Platform backend shutting down")
