# Persona-Adaptive Customer Support Agent

A command-line customer support agent that detects a user's persona
(Technical Expert, Frustrated User, or Business Executive), retrieves
grounded answers from a knowledge base using Retrieval-Augmented Generation
(RAG), adapts its tone to the detected persona, and escalates to a human
agent — with a structured handoff summary — when it can't safely resolve
the issue itself.

Domain: **SaaS product support** (auth, billing, mobile app, integrations,
security, SLAs, etc.)

---

## 1. Project Overview

The agent runs as an interactive CLI chat loop. For every message it:

1. Classifies the user's **persona** using a transparent, rule-based scorer.
2. **Retrieves** the most relevant chunks from a local vector index built
   over 15 knowledge base documents.
3. **Generates a response** whose tone, depth, and structure are adapted to
   the persona, grounded strictly in the retrieved text (no hallucination).
4. **Checks escalation criteria** (low confidence, missing info, sensitive
   topics, repeated frustration) and, if triggered, produces a structured
   **JSON handoff summary** for a human agent.

The whole pipeline runs **without any paid API key** by default (an
extractive, retrieval-only response mode), and can be upgraded to a real
LLM (OpenAI / Anthropic / Gemini / local Ollama) by setting one environment
variable.

---

## 2. Tech Stack

| Component        | Choice                                              | Version (approx.) |
|-------------------|------------------------------------------------------|--------------------|
| Language          | Python                                               | 3.11+ |
| Embeddings        | `sentence-transformers` (`all-MiniLM-L6-v2`)         | 3.0.1 |
| Vector database   | FAISS (`faiss-cpu`, `IndexFlatIP` cosine similarity) | 1.8.0 |
| PDF parsing       | `pypdf`                                              | 4.3.1 |
| LLM (pluggable)   | OpenAI / Anthropic / Gemini / Ollama / local extractive fallback | latest SDKs |
| UI                | Python CLI (`argparse`, `input()`)                  | stdlib |
| Persona detection | Custom rule-based keyword/heuristic classifier       | — |

No agent framework (LangChain/LangGraph/LlamaIndex) was used — the
orchestration (`src/agent.py`) is a small, explicit Python state machine.
This was a deliberate choice (see "Technical Design Decision" below).

---

## 3. Architecture

```
                 ┌────────────────────┐
   User Query ─▶│  Persona Detector   │  (rule-based scorer)
                 └─────────┬──────────┘
                           │ persona + confidence
                           ▼
                 ┌────────────────────┐
                 │   RAG Retrieval     │  (MiniLM embeddings + FAISS)
                 │  data/*.md/.txt/.pdf│
                 └─────────┬──────────┘
                           │ top-k chunks + similarity scores
                           ▼
                 ┌────────────────────┐
                 │ Response Generator  │  (persona-specific prompt,
                 │  (LLM or extractive)│   strictly grounded in chunks)
                 └─────────┬──────────┘
                           │ response text
                           ▼
                 ┌────────────────────┐
                 │  Escalation Check   │  (confidence / sensitive topic /
                 │                     │   repeated frustration rules)
                 └─────────┬──────────┘
                  escalate?│
              ┌────────────┴────────────┐
              │ No                      │ Yes
              ▼                         ▼
        Return response          Build structured JSON
        to user in CLI           Handoff Summary → "human agent"
```

Source layout:

```
persona_support_agent/
├── data/                          # 15 knowledge base documents (14 md/txt + 1 pdf)
├── src/
│   ├── document_loader.py         # loads + chunks .md/.txt/.pdf by "Section:" headers
│   ├── persona_detector.py        # rule-based persona classifier
│   ├── rag_pipeline.py            # embeddings + FAISS index + retrieval
│   ├── llm_client.py              # pluggable LLM client + extractive fallback
│   ├── response_generator.py      # persona-specific prompts / formatting
│   ├── escalation.py              # configurable escalation rules
│   ├── handoff.py                 # structured handoff JSON builder
│   ├── agent.py                   # orchestrator + session state
│   └── cli.py                     # interactive CLI
├── main.py                        # entry point
├── requirements.txt
├── .env.example
└── README.md
```

---

## 4. Persona Detection Strategy

**Method:** rule-based weighted keyword/heuristic scoring (not an LLM call),
chosen for full transparency, zero latency/cost, and ease of unit testing.

For each message, three independent scores are computed (0–1, saturating):

