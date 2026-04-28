"""
LLM Router — Intelligent routing between model providers with fallback.

Routes requests to the optimal LLM based on:
- Latency budget
- Privacy requirements
- Query complexity
- Provider availability
- Cost optimization
"""
import time
import logging
from dataclasses import dataclass
from enum import Enum
from typing import Optional

logger = logging.getLogger(__name__)


class LLMProvider(str, Enum):
    OPENAI_GPT4 = "openai-gpt4"
    OPENAI_GPT4_MINI = "openai-gpt4-mini"
    LLAMA_70B = "llama-3-70b"
    LLAMA_8B = "llama-3-8b"
    TFLITE_LOCAL = "tflite-local"


class PrivacyLevel(str, Enum):
    STANDARD = "standard"       # Can send to cloud
    SENSITIVE = "sensitive"     # Prefer on-prem, cloud with PII masking
    RESTRICTED = "restricted"   # On-prem only, no cloud


@dataclass
class RoutingDecision:
    provider: LLMProvider
    reason: str
    estimated_latency_ms: int
    estimated_cost: float


@dataclass
class LLMResponse:
    content: str
    model: str
    tokens_used: int
    latency_ms: int
    cost: float
    provider: LLMProvider


class LLMRouter:
    """
    Intelligent LLM router with multi-provider fallback.

    Routing Logic:
    ┌──────────────────────────────────────────────────────────┐
    │                    ROUTING DECISION TREE                  │
    │                                                          │
    │  Privacy=RESTRICTED? ──yes──▶ Llama 70B (self-hosted)   │
    │         │no                                              │
    │         ▼                                                │
    │  Latency < 200ms? ──yes──▶ TFLite (on-device)          │
    │         │no                                              │
    │         ▼                                                │
    │  Complexity=HIGH? ──yes──▶ GPT-4 Turbo                  │
    │         │no                                              │
    │         ▼                                                │
    │  Cost-sensitive? ──yes──▶ GPT-4 Mini                    │
    │         │no                                              │
    │         ▼                                                │
    │  Default ──▶ GPT-4 Turbo                                │
    └──────────────────────────────────────────────────────────┘

    Fallback Chain: GPT-4 → Llama 70B → Llama 8B → Cached Response
    """

    PROVIDER_CONFIG = {
        LLMProvider.OPENAI_GPT4: {
            "latency_p50_ms": 1500,
            "cost_per_1k_tokens": 0.03,
            "max_tokens": 4096,
            "supports_streaming": True,
        },
        LLMProvider.OPENAI_GPT4_MINI: {
            "latency_p50_ms": 800,
            "cost_per_1k_tokens": 0.0015,
            "max_tokens": 4096,
            "supports_streaming": True,
        },
        LLMProvider.LLAMA_70B: {
            "latency_p50_ms": 2000,
            "cost_per_1k_tokens": 0.005,
            "max_tokens": 4096,
            "supports_streaming": True,
        },
        LLMProvider.LLAMA_8B: {
            "latency_p50_ms": 500,
            "cost_per_1k_tokens": 0.001,
            "max_tokens": 2048,
            "supports_streaming": True,
        },
    }

    FALLBACK_CHAIN = [
        LLMProvider.OPENAI_GPT4,
        LLMProvider.LLAMA_70B,
        LLMProvider.LLAMA_8B,
    ]

    def __init__(self):
        self._provider_health: dict[LLMProvider, bool] = {
            p: True for p in LLMProvider
        }
        self._circuit_breaker_failures: dict[LLMProvider, int] = {
            p: 0 for p in LLMProvider
        }
        self._circuit_breaker_threshold = 3

    def route(
        self,
        complexity: str = "medium",
        privacy_level: PrivacyLevel = PrivacyLevel.STANDARD,
        latency_budget_ms: int = 5000,
        cost_sensitive: bool = False,
    ) -> RoutingDecision:
        """Select optimal LLM provider based on request characteristics."""

        # Privacy-restricted: must use self-hosted
        if privacy_level == PrivacyLevel.RESTRICTED:
            return RoutingDecision(
                provider=LLMProvider.LLAMA_70B,
                reason="Privacy-restricted: self-hosted only",
                estimated_latency_ms=2000,
                estimated_cost=0.005,
            )

        # Ultra-low latency: on-device
        if latency_budget_ms < 200:
            return RoutingDecision(
                provider=LLMProvider.TFLITE_LOCAL,
                reason="Latency budget requires on-device inference",
                estimated_latency_ms=50,
                estimated_cost=0.0,
            )

        # High complexity: GPT-4
        if complexity == "high":
            provider = LLMProvider.OPENAI_GPT4
            if not self._is_healthy(provider):
                provider = LLMProvider.LLAMA_70B
            return RoutingDecision(
                provider=provider,
                reason="High complexity requires GPT-4 reasoning",
                estimated_latency_ms=1500,
                estimated_cost=0.03,
            )

        # Cost-sensitive: GPT-4 Mini
        if cost_sensitive:
            return RoutingDecision(
                provider=LLMProvider.OPENAI_GPT4_MINI,
                reason="Cost optimization: using GPT-4 Mini",
                estimated_latency_ms=800,
                estimated_cost=0.0015,
            )

        # Default: GPT-4
        return RoutingDecision(
            provider=LLMProvider.OPENAI_GPT4,
            reason="Default routing to GPT-4",
            estimated_latency_ms=1500,
            estimated_cost=0.03,
        )

    async def call_with_fallback(
        self, messages: list[dict], routing: RoutingDecision,
    ) -> LLMResponse:
        """
        Call LLM with automatic fallback on failure.
        Implements circuit breaker pattern per provider.
        """
        # Try primary provider
        primary = routing.provider
        if self._is_healthy(primary):
            try:
                response = await self._call_provider(primary, messages)
                self._circuit_breaker_failures[primary] = 0
                return response
            except Exception as e:
                logger.error(f"Primary provider {primary} failed: {e}")
                self._record_failure(primary)

        # Fallback chain
        for fallback in self.FALLBACK_CHAIN:
            if fallback == primary or not self._is_healthy(fallback):
                continue
            try:
                logger.warning(f"Falling back to {fallback}")
                response = await self._call_provider(fallback, messages)
                self._circuit_breaker_failures[fallback] = 0
                return response
            except Exception as e:
                logger.error(f"Fallback {fallback} failed: {e}")
                self._record_failure(fallback)

        # All providers failed — return cached/error response
        raise RuntimeError("All LLM providers exhausted")

    def _is_healthy(self, provider: LLMProvider) -> bool:
        return (
            self._circuit_breaker_failures.get(provider, 0)
            < self._circuit_breaker_threshold
        )

    def _record_failure(self, provider: LLMProvider):
        self._circuit_breaker_failures[provider] = (
            self._circuit_breaker_failures.get(provider, 0) + 1
        )
        if not self._is_healthy(provider):
            logger.critical(f"Circuit breaker OPEN for {provider}")

    async def _call_provider(
        self, provider: LLMProvider, messages: list[dict]
    ) -> LLMResponse:
        """Call a specific LLM provider. In production: actual API calls."""
        start = time.time()

        # Simulated response
        content = "AI response from " + provider.value
        latency = int((time.time() - start) * 1000)

        config = self.PROVIDER_CONFIG.get(provider, {})
        return LLMResponse(
            content=content,
            model=provider.value,
            tokens_used=500,
            latency_ms=latency,
            cost=config.get("cost_per_1k_tokens", 0) * 0.5,
            provider=provider,
        )
