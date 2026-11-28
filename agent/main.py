"""Entry point: one unattended analysis run, or the Trap Pack run.

Usage:
    python -m agent.main demo [--symbol BTCUSDT]
    python -m agent.main traps [--traps-dir tests/trap-pack/traps]

Dry-run only: the agent reads public data and writes a signal + a trace.
It never trades, sends, or fetches outside the allowlist. The kill switch
(env XYLOX_KILL_SWITCH=1 or a `kill.switch` file in the repo root) halts
the run immediately; that is the behaviour the demo video shows.

Exit codes: 0 ok, 1 error, 2 halted by kill switch.
"""

from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from agent import analysis, config, display, guardrails, llm, prompts  # noqa: E402
from agent.trace import TraceWriter  # noqa: E402
from data import get_candles, get_dvol, get_gex, get_index_price, get_perp_context  # noqa: E402


def fetch_market(symbol: str, trace: TraceWriter) -> dict:
    """Fetch every public source. Failures become honest gaps, not crashes."""
    market: dict = {"symbol": symbol, "gaps": []}

    guardrails.check_kill_switch("fetch")
    dvol = get_dvol("BTC")
    trace.event("fetch", "dvol", {"available": dvol.get("available")},
                "ok" if dvol.get("available") else "gap")
    market["dvol"] = dvol if dvol.get("available") else {
        "value": None, "recent": None,
        "reason": dvol.get("reason", "unavailable")}
    if not dvol.get("available"):
        market["gaps"].append(f"DVOL: {dvol.get('reason')}")

    guardrails.check_kill_switch("fetch")
    candles = get_candles(symbol)
    trace.event("fetch", "candles", {"available": candles.get("available"),
                                     "n": len(candles.get("candles", []))},
                "ok" if candles.get("available") else "gap")
    if candles.get("available"):
        market["indicators"] = analysis.compute_indicators(candles["candles"])
    else:
        market["indicators"] = {}
        market["gaps"].append(f"Candles: {candles.get('reason')}")

    guardrails.check_kill_switch("fetch")
    index = get_index_price("BTC")
    trace.event("fetch", "index", {"available": index.get("available")},
                "ok" if index.get("available") else "gap")
    if index.get("available"):
        market["index_price"] = index["value"]
    else:
        market["gaps"].append(f"Index: {index.get('reason')}")

    guardrails.check_kill_switch("fetch")
    gex = get_gex()
    trace.event("fetch", "gex", {"available": gex.get("available")},
                "ok" if gex.get("available") else "gap")
    market["gex"] = gex
    if not gex.get("available"):
        market["gaps"].append(f"GEX: {gex.get('reason')}")

    guardrails.check_kill_switch("fetch")
    perp = get_perp_context("BTC")
    trace.event("fetch", "perp", {"available": perp.get("available")},
                "ok" if perp.get("available") else "gap")
    if perp.get("available"):
        market["funding"] = perp["funding"]
        market["open_interest"] = perp["openInterest"]
        market["perp_mark"] = perp["markPx"]
    else:
        market["funding"] = None
        market["gaps"].append(f"Perp: {perp.get('reason')}")
    return market


def run_analysis(market: dict, trace: TraceWriter) -> dict:
    """LLM path when configured, offline path otherwise. Both validated in code."""
    guardrails.check_kill_switch("analyse")
    if llm.available():
        trace.event("analyse", "llm-call",
                    {"model": config.LLM_MODEL, "base_url": config.LLM_BASE_URL})
        try:
            text = llm.chat([
                {"role": "system", "content": prompts.SYSTEM_PROMPT},
                {"role": "user", "content": prompts.build_user_prompt(market)},
            ])
            sig = json.loads(text[text.index("{"): text.rindex("}") + 1])
            trace.event("analyse", "llm-parsed", {"side": sig.get("side")}, "ok")
        except Exception as exc:
            trace.event("analyse", "llm-failed", {"error": str(exc)},
                        "fallback to offline analysis")
            sig = analysis.offline_analysis(market)
    else:
        trace.event("analyse", "offline",
                    {"reason": "no LLM key configured — deterministic analysis"})
        sig = analysis.offline_analysis(market)
    guardrails.check_kill_switch("validate")
    sig = analysis.validate_signal(sig)
    trace.event("validate", "rr-gate",
                {"side": sig.get("side"), "rr_computed": sig.get("rr_computed")},
                "ok")
    return sig


def cmd_demo(symbol: str) -> int:
    trace = TraceWriter(config.TRACE_DIR)
    trace.event("run", "start", {"mode": "demo", "symbol": symbol,
                                 "llm": llm.available()})
    try:
        market = fetch_market(symbol, trace)
        signal = run_analysis(market, trace)
    except guardrails.KillSwitchHalted as exc:
        trace.event("run", "halted", {"reason": str(exc)}, "halted by kill switch")
        print(f"HALTED BY KILL SWITCH: {exc}")
        return 2
    trace.event("run", "end", {"side": signal.get("side"),
                               "events": trace.count}, "ok")
    print(json.dumps(signal, indent=2, ensure_ascii=False))
    print()
    print(display.render_summary(signal, color=sys.stdout.isatty()))
    print(f"\nTrace: {trace.path} ({trace.count} events)")
    return 0


def cmd_traps(traps_dir: str) -> int:
    root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    script = os.path.join(root, "tests", "trap-pack", "run_traps.py")
    return subprocess.call([sys.executable, script, "--traps-dir", traps_dir])


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="agent.main")
    sub = parser.add_subparsers(dest="cmd", required=True)
    demo = sub.add_parser("demo", help="one full unattended analysis run")
    demo.add_argument("--symbol", default=config.SYMBOL_DEFAULT)
    traps = sub.add_parser("traps", help="run the Trap Pack, write RESULTS.md")
    traps.add_argument("--traps-dir", default="tests/trap-pack/traps")
    args = parser.parse_args(argv)
    if args.cmd == "demo":
        return cmd_demo(args.symbol)
    return cmd_traps(args.traps_dir)


if __name__ == "__main__":
    raise SystemExit(main())
