"""
persona_detector.py
--------------------
Classifies an incoming user message into one of three personas:
  - Technical Expert
  - Frustrated User
  - Business Executive
  - (default) General User  -> treated like a calm, non-technical end user

Approach: a transparent, rule-based scoring classifier using keyword/phrase
lexicons, punctuation/casing signals, and simple heuristics. This keeps the
agent fully explainable and free of API costs, and is described in the
README under "Persona Detection Strategy". The function also returns a
confidence score and the matched signals, which are surfaced in the CLI and
used (in combination with retrieval confidence) by the escalation logic.
"""

import re
from dataclasses import dataclass
from typing import Dict, List

PERSONAS = ["Technical Expert", "Frustrated User", "Business Executive", "General User"]

TECHNICAL_KEYWORDS = [
    "api", "token", "oauth", "endpoint", "webhook", "log", "logs", "error code",
    "status code", "401", "403", "429", "500", "stack trace", "json", "payload",
    "header", "authentication", "config", "configuration", "ssl", "certificate",
    "sdk", "request id", "rate limit", "schema", "regex", "debug", "exception",
    "curl", "http", "dns", "ip address", "integration", "sso", "saml",
]

FRUSTRATION_KEYWORDS = [
    "frustrated", "angry", "annoyed", "ridiculous", "unacceptable", "fed up",
    "tried everything", "nothing works", "still not working", "again", "still broken",
    "worst", "terrible", "horrible", "useless", "waste of time", "sick of",
    "please help", "urgent", "immediately", "asap", "now", "third time",
    "keeps happening", "every time", "no one is helping", "ignored",
]

EXECUTIVE_KEYWORDS = [
    "business impact", "operations", "revenue", "stakeholders", "executive",
    "leadership", "sla", "timeline", "deadline", "resolution time", "cost",
    "contract", "renewal", "board", "quarter", "roi", "downtime cost",
    "customers are affected", "company-wide", "enterprise-wide", "priority for us",
    "when will this be resolved", "impact on our business",
]


@dataclass
class PersonaResult:
    persona: str
    confidence: float
    scores: Dict[str, float]
    matched_signals: List[str]


def _keyword_score(text_lower: str, keywords: List[str]) -> (float, List[str]):
    matched = [kw for kw in keywords if kw in text_lower]
    # Diminishing returns: score grows with matches but saturates
    score = min(1.0, len(matched) * 0.28)
    return score, matched


def detect_persona(message: str) -> PersonaResult:
    text = message.strip()
    text_lower = text.lower()

    tech_score, tech_matches = _keyword_score(text_lower, TECHNICAL_KEYWORDS)
    frustration_score, frustration_matches = _keyword_score(text_lower, FRUSTRATION_KEYWORDS)
    exec_score, exec_matches = _keyword_score(text_lower, EXECUTIVE_KEYWORDS)

    # Heuristic boosts
    exclamations = text.count("!")
    if exclamations >= 1:
        frustration_score += min(0.3, exclamations * 0.15)
        if exclamations >= 1:
            frustration_matches.append(f"{exclamations} exclamation mark(s)")

    caps_words = re.findall(r"\b[A-Z]{3,}\b", text)
    if caps_words:
        frustration_score += 0.1
        frustration_matches.append(f"ALL-CAPS word(s): {', '.join(caps_words[:3])}")

    if re.search(r"\b(error|err)\s*[:#]?\s*\d{3}\b", text_lower) or re.search(r"\b\d{3}\b", text_lower):
        tech_score += 0.15
        tech_matches.append("numeric error code pattern")

    if "?" in text and ("when" in text_lower or "how long" in text_lower) and exec_score > 0:
        exec_score += 0.1

    scores = {
        "Technical Expert": round(min(tech_score, 1.0), 3),
        "Frustrated User": round(min(frustration_score, 1.0), 3),
        "Business Executive": round(min(exec_score, 1.0), 3),
    }

    best_persona = max(scores, key=scores.get)
    best_score = scores[best_persona]

    matched_map = {
        "Technical Expert": tech_matches,
        "Frustrated User": frustration_matches,
        "Business Executive": exec_matches,
    }

    # If nothing scored meaningfully, fall back to General User
    if best_score < 0.15:
        return PersonaResult(
            persona="General User",
            confidence=0.5,
            scores=scores,
            matched_signals=["No strong persona signals detected; using neutral default tone."],
        )

    return PersonaResult(
        persona=best_persona,
        confidence=round(best_score, 2),
        scores=scores,
        matched_signals=matched_map[best_persona],
    )


if __name__ == "__main__":
    samples = [
        "Can you explain the API authentication failure and provide error details?",
        "I've tried everything and nothing works!! This is RIDICULOUS.",
        "How does this issue impact operations and when will it be resolved?",
        "Hey, how do I change my email address?",
    ]
    for s in samples:
        result = detect_persona(s)
        print(f"\nMessage: {s}")
        print(f"Persona: {result.persona} (confidence={result.confidence})")
        print(f"Scores: {result.scores}")
        print(f"Signals: {result.matched_signals}")
