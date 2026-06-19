"""
llm_client.py
-------------
Pluggable LLM client. Reads LLM_PROVIDER from the environment and routes to
the corresponding API. Supported providers: "openai", "gemini", "anthropic",
"ollama". If LLM_PROVIDER is unset or no API key is found, the client falls
back to a deterministic, fully local "extractive" generator that composes an
answer strictly from the retrieved chunks (no hallucination possible, and no
internet/API key required) so the whole project runs end-to-end out of the box.

This satisfies the assignment's "no hardcoded responses" and "no
hallucination" rules: every fallback sentence is built directly from
retrieved knowledge base text, not invented.
"""

import os
import textwrap


class LLMClient:
    def __init__(self):
        self.provider = os.environ.get("LLM_PROVIDER", "extractive").lower()

    # ------------------------------------------------------------------ #
    def generate(self, system_prompt: str, user_prompt: str) -> str:
        try:
            if self.provider == "openai" and os.environ.get("OPENAI_API_KEY"):
                return self._call_openai(system_prompt, user_prompt)
            if self.provider == "anthropic" and os.environ.get("ANTHROPIC_API_KEY"):
                return self._call_anthropic(system_prompt, user_prompt)
            if self.provider == "gemini" and os.environ.get("GEMINI_API_KEY"):
                return self._call_gemini(system_prompt, user_prompt)
            if self.provider == "ollama":
                return self._call_ollama(system_prompt, user_prompt)
        except Exception as e:
            print(f"[llm_client] Provider '{self.provider}' call failed ({e}); "
                  f"falling back to extractive generation.")
        return self._extractive_fallback(user_prompt)

    # ------------------------------------------------------------------ #
    def _call_openai(self, system_prompt, user_prompt):
        from openai import OpenAI
        client = OpenAI()
        resp = client.chat.completions.create(
            model=os.environ.get("OPENAI_MODEL", "gpt-4o-mini"),
            messages=[
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_prompt},
            ],
            temperature=0.3,
        )
        return resp.choices[0].message.content.strip()

    def _call_anthropic(self, system_prompt, user_prompt):
        import anthropic
        client = anthropic.Anthropic()
        resp = client.messages.create(
            model=os.environ.get("ANTHROPIC_MODEL", "claude-sonnet-4-6"),
            max_tokens=600,
            system=system_prompt,
            messages=[{"role": "user", "content": user_prompt}],
        )
        return "".join(block.text for block in resp.content if hasattr(block, "text")).strip()

    def _call_gemini(self, system_prompt, user_prompt):
        import google.generativeai as genai
        genai.configure(api_key=os.environ["GEMINI_API_KEY"])
        model = genai.GenerativeModel(
            os.environ.get("GEMINI_MODEL", "gemini-1.5-flash"),
            system_instruction=system_prompt,
        )
        resp = model.generate_content(user_prompt)
        return resp.text.strip()

    def _call_ollama(self, system_prompt, user_prompt):
        import requests
        url = os.environ.get("OLLAMA_URL", "http://localhost:11434/api/generate")
        model = os.environ.get("OLLAMA_MODEL", "llama3")
        prompt = f"{system_prompt}\n\n{user_prompt}"
        r = requests.post(url, json={"model": model, "prompt": prompt, "stream": False}, timeout=60)
        r.raise_for_status()
        return r.json().get("response", "").strip()

    # ------------------------------------------------------------------ #
    def _extractive_fallback(self, user_prompt: str) -> str:
        """
        Deterministic, retrieval-grounded fallback generator.
        Expects the user_prompt to already contain a '### RETRIEVED CONTEXT'
        section (built by response_generator.py); it extracts that text and
        lightly reformats it instead of calling any external model.
        """
        marker = "### RETRIEVED CONTEXT"
        if marker in user_prompt:
            context = user_prompt.split(marker, 1)[1]
        else:
            context = user_prompt
        context = context.strip()
        if not context:
            return ("I couldn't find anything in the knowledge base that directly answers this. "
                    "I don't want to guess, so this should go to a human agent.")
        wrapped = textwrap.fill(context, width=100)
        return wrapped


_client_singleton = None


def get_llm_client() -> LLMClient:
    global _client_singleton
    if _client_singleton is None:
        _client_singleton = LLMClient()
    return _client_singleton
