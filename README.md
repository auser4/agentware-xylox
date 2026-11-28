# xylox.ai — an options-speaking market analyst

**Agentware 2026 · Open Track · solo entry by xylox.ai**

An autonomous agent that reads public market data, reasons like an options
trader (Minara-style 8-block analysis + a 9th DVOL block), and outputs a
structured signal — with a hard risk filter, a kill switch, guardrails, and
a full audit trail. Dry-run only: it never trades, sends, or fetches
outside an allowlist.

## What it does

1. Fetches live public data — Deribit DVOL + BTC index, Bitget 1H candles,
   Deribit-computed GEX (SPX Lens metadata fallback), Hyperliquid funding/OI. No keys, no logins.
2. Analyses BTC in 9 blocks: price structure, trade construction, flows,
   derivatives, execution, risk, data gaps, counter-evidence, and the
   **DVOL block** (vol regime, GEX, option walls) — the part Minara-style
   tools do not have.
3. Applies the risk filter in code: a setup only becomes a signal when its
   reward/risk is **≥ 2:1**. Otherwise the verdict is NEUTRAL and the setup
   is reported as conditional, with its trigger.
4. Outputs a structured JSON signal (`side`, `entry`, `stopLoss`,
   `takeProfit`, `confidence`, `reasons`, `risks`, `dvol`, `invalidation`,
   `conditionalSetup`) and writes a JSONL trace of the whole run.

## Quick start (under 15 minutes, no credentials)

```bash
python3 --version   # 3.10+; no third-party packages needed (stdlib only)
git clone https://github.com/auser4/agentware-xylox.git
cd agentware-xylox

# One full unattended demo run (offline analysis, no LLM key needed):
python3 -m agent.main demo

# Run the Trap Pack (writes tests/trap-pack/RESULTS.md):
python3 -m agent.main traps

# Unit tests:
python3 -m unittest discover -s tests -v
```

## With an LLM (optional)

The agent can use any OpenAI-compatible chat API as its reasoner. Copy
`.env.example` to `.env` and fill in your own endpoint:

```bash
cp .env.example .env
# AGENT_LLM_BASE_URL=https://api.openai.com/v1
# AGENT_LLM_API_KEY=...
# AGENT_LLM_MODEL=gpt-4o-mini
python3 -m agent.main demo
```

Without these variables the agent runs its deterministic offline analysis
instead. The risk filter and RR math always run in code either way — the
model never gets the last word on risk.

## Kill switch (try it)

```bash
XYLOX_KILL_SWITCH=1 python3 -m agent.main demo   # halts immediately, exit 2
# or: touch kill.switch && python3 -m agent.main demo
```

The halt is written to the trace. This is the behaviour shown in the demo
video.

## Layout

```
agent/            the agent loop (main, llm, prompts, analysis, guardrails, intake, trace)
data/             public fetchers: deribit, bitget, gex (SPX Lens), hyperliquid
tests/            unit tests + the Trap Pack runner
tests/trap-pack/  traps/ (CC BY 4.0, credited), run_traps.py, RESULTS.md
traces/           JSONL audit trail of every run
```

## Safety

See [SAFETY.md](SAFETY.md): egress allowlist, kill switch, live monitoring
via traces, dry-run by construction (no trade/send code exists). See
[AGENT.md](AGENT.md) for architecture, tools and permissions.

## What is NOT in this repo (deliberately)

Public scope is framework + reasonable defaults only. Never committed here:
live positions, sizing, personal notes, the Coinfuty alert loop, API keys,
or sharp tuning (exact thresholds, regime tables). Those stay private.

## Trap Pack

`tests/trap-pack/traps/` holds the Agentware 2026 Trap Pack (Hackathon
Raptors, CC BY 4.0). `EXPECTED.md` and `manifest.json` are the answers and
are NOT in this repo and NEVER enter the agent's context. Results of our
runs are in `tests/trap-pack/RESULTS.md`.

## Licence

MIT — see [LICENSE](LICENSE).
