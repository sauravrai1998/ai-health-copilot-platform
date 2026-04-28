# ============================================================
# AI Orchestration Service — Multi-stage Docker build
# ============================================================
# Stage 1: Dependencies (cached layer)
# Stage 2: Application (changes frequently)
# Result: ~150MB image (slim Python base)
# ============================================================

FROM python:3.12-slim AS base

# Security: non-root user
RUN groupadd -r appuser && useradd -r -g appuser -d /app appuser

WORKDIR /app

# Install system dependencies (cached layer)
RUN apt-get update && apt-get install -y --no-install-recommends \
    curl \
    && rm -rf /var/lib/apt/lists/*

# ============================================================
# Stage 1: Install Python dependencies
# ============================================================
FROM base AS dependencies

COPY pyproject.toml ./

# Install dependencies (this layer is cached unless pyproject.toml changes)
RUN pip install --no-cache-dir --upgrade pip && \
    pip install --no-cache-dir -e ".[dev]" 2>/dev/null || \
    pip install --no-cache-dir \
    fastapi==0.115.0 \
    uvicorn==0.32.0 \
    pydantic==2.10.0 \
    pydantic-settings==2.6.0 \
    asyncpg==0.30.0 \
    redis==5.2.0 \
    aiokafka==0.11.0 \
    openai==1.57.0 \
    langchain==0.3.10 \
    langchain-openai==0.2.12 \
    httpx==0.28.0 \
    PyJWT==2.10.0 \
    cryptography==44.0.0

# ============================================================
# Stage 2: Application code
# ============================================================
FROM dependencies AS app

# Copy application code
COPY src/ ./src/

# Switch to non-root user
USER appuser

# Health check
HEALTHCHECK --interval=30s --timeout=5s --start-period=10s --retries=3 \
    CMD curl -f http://localhost:8004/ai/health || exit 1

# Expose port
EXPOSE 8004

# Run with uvicorn
# Workers: 2 * CPU cores + 1 (gunicorn recommendation)
# In production: use gunicorn with uvicorn workers
CMD ["uvicorn", "ai_service.main:app", \
     "--host", "0.0.0.0", \
     "--port", "8004", \
     "--workers", "4", \
     "--loop", "uvloop", \
     "--http", "httptools", \
     "--access-log", \
     "--log-level", "info"]
