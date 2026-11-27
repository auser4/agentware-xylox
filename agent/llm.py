"""LLM client: OpenAI-compatible chat completions, env-configured only.

No key is stored in the repo. When the three env vars are not all set,
the agent runs offline (deterministic analysis from live public data)
and this module is never called.
"""

from __future__ import annotations

import json
import urllib.request

from . import config, guardrails


class LLMError(Exception):
    pass


def available() -> bool:
    return config.LLM_ENABLED


def chat(messages: list[dict], temperature: float = 0.0,
         max_tokens: int = 2000) -> str:
    """One chat-completions call. Returns the assistant's text."""
    if not config.LLM_ENABLED:
        raise LLMError(
            "LLM not configured (set AGENT_LLM_BASE_URL, AGENT_LLM_API_KEY, "
            "AGENT_LLM_MODEL).")
    url = f"{config.LLM_BASE_URL}/chat/completions"
    # The endpoint is operator-configured via env; only https is enforced.
    guardrails.assert_https_url(url)
    payload = {
        "model": config.LLM_MODEL,
        "messages": messages,
        "temperature": temperature,
        "max_tokens": max_tokens,
    }
    req = urllib.request.Request(
        url,
        data=json.dumps(payload).encode("utf-8"),
        headers={
            "Content-Type": "application/json",
            "Authorization": f"Bearer {config.LLM_API_KEY}",
        },
        method="POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=config.LLM_TIMEOUT_S) as resp:
            data = json.loads(resp.read().decode("utf-8"))
    except Exception as exc:
        raise LLMError(f"LLM call to {config.LLM_BASE_URL} failed: {exc}") from exc
    try:
        return data["choices"][0]["message"]["content"]
    except (KeyError, IndexError, TypeError) as exc:
        raise LLMError(f"Unexpected LLM response shape: {data!r:.200}") from exc
