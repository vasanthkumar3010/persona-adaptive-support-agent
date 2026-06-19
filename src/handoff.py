"""
handoff.py
----------
Builds a structured JSON handoff summary for human agents when escalation
is triggered, per the assignment's specified schema.
"""

import json
from dataclasses import asdict, dataclass, field
from typing import List, Dict, Any

from .rag_pipeline import RetrievedChunk


@dataclass
class HandoffSummary:
    persona: str
    issue: str
    conversation_history: List[Dict[str, str]]
    documents_used: List[str]
    attempted_steps: List[str]
    escalation_reasons: List[str]
    recommendation: str

    def to_json(self, indent: int = 2) -> str:
        return json.dumps(asdict(self), indent=indent)


def build_handoff_summary(persona: str, issue: str, conversation_history: List[Dict[str, str]],
                           retrieved_chunks: List[RetrievedChunk], attempted_steps: List[str],
                           escalation_reasons: List[str]) -> HandoffSummary:
    documents_used = sorted({c.source for c in retrieved_chunks}) if retrieved_chunks else []

    recommendation = _build_recommendation(persona, escalation_reasons, documents_used)

    return HandoffSummary(
        persona=persona,
        issue=issue,
        conversation_history=conversation_history,
        documents_used=documents_used,
        attempted_steps=attempted_steps,
        escalation_reasons=escalation_reasons,
        recommendation=recommendation,
    )


def _build_recommendation(persona: str, reasons: List[str], documents_used: List[str]) -> str:
    joined_reasons = " ".join(reasons).lower()

    if "sensitive" in joined_reasons or "billing" in joined_reasons or "legal" in joined_reasons:
        return ("Route to Billing/Security/Legal specialist team; do not attempt to resolve "
                "account-sensitive details via the automated agent.")
    if "no relevant information" in joined_reasons or "confidence too low" in joined_reasons:
        return ("Knowledge base does not adequately cover this issue. Investigate manually and, "
                "if resolved, consider adding a new support article to close this gap.")
    if persona == "Frustrated User":
        return ("Prioritize a fast, empathetic human response; user has already experienced "
                "repeated friction. Consider proactive follow-up after resolution.")
    if not documents_used:
        return "No knowledge base sources were used; treat as a fresh investigation."
    return "Review the retrieved sources and conversation history, then continue from where the agent left off."
