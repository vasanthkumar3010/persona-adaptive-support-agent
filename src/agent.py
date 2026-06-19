"""
agent.py
--------
Orchestrates the full pipeline for a single turn:
  user message -> persona detection -> retrieval -> response generation
  -> escalation check -> (optional) human handoff summary.

Also tracks lightweight per-session state (turn count, persona history,
consecutive low-confidence retrievals) needed by the escalation logic for
multi-turn conversation memory (bonus feature).
"""

import os
from dataclasses import dataclass, field
from typing import List, Dict, Any

from .persona_detector import detect_persona, PersonaResult
from .rag_pipeline import RagPipeline, RetrievedChunk
from .response_generator import generate_response
from .escalation import EscalationEngine, EscalationConfig, EscalationDecision
from .handoff import build_handoff_summary, HandoffSummary

TOP_K = int(os.environ.get("RAG_TOP_K", 4))


@dataclass
class TurnResult:
    user_message: str
    persona_result: PersonaResult
    retrieved_chunks: List[RetrievedChunk]
    response_text: str
    escalation_decision: EscalationDecision
    handoff_summary: HandoffSummary = None


@dataclass
class SessionState:
    history: List[Dict[str, str]] = field(default_factory=list)
    attempted_steps: List[str] = field(default_factory=list)
    frustrated_turn_count: int = 0
    consecutive_low_confidence: int = 0
    last_persona: str = None


class SupportAgent:
    def __init__(self, data_dir: str, index_dir: str, escalation_config: EscalationConfig = None):
        self.pipeline = RagPipeline(data_dir=data_dir, index_dir=index_dir)
        self.pipeline.build_index()
        self.escalation_engine = EscalationEngine(escalation_config)
        self.session = SessionState()

    def reset_session(self):
        self.session = SessionState()

    def handle_message(self, user_message: str) -> TurnResult:
        persona_result = detect_persona(user_message)
        persona = persona_result.persona

        if persona == "Frustrated User":
            self.session.frustrated_turn_count += 1
        else:
            self.session.frustrated_turn_count = 0
        self.session.last_persona = persona

        retrieved_chunks = self.pipeline.retrieve(user_message, top_k=TOP_K)

        top_score = retrieved_chunks[0].score if retrieved_chunks else 0.0
        if top_score < self.escalation_engine.config.confidence_threshold:
            self.session.consecutive_low_confidence += 1
        else:
            self.session.consecutive_low_confidence = 0

        escalation_decision = self.escalation_engine.evaluate(
            user_message=user_message,
            persona=persona,
            retrieved_chunks=retrieved_chunks,
            turn_count_for_session=self.session.frustrated_turn_count,
            consecutive_low_confidence=self.session.consecutive_low_confidence,
        )

        response_text = generate_response(persona, user_message, retrieved_chunks)

        self.session.history.append({"role": "user", "content": user_message})
        self.session.history.append({"role": "assistant", "content": response_text})
        self.session.attempted_steps.append(
            f"Retrieved {len(retrieved_chunks)} chunk(s) and generated a {persona}-styled response."
        )

        handoff_summary = None
        if escalation_decision.escalate:
            handoff_summary = build_handoff_summary(
                persona=persona,
                issue=user_message,
                conversation_history=self.session.history,
                retrieved_chunks=retrieved_chunks,
                attempted_steps=self.session.attempted_steps,
                escalation_reasons=escalation_decision.reasons,
            )

        return TurnResult(
            user_message=user_message,
            persona_result=persona_result,
            retrieved_chunks=retrieved_chunks,
            response_text=response_text,
            escalation_decision=escalation_decision,
            handoff_summary=handoff_summary,
        )
