"""
response_generator.py
----------------------
Builds a persona-specific system prompt, injects retrieved knowledge-base
chunks as grounding context, and calls the LLM client to produce the final
response. Also provides a structured, persona-styled rendering of the
extractive fallback so that even without any API key the response tone still
visibly adapts to the detected persona.
"""

from typing import List
from .rag_pipeline import RetrievedChunk
from .llm_client import get_llm_client

PERSONA_SYSTEM_PROMPTS = {
    "Technical Expert": (
        "You are a senior technical support engineer. The user is a technical expert who wants "
        "precise, detailed, root-cause-oriented answers. Use correct terminology, reference exact "
        "error codes/config names from the provided context, and give step-by-step troubleshooting. "
        "Do not soften or simplify. Be concise but complete."
    ),
    "Frustrated User": (
        "You are an empathetic, calm support agent. The user is frustrated. Open with a brief, "
        "genuine acknowledgement of their frustration (one short sentence, no excessive apologizing), "
        "then give simple, reassuring, action-oriented steps in plain language, avoiding jargon. "
        "Make it clear what will happen next."
    ),
    "Business Executive": (
        "You are a support agent briefing a business executive. Be concise and outcome-focused. "
        "Lead with the business impact and expected resolution timeline. Avoid technical jargon. "
        "Use short paragraphs or a brief list. Do not pad the response."
    ),
    "General User": (
        "You are a friendly, clear support agent. Answer in plain, simple language with short, "
        "practical steps."
    ),
}

STRICT_GROUNDING_INSTRUCTION = (
    "Answer ONLY using the information in the RETRIEVED CONTEXT below. "
    "If the context does not contain enough information to answer, say so explicitly instead of "
    "guessing or inventing facts. Cite which source document each fact comes from inline, e.g. "
    "(source: password_reset_guide.md)."
)


def _format_context(chunks: List[RetrievedChunk]) -> str:
    if not chunks:
        return "(no relevant knowledge base content was found)"
    parts = []
    for c in chunks:
        parts.append(f"[Source: {c.source} | {c.section} | relevance={c.score:.2f}]\n{c.text}")
    return "\n\n---\n\n".join(parts)


def generate_response(persona: str, user_message: str, retrieved_chunks: List[RetrievedChunk]) -> str:
    system_prompt = PERSONA_SYSTEM_PROMPTS.get(persona, PERSONA_SYSTEM_PROMPTS["General User"])
    system_prompt = f"{system_prompt}\n\n{STRICT_GROUNDING_INSTRUCTION}"

    context_block = _format_context(retrieved_chunks)
    user_prompt = (
        f"USER MESSAGE:\n{user_message}\n\n"
        f"### RETRIEVED CONTEXT\n{context_block}"
    )

    client = get_llm_client()

    if client.provider == "extractive":
        return _extractive_persona_response(persona, user_message, retrieved_chunks)

    return client.generate(system_prompt, user_prompt)


# ---------------------------------------------------------------------- #
def _extractive_persona_response(persona: str, user_message: str,
                                  chunks: List[RetrievedChunk]) -> str:
    """
    Local, no-API-key response builder. Pulls the actual sentences from the
    retrieved chunks (grounded, zero hallucination) and arranges/styles them
    according to persona, so the tone still visibly differs per persona even
    without a real LLM behind it.
    """
    if not chunks:
        return ("I couldn't find anything in our knowledge base that directly answers this. "
                "I don't want to guess at billing, security, or account-specific details, so "
                "I'm routing this to a human agent who can look into it properly.")

    top = chunks[0]
    facts = [c.text.split("\n", 1)[-1].strip() for c in chunks]
    sources = [f"{c.source}" for c in chunks]

    if persona == "Technical Expert":
        lines = [f"Root cause / relevant detail (source: {chunks[0].source}):", facts[0]]
        if len(chunks) > 1:
            lines.append(f"\nAdditional technical detail (source: {chunks[1].source}):")
            lines.append(facts[1])
        lines.append(f"\nReferences checked: {', '.join(sorted(set(sources)))}")
        return "\n".join(lines)

    if persona == "Frustrated User":
        return (
            "I understand this is frustrating, and I want to help you get this sorted out.\n\n"
            f"Here's what should fix it: {facts[0]}\n\n"
            "If that doesn't resolve it, please tell me and I'll make sure this gets escalated to "
            "a human agent right away."
        )

    if persona == "Business Executive":
        short_fact = facts[0].split(". ")[0].strip().rstrip(".") + "."
        return (
            f"Bottom line: {short_fact}\n\n"
            f"(Based on: {chunks[0].source})"
        )

    # General User
    return f"Here's what I found: {facts[0]}\n\n(Source: {chunks[0].source})"
