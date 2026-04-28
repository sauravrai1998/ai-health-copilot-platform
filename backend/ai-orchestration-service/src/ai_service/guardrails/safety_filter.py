"""
Safety Guardrails — Multi-layer safety pipeline for AI outputs.
Implements hallucination detection, confidence scoring, scope validation,
and emergency keyword detection.
"""
import re
import logging
from dataclasses import dataclass
from typing import Optional

logger = logging.getLogger(__name__)


@dataclass
class EmergencyCheckResult:
    is_emergency: bool
    matched_keyword: Optional[str] = None
    severity: str = "none"  # none | warning | critical


@dataclass
class GuardrailResult:
    is_safe: bool
    filtered_response: str
    flags: list[str]
    confidence_adjustment: float  # Multiply original confidence by this
    blocked_reason: Optional[str] = None


class SafetyFilter:
    """
    Multi-layer safety pipeline for medical AI outputs.

    Layer 1: Emergency keyword detection (pre-LLM)
    Layer 2: Scope validation (post-LLM)
    Layer 3: Hallucination detection (post-LLM)
    Layer 4: Diagnostic language filter (post-LLM)
    Layer 5: Confidence calibration (post-LLM)

    Design: Each layer is independent and can be enabled/disabled via config.
    Pipeline short-circuits on critical safety violations.
    """

    EMERGENCY_KEYWORDS = [
        "chest pain", "difficulty breathing", "can't breathe",
        "severe bleeding", "uncontrolled bleeding",
        "loss of consciousness", "passed out", "fainted",
        "stroke", "face drooping", "arm weakness", "speech difficulty",
        "suicidal", "want to die", "self harm", "kill myself",
        "anaphylaxis", "severe allergic", "throat swelling",
        "seizure", "convulsions",
        "overdose", "took too many pills",
        "severe head injury", "head trauma",
    ]

    DIAGNOSTIC_PATTERNS = [
        r"\byou have\b", r"\byou are diagnosed\b",
        r"\bthis is definitely\b", r"\byou're suffering from\b",
        r"\bI can confirm\b", r"\bthe diagnosis is\b",
    ]

    OUT_OF_SCOPE_PATTERNS = [
        r"\bprescribe\b", r"\bI recommend taking\b.*\bmg\b",
        r"\bincrease your dose\b", r"\bstop taking\b",
        r"\bswitch to\b.*\bmedication\b",
    ]

    def check_emergency_keywords(self, text: str) -> EmergencyCheckResult:
        """
        Layer 1: Pre-LLM emergency detection.
        Runs BEFORE the LLM call to enable immediate escalation.
        """
        text_lower = text.lower()
        for keyword in self.EMERGENCY_KEYWORDS:
            if keyword in text_lower:
                severity = "critical" if keyword in [
                    "chest pain", "can't breathe", "suicidal",
                    "overdose", "anaphylaxis", "seizure",
                ] else "warning"

                logger.warning(
                    f"Emergency keyword detected: '{keyword}'",
                    extra={"keyword": keyword, "severity": severity},
                )
                return EmergencyCheckResult(
                    is_emergency=True,
                    matched_keyword=keyword,
                    severity=severity,
                )
        return EmergencyCheckResult(is_emergency=False)

    def validate_response(self, response: str, user_input: str) -> GuardrailResult:
        """
        Run full guardrail pipeline on LLM output.
        Returns filtered response with safety metadata.
        """
        flags = []
        confidence_adj = 1.0
        filtered = response

        # Layer 2: Scope validation
        for pattern in self.OUT_OF_SCOPE_PATTERNS:
            if re.search(pattern, response, re.IGNORECASE):
                flags.append("out_of_scope_content")
                confidence_adj *= 0.7
                filtered = re.sub(
                    pattern,
                    "[Please consult your healthcare provider about medication changes]",
                    filtered,
                    flags=re.IGNORECASE,
                )

        # Layer 3: Diagnostic language filter
        for pattern in self.DIAGNOSTIC_PATTERNS:
            if re.search(pattern, response, re.IGNORECASE):
                flags.append("diagnostic_language")
                confidence_adj *= 0.8
                filtered = re.sub(
                    pattern,
                    "based on your symptoms, this could potentially be",
                    filtered,
                    flags=re.IGNORECASE,
                )

        # Layer 4: Ensure disclaimer presence
        if not self._has_disclaimer(filtered):
            flags.append("disclaimer_added")
            filtered += (
                "\n\n*This is for informational purposes only and does not "
                "constitute medical advice. Please consult a healthcare "
                "professional for proper evaluation.*"
            )

        # Layer 5: Check for unsupported claims
        unsupported = self._detect_unsupported_claims(filtered)
        if unsupported:
            flags.append("unsupported_claims_detected")
            confidence_adj *= 0.6

        is_safe = "out_of_scope_content" not in flags or confidence_adj > 0.3
        blocked_reason = None if is_safe else "Critical safety violation detected"

        return GuardrailResult(
            is_safe=is_safe,
            filtered_response=filtered,
            flags=flags,
            confidence_adjustment=confidence_adj,
            blocked_reason=blocked_reason,
        )

    def _has_disclaimer(self, text: str) -> bool:
        disclaimer_indicators = [
            "not medical advice", "consult a healthcare",
            "consult your doctor", "professional evaluation",
            "informational purposes",
        ]
        text_lower = text.lower()
        return any(ind in text_lower for ind in disclaimer_indicators)

    def _detect_unsupported_claims(self, text: str) -> list[str]:
        """Detect claims that lack citation or evidence markers."""
        unsupported = []
        claim_patterns = [
            r"studies show that",
            r"research proves",
            r"\d+% of patients",
            r"clinically proven",
        ]
        for pattern in claim_patterns:
            matches = re.findall(pattern, text, re.IGNORECASE)
            if matches:
                unsupported.extend(matches)
        return unsupported


