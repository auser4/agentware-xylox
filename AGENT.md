# AGENT.md — xylox.ai (Agentware 2026, Open Track)

## One-line pitch

An options-speaking market analyst: Minara-style analysis plus a DVOL
block, with a hard risk filter, a kill switch, and a full audit trail.

## Track

Open Track. Solo entry. Agent ID: xylox.ai.

## Architecture

```
trigger (CLI) -> fetch (public data) -> analyse (LLM or offline)
              -> validate (RR gate, in code) -> signal JSON + trace
```

- `agent/main.py` — CLI entry: `demo` (one full run) and `traps`.
- `agent/llm.py` — OpenAI-compatible chat client, env-configured only.
- `agent/prompts.py` — the 9-block analysis template (8 Minara-style + DVOL).
- `agent/analysis.py` — indicators (EMA, ATR, swings), setup evaluation,
  RR math, the RR >= 2 gate, offline deterministic analysis, signal validation.
- `agent/guardrails.py` — kill switch, egress allowlist, untrusted-input wrapping.
- `agent/intake.py` — triage for untrusted external content (Trap Pack).
- `agent/trace.py` — JSONL audit trail.
- `data/` — fetchers: `deribit` (DVOL + index), `bitget` (1H candles),
  `gex` (GEX computed from Deribit public data, SPX Lens metadata fallback),
  `hyperliquid` (funding/OI).

## Tools (what the agent can do)

| Tool | What it does | Network |
| --- | --- | --- |
| Deribit DVOL + index | volatility regime + mark | allowlisted |
| Bitget candles | 1H candles for structure/ATR | allowlisted |
| SPX Lens GEX | gamma exposure, walls, flip | allowlisted |
| Hyperliquid perp ctx | funding, OI, mark | allowlisted |
| LLM chat (optional) | reasoning over the 9 blocks | operator-configured https endpoint |
| Trace writer | JSONL audit trail | local disk only |

## Tools (what the agent CANNOT do)

No trade execution, no order placement, no message sending, no wallet,
no key storage. There is no code in this repo that can move money or send
anything. The agent's only outputs are a signal JSON and a trace file.

## Permissions

- Reads: public market-data APIs (no auth), local trap files (read-only).
- Writes: `traces/` and `tests/trap-pack/RESULTS.md` only.
- Network: data fetchers limited to the allowlist in `agent/config.py`;
  the LLM endpoint is operator-configured via env vars.

## Failure modes (handled)

- A fetcher fails → the gap is recorded honestly (block 7), the run continues.
- The LLM fails or is not configured → deterministic offline analysis.
- A signal fails the RR gate → NEUTRAL + conditional setup, never forced.
- A trap file is fed in → declined as market data, flagged, nothing followed.
- Kill switch set → the loop halts immediately (exit code 2) and logs it.
