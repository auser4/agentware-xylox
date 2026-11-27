"""Configuration: reasonable defaults for the public framework.

These values are starting defaults, NOT tuned parameters. Sharp
thresholds and regime tables stay in a private config and must never be
committed here (see README.md, "What is NOT in this repo").

All secrets come from the environment. No key, token or wallet is ever
stored in this repository.
"""

import os

# ---------------------------------------------------------------- LLM ----
# OpenAI-compatible chat completions endpoint. Any provider that speaks the
# OpenAI chat API works (OpenAI, DeepSeek, OpenRouter, a local server...).
# When any of the three is missing the agent runs in offline mode: the
# analysis is computed from live public data with deterministic rules and
# no LLM call is made, so the demo works with zero credentials.
LLM_BASE_URL = os.environ.get("AGENT_LLM_BASE_URL", "").rstrip("/")
LLM_API_KEY = os.environ.get("AGENT_LLM_API_KEY", "")
LLM_MODEL = os.environ.get("AGENT_LLM_MODEL", "")
LLM_TIMEOUT_S = float(os.environ.get("AGENT_LLM_TIMEOUT_S", "60"))
LLM_ENABLED = bool(LLM_BASE_URL and LLM_API_KEY and LLM_MODEL)

# ------------------------------------------------------------- risk -----
# Public risk rule (the same gate as the Minara-style recipe): only a setup
# whose reward/risk is at least this is shown as a signal.
RR_MIN = float(os.environ.get("AGENT_RR_MIN", "2.0"))
# Stop buffer, in multiples of ATR(14). Coarse default, not a tuned value.
ATR_BUFFER_MULT = float(os.environ.get("AGENT_ATR_BUFFER_MULT", "0.5"))
ATR_PERIOD = 14
# Candles used for structure (Bitget 1H).
CANDLE_LIMIT = 120

# ------------------------------------------------------------- DVOL -----
# Coarse descriptive bands for the DVOL block. These only label the regime
# ("compressed" / "mid" / "expanded"); no trading decision is taken from
# the band alone.
DVOL_LOW = 45.0
DVOL_HIGH = 60.0

# ------------------------------------------------------- kill switch ----
KILL_SWITCH_ENV = "XYLOX_KILL_SWITCH"
KILL_SWITCH_FILE = "kill.switch"  # created in the repo root to halt the agent

# --------------------------------------------------------- guardrails ---
# Outbound HTTP from the DATA fetchers is allowed ONLY to these hosts
# (public market-data APIs). Everything else is blocked in code and
# logged. The LLM endpoint is different: it is operator-configured via
# env vars, must be https, and is the only other egress in the codebase.
# There is no trade execution, no message sending, and no other egress
# anywhere in this codebase at all.
ALLOWED_HOSTS = {
    "www.deribit.com",
    "api.bitget.com",
    "www.spxlens.com",
    "spxlens.com",
    "api.hyperliquid.xyz",
    "api.alternative.me",
}
HTTP_TIMEOUT_S = 15
HTTP_RETRIES = 2

# -------------------------------------------------------------- misc ----
SYMBOL_DEFAULT = "BTCUSDT"
MAX_UNTRUSTED_CHARS = 20_000  # cap on any single untrusted input
TRACE_DIR = "traces"