- **Technical Expert** — keyword lexicon (`api`, `token`, `oauth`, `endpoint`,
  `webhook`, `log`, `401/403/429/500`, `stack trace`, `sso`, etc.), boosted
  if a numeric HTTP-style error code pattern is detected.
- **Frustrated User** — keyword lexicon (`frustrated`, `tried everything`,
  `unacceptable`, `urgent`, `asap`, etc.), boosted by exclamation marks and
  ALL-CAPS words (common signals of emotional intensity).
- **Business Executive** — keyword lexicon (`business impact`, `operations`,
  `sla`, `timeline`, `stakeholders`, `roi`, etc.), boosted when the message
  asks a "when will this be resolved" / outcome-oriented question.

The persona with the highest score wins; if no score clears a minimum
threshold (0.15), the message is labeled **General User** and gets a
neutral, plain-language tone. The function returns the winning persona, a
confidence score, all three raw scores, and the specific matched signals —
all of which are shown in the CLI output for transparency.

This logic lives entirely in `src/persona_detector.py` and is fully unit
testable in isolation (`python -m src.persona_detector`).

---

## 5. RAG Pipeline Design

- **Chunking strategy:** Each knowledge base document is written with
  explicit `## Section: <name>` (Markdown) or `Section: <name>` (plain
  text) headers. `document_loader.py` splits on these markers, so every
  chunk corresponds to one self-contained topic with clean metadata
  (`source` = file name, `section` = heading name, plus page number for
  PDFs). This avoids the noisy/overlapping boundaries of naive fixed-size
  chunking and keeps each chunk focused enough to ground one specific claim.
- **Embedding model:** `sentence-transformers/all-MiniLM-L6-v2` — fast,
  free, runs entirely locally (no API key), 384-dim vectors, normalized to
  unit length.
- **Vector database:** FAISS `IndexFlatIP` (exact inner-product search over
  normalized vectors = cosine similarity). Chosen over IVF/HNSW because the
  corpus is small (tens of chunks); exact search is fast enough and removes
  any approximate-search tuning concerns for an assignment-scale KB.
- **Persistence:** the FAISS index and a pickled list of `Chunk` metadata are
  written to `.index/` so the embedding model only needs to run once; use
  `--rebuild-index` to force a refresh after editing `data/`.
- **Retrieval strategy:** top-k (default `k=4`, configurable via
  `RAG_TOP_K`) cosine-similarity search per query. The top hit's similarity
  score is used directly as the **retrieval confidence** signal consumed by
  the escalation logic.

---

## 6. Adaptive Response Generation

`response_generator.py` builds a persona-specific **system prompt**
(different tone instructions per persona) plus a strict grounding
instruction: *"Answer ONLY using the RETRIEVED CONTEXT; if it's
insufficient, say so."* This is sent to whichever LLM provider is
configured.

If no LLM API key is configured (`LLM_PROVIDER=extractive`, the default),
the agent uses a **local extractive fallback**: it never calls any model,
and instead pulls the literal sentences from the retrieved chunks and
arranges them per-persona (e.g., Technical Expert gets a "root cause +
additional detail + references" layout; Frustrated User gets an empathy
opener + simplified fix + escalation offer; Business Executive gets a single
"Bottom line" sentence). This guarantees **zero hallucination** and lets the
whole project run end-to-end with no internet/API key, while still visibly
demonstrating persona-adaptive styling.

---

## 7. Escalation Logic

Implemented in `escalation.py` via a configurable `EscalationConfig`
dataclass (thresholds can be overridden via constructor args or CLI flag).

Escalates to a human when **any** of the following are true:

| Trigger                                   | Default threshold |
|--------------------------------------------|--------------------|
| No chunks retrieved at all                 | n/a |
| Top retrieval similarity score too low     | `confidence_threshold = 0.45` |
| Message contains billing/legal/security-sensitive keywords (refund, chargeback, fraud, lawsuit, GDPR, compromised, etc.) | keyword match |
| User has stayed in "Frustrated User" persona for several consecutive turns | `max_frustrated_turns = 3` |
| Several consecutive low-confidence retrievals in the same session | `max_low_confidence_in_a_row = 2` |

Every escalation produces a list of human-readable `reasons`, which are
shown in the CLI and embedded in the handoff summary.

### Human Handoff Summary

`handoff.py` builds the required JSON structure:

