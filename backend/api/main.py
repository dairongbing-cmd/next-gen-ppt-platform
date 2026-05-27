"""FastAPI application factory."""

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from api.lifespan import app_lifespan
from api.v1.presentations import router as presentations_router

app = FastAPI(
    title="Next-Gen AI PPT Platform",
    description="Streaming API for AI-driven presentation generation with native DrawingML export",
    version="0.1.0",
    lifespan=app_lifespan,
)

# CORS: wide open for local dev; tighten in production
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Mount v1 routers
app.include_router(presentations_router)


@app.get("/health")
async def health_check():
    return {"status": "ok", "version": "0.1.0"}
