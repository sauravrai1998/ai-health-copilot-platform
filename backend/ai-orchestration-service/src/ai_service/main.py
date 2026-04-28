"""
AI Orchestration Service — FastAPI application entry point.
Central service for all AI/LLM features: triage, medication intelligence,
wellness coaching, and lab interpretation.
"""
import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from ai_service.api.routes import router as ai_router
from ai_service.config import Settings

logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Application lifecycle: startup and shutdown hooks."""
    settings = Settings()

    # Initialize connections
    logger.info("Starting AI Orchestration Service...")
    logger.info(f"Primary LLM: {settings.primary_llm_provider}")
    logger.info(f"Fallback LLM: {settings.fallback_llm_provider}")

    # In production: initialize DB pool, Kafka producer, Redis, LLM clients
    yield

    # Cleanup
    logger.info("Shutting down AI Orchestration Service...")


app = FastAPI(
    title="AI Health Copilot — Orchestration Service",
    description=(
        "Intelligent healthcare AI service providing symptom triage, "
        "medication intelligence, wellness coaching, and lab interpretation. "
        "Implements RAG-based medical knowledge retrieval with multi-layer "
        "safety guardrails."
    ),
    version="1.0.0",
    lifespan=lifespan,
    docs_url="/ai/docs",
    redoc_url="/ai/redoc",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # Restricted in production via API Gateway
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(ai_router, prefix="/ai")


@app.get("/ai/health")
async def health_check():
    """Kubernetes liveness/readiness probe."""
    return {
        "status": "healthy",
        "service": "ai-orchestration",
        "version": "1.0.0",
    }
