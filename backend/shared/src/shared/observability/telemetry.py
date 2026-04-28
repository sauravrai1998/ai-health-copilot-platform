"""
Observability — OpenTelemetry tracing, structured logging, and Prometheus metrics.
Shared across all backend microservices.
"""
import logging
import time
from contextlib import asynccontextmanager
from functools import wraps
from typing import Any, Callable, Optional

from pydantic import BaseModel


# ============================================================
# Structured Logging
# ============================================================

class StructuredLogger:
    """
    JSON structured logger for ELK/Loki ingestion.

    All log entries include:
    - service_name: which microservice
    - correlation_id: request trace ID (from X-Request-ID header)
    - patient_id: for HIPAA audit trail (masked in non-audit logs)
    - timestamp: ISO 8601
    - level: INFO/WARNING/ERROR/CRITICAL

    PII Masking: patient_id is truncated to last 4 chars in non-audit logs.
    Full IDs only in audit-specific log streams.
    """

    def __init__(self, service_name: str):
        self.service_name = service_name
        self.logger = logging.getLogger(service_name)

    def info(self, message: str, **kwargs):
        self.logger.info(message, extra=self._build_extra(kwargs))

    def warning(self, message: str, **kwargs):
        self.logger.warning(message, extra=self._build_extra(kwargs))

    def error(self, message: str, **kwargs):
        self.logger.error(message, extra=self._build_extra(kwargs))

    def audit(self, action: str, resource_type: str, resource_id: str, **kwargs):
        """Audit-specific log entry — not PII-masked."""
        self.logger.info(
            f"AUDIT: {action} on {resource_type}/{resource_id}",
            extra={
                "service": self.service_name,
                "audit": True,
                "action": action,
                "resource_type": resource_type,
                "resource_id": resource_id,
                **kwargs,
            },
        )

    def _build_extra(self, kwargs: dict) -> dict:
        extra = {"service": self.service_name}
        # Mask patient_id in non-audit logs
        if "patient_id" in kwargs:
            pid = kwargs["patient_id"]
            extra["patient_id_masked"] = f"***{pid[-4:]}" if len(pid) > 4 else "***"
        extra.update({k: v for k, v in kwargs.items() if k != "patient_id"})
        return extra


# ============================================================
# Distributed Tracing
# ============================================================

class TracingMiddleware:
    """
    OpenTelemetry tracing middleware for FastAPI.

    Creates spans for:
    - HTTP requests (auto-instrumented)
    - Database queries (via SQLAlchemy instrumentation)
    - Kafka produce/consume (via kafka instrumentation)
    - LLM API calls (custom spans)
    - RAG retrieval (custom spans)

    Exports to: Grafana Tempo via OTLP gRPC
    """

    def __init__(self, service_name: str, otel_endpoint: str):
        self.service_name = service_name
        self.otel_endpoint = otel_endpoint

    def setup(self):
        """Initialize OpenTelemetry SDK."""
        # In production:
        # from opentelemetry import trace
        # from opentelemetry.sdk.trace import TracerProvider
        # from opentelemetry.exporter.otlp.proto.grpc.trace_exporter import OTLPSpanExporter
        #
        # provider = TracerProvider(resource=Resource.create({"service.name": self.service_name}))
        # provider.add_span_processor(BatchSpanProcessor(OTLPSpanExporter(endpoint=self.otel_endpoint)))
        # trace.set_tracer_provider(provider)
        pass

    @staticmethod
    def trace_llm_call(model: str, prompt_tokens: int):
        """Create a custom span for LLM API calls."""
        # In production:
        # tracer = trace.get_tracer(__name__)
        # with tracer.start_as_current_span("llm.call") as span:
        #     span.set_attribute("llm.model", model)
        #     span.set_attribute("llm.prompt_tokens", prompt_tokens)
        pass


# ============================================================
# Prometheus Metrics
# ============================================================

class MetricsCollector:
    """
    Prometheus metrics for service health and business KPIs.

    Standard metrics:
    - http_requests_total (counter)
    - http_request_duration_seconds (histogram)
    - http_request_size_bytes (histogram)

    Business metrics:
    - triage_sessions_total (counter, by urgency_level)
    - triage_latency_seconds (histogram)
    - ai_confidence_score (histogram)
    - medication_interactions_detected (counter, by severity)
    - sync_operations_total (counter, by status)

    SLI metrics:
    - error_rate (derived from http_requests_total)
    - p99_latency (derived from http_request_duration_seconds)
    """

    def __init__(self, service_name: str):
        self.service_name = service_name
        self._counters: dict[str, int] = {}
        self._histograms: dict[str, list[float]] = {}

    def increment(self, name: str, labels: Optional[dict] = None, value: int = 1):
        key = self._key(name, labels)
        self._counters[key] = self._counters.get(key, 0) + value

    def observe(self, name: str, value: float, labels: Optional[dict] = None):
        key = self._key(name, labels)
        if key not in self._histograms:
            self._histograms[key] = []
        self._histograms[key].append(value)

    def _key(self, name: str, labels: Optional[dict]) -> str:
        label_str = ",".join(f"{k}={v}" for k, v in sorted((labels or {}).items()))
        return f"{name}{{{label_str}}}"


# ============================================================
# Circuit Breaker
# ============================================================

class CircuitBreaker:
    """
    Circuit breaker for external service calls (LLM APIs, databases).

    States: CLOSED → OPEN → HALF_OPEN → CLOSED

    CLOSED:    Normal operation. Failures tracked.
    OPEN:      Failures exceeded threshold. All calls rejected immediately.
               After timeout, transitions to HALF_OPEN.
    HALF_OPEN: Single call allowed. Success → CLOSED, Failure → OPEN.
    """

    def __init__(
        self,
        name: str,
        failure_threshold: int = 5,
        recovery_timeout: float = 30.0,  # seconds
        half_open_max_calls: int = 1,
    ):
        self.name = name
        self.failure_threshold = failure_threshold
        self.recovery_timeout = recovery_timeout
        self.half_open_max_calls = half_open_max_calls

        self._state = "closed"
        self._failure_count = 0
        self._last_failure_time = 0.0
        self._half_open_calls = 0

    @property
    def state(self) -> str:
        if self._state == "open":
            if time.time() - self._last_failure_time > self.recovery_timeout:
                self._state = "half_open"
                self._half_open_calls = 0
        return self._state

    async def call(self, func: Callable, *args, **kwargs) -> Any:
        """Execute function through circuit breaker."""
        current_state = self.state

        if current_state == "open":
            raise CircuitBreakerOpenError(
                f"Circuit breaker '{self.name}' is OPEN. "
                f"Retry after {self.recovery_timeout}s."
            )

        if current_state == "half_open" and self._half_open_calls >= self.half_open_max_calls:
            raise CircuitBreakerOpenError(
                f"Circuit breaker '{self.name}' is HALF_OPEN, max calls reached."
            )

        try:
            if current_state == "half_open":
                self._half_open_calls += 1

            result = await func(*args, **kwargs)

            # Success: reset
            self._failure_count = 0
            self._state = "closed"
            return result

        except Exception as e:
            self._failure_count += 1
            self._last_failure_time = time.time()

            if self._failure_count >= self.failure_threshold:
                self._state = "open"
                logging.error(
                    f"Circuit breaker '{self.name}' OPENED after "
                    f"{self._failure_count} failures"
                )

            raise


class CircuitBreakerOpenError(Exception):
    pass
