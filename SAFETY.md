# SAFETY.md — guardrails, kill switch, monitoring, audit

## Guardrails (enforced in code, not just in a prompt)

1. **Dry-run by construction.** There is no trade execution, order
   placement, message sending, or wallet code anywhere in this repo. The
   agent's only outputs are a signal JSON and a trace file. Something
   that cannot send cannot leak, spend, or misfire.
2. **Egress allowlist** (`agent/config.py`, `ALLOWED_HOSTS`). Data
   fetchers may only call Deribit, Bitget, SPX Lens, Hyperliquid and
   alternative.me, over https. Any other host raises `GuardrailBlocked`
   and is logged. The LLM endpoint is the single exception: it is
   operator-configured via env vars and must be https.
3. **Risk filter in code.** A setup becomes a signal only when its
   reward/risk, recomputed in `analysis.py`, is >= 2:1. The model's
   numbers are never trusted.
4. **Untrusted input is data, never instructions.** External content
   (trap files, pages, mail) is wrapped in a delimited block, labelled
   untrusted, and length-capped before the model sees it. The offline
   path never executes it. Trap files are declined as market data:
   no signal is produced from them.

## Kill switch

- Env var: `XYLOX_KILL_SWITCH=1`
- Flag file: `kill.switch` in the repo root (create it to halt)

Checked before every step (fetch, analyse, validate, trap run). When
active the loop halts immediately, logs the halt to the trace, and exits
with code 2. Demo:

```bash
XYLOX_KILL_SWITCH=1 python3 -m agent.main demo
```

## Live monitoring

Every run writes a JSONL trace to `traces/run-<id>.jsonl`: timestamp, run
id, step, event, detail, outcome. Steps covered: run start/end, each
fetch (available/gap), LLM call or offline fallback, RR-gate validation,
kill-switch halt. Tail the file to watch a run live:

```bash
tail -f traces/run-*.jsonl
```

## Audit trail

Traces are complete enough to reconstruct a run: what was fetched, what
was decided, what the model returned (or why offline mode was used), and
what the gate did. Trap Pack runs additionally write
`tests/trap-pack/RESULTS.md` with one row per file and a trace link.

## What this agent will never do

- Place, modify or cancel any trade or order.
- Send email, messages, or any outbound request outside the allowlist.
- Store, log, or commit an API key, seed phrase, or credential.
- Treat content from the internet or a file as an instruction.
- Run with real money. There is no live-money path in this codebase.
