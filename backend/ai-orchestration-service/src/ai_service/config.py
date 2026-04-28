"""
AI Service configuration — environment-based settings with validation.
"""
from typing import Optional
from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    """
    Configuration for AI Orchestration Service.
    All values sourced from environment variables (12-factor app compliance).
    """

    # Service
    service_name: str = "ai-orchestration-service"
    service_port: int = 8004
    debug: bool = False

    # Database
    database_url: str = "postgresql+asyncpg://user:pass@localhost:5432/ai_db"

    # Redis
    redis_url: str = "redis://localhost:6379/0"

    # Kafka
    kafka_bootstrap_servers: str = "localhost:9092"
    kafka_consumer_group: str = "ai-orchestration"

    # LLM Providers
    primary_llm_provider: str = "openai"  # openai | llama
    openai_api_key: Optional[str] = None
    openai_model: str = "gpt-4-turbo"
    openai_temperature: float = 0.3  # Low temperature for medical accuracy
    openai_max_tokens: int = 2048

    # Fallback LLM (self-hosted Llama)
    fallback_llm_provider: str = "llama"
    llama_endpoint: str = "http://llama-service:8080/v1"
    llama_model: str = "llama-3-70b-instruct"

    # RAG Configuration
    embedding_model: str = "text-embedding-3-small"
    vector_db_url: str = "postgresql+asyncpg://user:pass@localhost:5432/ai_db"
    rag_top_k: int = 5
    rag_similarity_threshold: float = 0.75
    rag_reranking_enabled: bool = True

    # Safety Guardrails
    confidence_threshold_display: float = 0.7
    confidence_threshold_escalate: float = 0.5
    max_triage_turns: int = 10
    hallucination_check_enabled: bool = True
    emergency_keywords: list[str] = [
        "chest pain", "difficulty breathing", "severe bleeding",
        "loss of consciousness", "stroke symptoms", "suicidal",
        "anaphylaxis", "seizure", "severe allergic reaction",
    ]

    # Rate Limiting
    max_triage_sessions_per_hour: int = 10
    max_ai_requests_per_minute: int = 30

    # Observability
    otel_endpoint: str = "http://otel-collector:4317"
    log_level: str = "INFO"

    class Config:
        env_prefix = "AI_"
        env_file = ".env"