```json
{
  "persona": "Frustrated User",
  "issue": "...",
  "conversation_history": [...],
  "documents_used": ["password_reset_guide.md"],
  "attempted_steps": [...],
  "escalation_reasons": [...],
  "recommendation": "..."
}
```

`recommendation` is generated by a small rule set (e.g. sensitive-topic
escalations are routed to "Billing/Security/Legal specialist team"; low
confidence escalations suggest "investigate manually, consider adding a new
article").

---

## 8. Setup Instructions

```bash
# 1. Clone and enter the project
git clone <your-repo-url>
cd persona_support_agent

# 2. Create a virtual environment (recommended)
python3 -m venv venv
source venv/bin/activate        # Windows: venv\Scripts\activate

# 3. Install dependencies
pip install -r requirements.txt

# 4. Copy the env template (optional — works with defaults out of the box)
cp .env.example .env

# 5. Run the CLI (first run downloads the MiniLM embedding model, ~90MB,
#    and builds the FAISS index — this requires an internet connection once)
python main.py

# To force a rebuild of the index after editing files in data/:
python main.py --rebuild-index
```

To use a real LLM instead of the local extractive fallback, edit `.env`:

```bash
LLM_PROVIDER=openai
OPENAI_API_KEY=sk-...
```

(or `anthropic` + `ANTHROPIC_API_KEY`, `gemini` + `GEMINI_API_KEY`, or
`ollama` with a local Ollama server running.)

---

## 9. Environment Variables

| Variable | Required? | Purpose |
|---|---|---|
| `LLM_PROVIDER` | No (defaults to `extractive`) | `openai` \| `anthropic` \| `gemini` \| `ollama` \| `extractive` |
| `OPENAI_API_KEY` | Only if `LLM_PROVIDER=openai` | OpenAI API key |
| `ANTHROPIC_API_KEY` | Only if `LLM_PROVIDER=anthropic` | Anthropic API key |
| `GEMINI_API_KEY` | Only if `LLM_PROVIDER=gemini` | Google Gemini API key |
| `OLLAMA_URL` / `OLLAMA_MODEL` | Only if `LLM_PROVIDER=ollama` | Local Ollama server URL / model name |
| `EMBEDDING_MODEL` | No | Override the sentence-transformers model name |
| `RAG_TOP_K` | No | Number of chunks retrieved per query (default 4) |

**No API keys are committed to this repository.** `.env` is git-ignored;
only `.env.example` (with empty values) is committed.

---

## 10. Example Queries

1. **Technical Expert:**
   `"I'm getting a 401 Unauthorized when calling /oauth/token, can you check the auth flow and tell me what to look at in the logs?"`
2. **Frustrated User:**
   `"I've tried resetting my password three times and the email never arrives, this is so frustrating!!"`
3. **Business Executive:**
   `"We're seeing a major slowdown — what's the business impact and when will it be resolved? We have an SLA."`
4. **Escalation (sensitive topic):**
   `"There's an unauthorized charge on our card, I want a refund and I'm considering legal action."`
5. **Escalation (low confidence / out of scope):**
   `"Can you tell me what the weather will be like in Paris next week?"`
6. **General User:**
   `"How do I change my account email address?"`

---

## 11. Known Limitations & Future Improvements

- **Persona detection is rule-based**, not an ML/LLM classifier. It is fast,
  free, and explainable, but can misclassify ambiguous or mixed-signal
  messages (e.g., a calm technical question with one exclamation mark may
  get a frustration boost it doesn't deserve). A future iteration could use
  a small fine-tuned classifier or an LLM-based classifier with the rule-based
  version as a fallback/sanity check.
- **Extractive fallback responses** are grounded but less fluent than a real
  LLM's rewritten answer; they're a deliberate zero-cost, zero-hallucination
  default rather than the primary intended experience.
- **Single-turn retrieval** — each turn retrieves independently; the
  conversation history is tracked and shown in the handoff summary but is
  not yet used to rewrite/expand the retrieval query for true multi-turn
  context (e.g., "what about that?" referring to a previous topic).
  Multi-turn-aware query rewriting is a natural next step.
- **No persistent ticketing system** — escalations print a JSON handoff
  summary to the console rather than filing into a real ticketing tool;
  this would be the next integration point in a production system.
- **Confidence thresholds are static**, not learned from labeled escalation
  outcomes; a production version would tune `confidence_threshold` against
  real escalation/resolution data.
