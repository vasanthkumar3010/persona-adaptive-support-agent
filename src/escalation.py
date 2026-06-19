"""
escalation.py
--------------
Configurable escalation logic. Escalates to a human agent when:
  1. No relevant chunks were retrieved at all.
  2. Top retrieval confidence is below CONFIDENCE_THRESHOLD.
  3. The message contains billing/legal/account-sensitive keywords.
  4. The same user has sent >= MAX_TURNS_BEFORE_ESCALATION messages in the
     session while still flagged as a "Frustrated User".
All thresholds are defined in EscalationConfig and can be overridden when
constructing the EscalationEngine (e.g. from environment variables or a
config file), per the assignment's "configurable" requirement.
"""

from dataclasses import dataclass, field
from typing import List

from .rag_pipeline import RetrievedChunk

SENSITIVE_KEYWORDS = [
    "refund", "chargeback", "unauthorized charge", "fraud", "lawsuit", "legal",
    "gdpr", "data deletion request", "subpoena", "compromised", "hacked",
    "delete my account permanently", "sue", "data breach", "cancel enterprise",
    "ssn", "social security", "credit card number",
]


@dataclass
class EscalationConfig:
    confidence_threshold: float = 0.45
    max_low_confidence_in_a_row: int = 2
    max_frustrated_turns: int = 3
    sensitive_keywords: List[str] = field(default_factory=lambda: SENSITIVE_KEYWORDS)


@dataclass
class EscalationDecision:
    escalate: bool
    reasons: List[str]


class EscalationEngine:
    def __init__(self, config: EscalationConfig = None):
        self.config = config or EscalationConfig()

    def evaluate(self, user_message: str, persona: str, retrieved_chunks: List[RetrievedChunk],
                 turn_count_for_session: int, consecutive_low_confidence: int) -> EscalationDecision:
        reasons = []
        text_lower = user_message.lower()

        if not retrieved_chunks:
            reasons.append("No relevant information found in the knowledge base.")

        top_score = retrieved_chunks[0].score if retrieved_chunks else 0.0
        if retrieved_chunks and top_score < self.config.confidence_threshold:
            reasons.append(
                f"Retrieval confidence too low ({top_score:.2f} < "
                f"{self.config.confidence_threshold})."
            )

        matched_sensitive = [kw for kw in self.config.sensitive_keywords if kw in text_lower]
        if matched_sensitive:
            reasons.append(
                f"Message contains billing/legal/account-sensitive terms: {', '.join(matched_sensitive)}."
            )

        if persona == "Frustrated User" and turn_count_for_session >= self.config.max_frustrated_turns:
            reasons.append(
                f"User has remained in a Frustrated state for {turn_count_for_session} turns "
                "without resolution."
            )

        if consecutive_low_confidence >= self.config.max_low_confidence_in_a_row:
            reasons.append(
                f"{consecutive_low_confidence} consecutive low-confidence retrievals; "
                "the knowledge base likely cannot resolve this issue."
            )

        return EscalationDecision(escalate=len(reasons) > 0, reasons=reasons)