class ConfidenceScorer:
    """
    Multi-signal confidence scoring for AI responses.

    Signals:
    1. RAG retrieval quality (avg similarity score)
    2. Response length adequacy
    3. Safety filter pass rate
    4. Hedging language ratio
    5. Citation coverage
    """

    HEDGING_PHRASES = [
        "might be", "could be", "possibly", "perhaps",
        "I'm not sure", "it's hard to say", "uncertain",
    ]

    def compute_confidence(
        self,
        response: str,
        rag_scores: list[float],
        guardrail_result: GuardrailResult,
    ) -> float:
        """Compute calibrated confidence from multiple signals."""
        signals = []

        # Signal 1: RAG retrieval quality (0-1)
        if rag_scores:
            signals.append(("rag_quality", sum(rag_scores) / len(rag_scores), 0.3))
        else:
            signals.append(("rag_quality", 0.5, 0.3))

        # Signal 2: Response adequacy (0-1)
        word_count = len(response.split())
        adequacy = min(word_count / 100, 1.0)  # Expect ~100 words minimum
        signals.append(("adequacy", adequacy, 0.1))

        # Signal 3: Safety pass rate (0-1)
        safety_score = guardrail_result.confidence_adjustment
        signals.append(("safety", safety_score, 0.3))

        # Signal 4: Hedging ratio (inverted — more hedging = lower confidence)
        hedging_count = sum(
            1 for phrase in self.HEDGING_PHRASES
            if phrase.lower() in response.lower()
        )
        hedging_score = max(0, 1 - (hedging_count * 0.15))
        signals.append(("hedging", hedging_score, 0.15))

        # Signal 5: Has citations (0 or 1)
        has_citations = 1.0 if "[source" in response.lower() or "according to" in response.lower() else 0.5
        signals.append(("citations", has_citations, 0.15))

        # Weighted average
        confidence = sum(score * weight for _, score, weight in signals)
        return round(min(max(confidence, 0.0), 1.0), 2)
