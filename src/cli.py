#!/usr/bin/env python3
"""
cli.py
------
Interactive command-line chatbot for the Persona-Adaptive Customer Support
Agent. Displays: user message, detected persona, retrieved sources,
generated response, and escalation status for every turn, as required.

Usage:
    python main.py
    python main.py --rebuild-index
"""

import argparse
import os
import sys

# Allow running as `python main.py` from project root
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from src.agent import SupportAgent
from src.escalation import EscalationConfig

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA_DIR = os.path.join(ROOT, "data")
INDEX_DIR = os.path.join(ROOT, ".index")

DIVIDER = "-" * 70


def print_turn(result):
    pr = result.persona_result
    print(f"\n{DIVIDER}")
    print(f"Detected Persona : {pr.persona}  (confidence: {pr.confidence})")
    if pr.matched_signals:
        print(f"Signals          : {', '.join(str(s) for s in pr.matched_signals[:4])}")

    print(f"\nRetrieved Sources:")
    if result.retrieved_chunks:
        for c in result.retrieved_chunks:
            print(f"  - {c.source} | {c.section} (relevance: {c.score:.2f})")
    else:
        print("  (none found)")

    print(f"\nAgent Response:\n{result.response_text}")

    print(f"\nEscalation Status: {'ESCALATED' if result.escalation_decision.escalate else 'Not escalated'}")
    if result.escalation_decision.escalate:
        print("Reasons:")
        for r in result.escalation_decision.reasons:
            print(f"  - {r}")
        print("\nHuman Handoff Summary:")
        print(result.handoff_summary.to_json())
    print(DIVIDER)


def main():
    parser = argparse.ArgumentParser(description="Persona-Adaptive Customer Support Agent CLI")
    parser.add_argument("--rebuild-index", action="store_true",
                         help="Force a rebuild of the knowledge base vector index.")
    parser.add_argument("--confidence-threshold", type=float, default=0.45,
                         help="Minimum retrieval confidence before escalating (default 0.45).")
    args = parser.parse_args()

    if args.rebuild_index and os.path.exists(INDEX_DIR):
        import shutil
        shutil.rmtree(INDEX_DIR)

    print("Booting Persona-Adaptive Customer Support Agent ...")
    print(f"Knowledge base: {DATA_DIR}")
    config = EscalationConfig(confidence_threshold=args.confidence_threshold)
    agent = SupportAgent(data_dir=DATA_DIR, index_dir=INDEX_DIR, escalation_config=config)
    print("Ready. Type your message below ('reset' to start a new session, 'exit' to quit).\n")

    while True:
        try:
            user_input = input("You> ").strip()
        except (EOFError, KeyboardInterrupt):
            print("\nGoodbye.")
            break

        if not user_input:
            continue
        if user_input.lower() in ("exit", "quit"):
            print("Goodbye.")
            break
        if user_input.lower() == "reset":
            agent.reset_session()
            print("Session reset.\n")
            continue

        result = agent.handle_message(user_input)
        print_turn(result)


if __name__ == "__main__":
    main()
