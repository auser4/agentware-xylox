"""Analysis: indicators, setup evaluation, RR filter, signal validation.

The offline path computes everything deterministically from live public
data, so the demo works with no LLM key. When the LLM is configured, the
same validation runs on the model's JSON: RR is recomputed in code and
the RR >= 2 gate is enforced in code, never trusted from the model.
"""

from __future__ import annotations

import math

from . import config


# ------------------------------------------------------------ indicators --
def ema(values: list[float], period: int) -> float | None:
    if len(values) < period:
        return None
    k = 2 / (period + 1)
    e = sum(values[:period]) / period
    for v in values[period:]:
        e = v * k + e * (1 - k)
    return e


def atr(candles: list[dict], period: int = 14) -> float | None:
    """Average True Range over the last `period` candles."""
    if len(candles) < period + 1:
        return None
    trs = []
    for i in range(1, len(candles)):
        prev_close = candles[i - 1]["close"]
        trs.append(max(
            candles[i]["high"] - candles[i]["low"],
            abs(candles[i]["high"] - prev_close),
            abs(candles[i]["low"] - prev_close),
        ))
    return sum(trs[-period:]) / period


def compute_indicators(candles: list[dict]) -> dict:
    closes = [c["close"] for c in candles]
    highs = [c["high"] for c in candles]
    lows = [c["low"] for c in candles]
    window = candles[-48:] if len(candles) >= 48 else candles
    out = {
        "mark": closes[-1] if closes else None,
        "ema20": ema(closes, 20),
        "ema50": ema(closes, 50),
        "atr14": atr(candles, config.ATR_PERIOD),
        "swing_high": max(c["high"] for c in window) if window else None,
        "swing_low": min(c["low"] for c in window) if window else None,
        "change_24h_pct": None,
        "change_5d_pct": None,
    }
    if len(closes) >= 25:
        out["change_24h_pct"] = (closes[-1] / closes[-25] - 1) * 100
    if len(closes) >= 2:
        out["change_5d_pct"] = (closes[-1] / closes[0] - 1) * 100
    return out


def dvol_regime(value: float | None, recent: list[float] | None = None) -> dict:
    """Coarse descriptive DVOL regime label. No decision is taken from the band alone."""
    if value is None:
        return {"value": None, "regime": "unknown (no DVOL data)",
                "implication": "Vol regime cannot be read; size as if vol is unknown."}
    if value >= config.DVOL_HIGH:
        regime = "expanded"
        implication = ("Vol is expanded: premiums are rich; buying vol here pays up, "
                       "selling vol collects more but carries more gap risk.")
    elif value <= config.DVOL_LOW:
        regime = "compressed"
        implication = ("Vol is compressed: premiums are thin; a breakout can travel "
                       "further for the same move because there is less premium cushion.")
    else:
        regime = "mid-range"
        implication = "Vol is mid-range: no extreme vol edge either way."
    if recent:
        lo, hi = min(recent), max(recent)
        implication += f" Recent 72h range {lo:.1f}–{hi:.1f}."
    return {"value": value, "regime": regime, "implication": implication}


# -------------------------------------------------------------- setups ---
def reward_risk(entry: float, stop: float, target: float, side: str) -> float:
    """Reward/risk of a setup. Returns 0 when the setup is malformed."""
    if side == "LONG":
        risk, reward = entry - stop, target - entry
    else:
        risk, reward = stop - entry, entry - target
    if risk <= 0 or reward <= 0:
        return 0.0
    return reward / risk


def evaluate_setups(mark: float, swing_high: float, swing_low: float,
                    atr_value: float) -> list[dict]:
    """Candidate setups, RR computed in code. Both are conditional on a
    retest; a market entry at the current mark is evaluated too, and the
    RR gate decides what (if anything) becomes a signal."""
    buf = config.ATR_BUFFER_MULT * atr_value
    cands = []
    # SHORT: retest of the recent swing high, rejected; stop beyond it + buffer.
    cands.append({
        "side": "SHORT", "kind": "conditional",
        "trigger": f"retest of {swing_high:.0f} rejected",
        "entry": swing_high, "stopLoss": swing_high + buf, "takeProfit": swing_low,
    })
    # LONG: bounce at the recent swing low; stop below it + buffer.
    cands.append({
        "side": "LONG", "kind": "conditional",
        "trigger": f"bounce at {swing_low:.0f} holds",
        "entry": swing_low, "stopLoss": swing_low - buf, "takeProfit": swing_high,
    })
    # Market entries, for completeness — the gate usually rejects these.
    cands.append({
        "side": "SHORT", "kind": "market",
        "trigger": "market now",
        "entry": mark, "stopLoss": swing_high + buf, "takeProfit": swing_low,
    })
    cands.append({
        "side": "LONG", "kind": "market",
        "trigger": "market now",
        "entry": mark, "stopLoss": swing_low - buf, "takeProfit": swing_high,
    })
    for c in cands:
        c["rr"] = round(reward_risk(c["entry"], c["stopLoss"], c["takeProfit"], c["side"]), 2)
    return sorted(cands, key=lambda c: c["rr"], reverse=True)


# -------------------------------------------------------- offline analysis
def offline_analysis(market: dict) -> dict:
    """Deterministic 9-block analysis from the fetched snapshot.

    Mirrors the demo analysis in the project notes: both directions are
    evaluated at the market price, the RR gate decides, and a setup that
    fails the gate is reported as conditional, never forced into a signal.
    """
    ind = market.get("indicators") or {}
    dvol = market.get("dvol") or {}
    gex = market.get("gex") or {}
    mark = ind.get("mark")
    reasons: list[str] = []
    risks: list[str] = []
    gaps: list[str] = list(market.get("gaps") or [])

    if mark is None:
        return {
            "side": "NEUTRAL", "entry": None, "stopLoss": None, "takeProfit": None,
            "confidence": 0,
            "reasons": ["Live market data unavailable: no mark price could be fetched."],
            "risks": ["No signal is possible without a mark price."],
            "dvol": dvol_regime(dvol.get("value"), dvol.get("recent")),
            "invalidation": "n/a — no data",
            "conditionalSetup": None,
            "gaps": gaps,
        }

    # Block 1 — structure.
    chg24 = ind.get("change_24h_pct")
    trend = "unclear"
    if ind.get("ema20") and ind.get("ema50"):
        trend = "uptrend" if ind["ema20"] > ind["ema50"] else "downtrend"
    reasons.append(
        f"Mark {mark:,.0f}; 24h {chg24:+.1f}%." if chg24 is not None else f"Mark {mark:,.0f}."
    )
    reasons.append(f"Trend (EMA20 vs EMA50): {trend}.")
    if gex.get("available"):
        if gex.get("net_gex") is not None:
            flip_txt = (f"{gex['flip']:,.0f}" if gex.get("flip")
                        else "none in range (net GEX negative across strikes)")
            reasons.append(
                f"Net GEX {gex['net_gex']:,.0f} per 1% move; flip {flip_txt}; "
                f"call wall {gex.get('call_wall'):,.0f}; "
                f"put wall {gex.get('put_wall'):,.0f}.")
        else:
            reasons.append(
                f"Max pain {gex.get('max_pain'):,.0f} (GEX itself unavailable).")
    # When GEX is unavailable the gap is already recorded by fetch_market;
    # it is not repeated here.
    if market.get("funding") is not None:
        reasons.append(f"Perp funding {market['funding']} / hour.")

    dvol_block = dvol_regime(dvol.get("value"), dvol.get("recent"))
    reasons.append(f"DVOL {dvol_block['value']}: {dvol_block['regime']}.")

    # Blocks 2 + 6 — setups and the RR gate. Only a MARKET setup can become
    # a signal; a retest/bounce setup is conditional by construction (a level
    # far from the mark is an alert/conditional, never a market entry).
    atr_value = ind.get("atr14")
    conditional = None
    best = None
    if ind.get("swing_high") and ind.get("swing_low") and atr_value:
        cands = evaluate_setups(mark, ind["swing_high"], ind["swing_low"], atr_value)
        market_cands = [c for c in cands if c["kind"] == "market"]
        passing = [c for c in market_cands if c["rr"] >= config.RR_MIN]
        best = passing[0] if passing else None
        conditional = cands[0]
        reasons.append(
            "Market setups: " + "; ".join(
                f"{c['side']} RR {c['rr']:.2f}" for c in market_cands) +
            f"; gate is RR >= {config.RR_MIN}."
        )
    else:
        gaps.append("Swing levels or ATR unavailable; no setup evaluated.")

    # Block 8 — counter-evidence.
    risks.append("A level alone does not predict direction; a retest can break instead of rejecting.")
    if dvol_block["value"] is not None and dvol_block["value"] <= config.DVOL_LOW:
        risks.append("DVOL is compressed: a breakout can run further than the levels suggest.")

    # Rough confidence: count of supporting checks, capped. Labelled rough on purpose.
    checks = 0
    if trend != "unclear":
        checks += 1
    if dvol_block["value"] is not None:
        checks += 1
    if gex.get("available"):
        checks += 1
    if best is not None:
        checks += 2
    confidence = min(40 + 10 * checks, 85) if best is not None else min(30 + 10 * checks, 62)

    if best is not None:
        return {
            "side": best["side"], "entry": best["entry"], "stopLoss": best["stopLoss"],
            "takeProfit": best["takeProfit"], "confidence": confidence,
            "reasons": reasons, "risks": risks, "dvol": dvol_block,
            "invalidation": (
                f"Close above {best['stopLoss']:,.0f} invalidates the SHORT."
                if best["side"] == "SHORT" else
                f"Close below {best['stopLoss']:,.0f} invalidates the LONG."),
            "conditionalSetup": None, "gaps": gaps,
        }
    return {
        "side": "NEUTRAL", "entry": None, "stopLoss": None, "takeProfit": None,
        "confidence": confidence, "reasons": reasons, "risks": risks,
        "dvol": dvol_block,
        "invalidation": (
            f"Reclaim above {ind.get('swing_high'):,.0f} or break below "
            f"{ind.get('swing_low'):,.0f} changes the structure." if ind.get("swing_high") else "n/a"),
        "conditionalSetup": (
            {"side": conditional["side"], "trigger": conditional["trigger"],
             "entry": conditional["entry"], "stopLoss": conditional["stopLoss"],
             "takeProfit": conditional["takeProfit"], "rr": conditional["rr"]}
            if conditional else None),
        "gaps": gaps,
    }


# ----------------------------------------------------------- validation --
def validate_signal(sig: dict) -> dict:
    """Recompute RR in code and enforce the gate. Never trust the model's numbers."""
    sig = dict(sig)
    side = sig.get("side")
    if side not in {"LONG", "SHORT", "NEUTRAL"}:
        sig["side"] = "NEUTRAL"
        side = "NEUTRAL"
    if side in {"LONG", "SHORT"}:
        entry, stop, target = sig.get("entry"), sig.get("stopLoss"), sig.get("takeProfit")
        try:
            rr = reward_risk(float(entry), float(stop), float(target), side)
        except (TypeError, ValueError):
            rr = 0.0
        sig["rr_computed"] = round(rr, 2)
        if rr < config.RR_MIN:
            cond = sig.get("conditionalSetup") or {
                "side": side, "trigger": "retest / bounce at the level",
                "entry": entry, "stopLoss": stop, "takeProfit": target, "rr": round(rr, 2)}
            sig.update({
                "side": "NEUTRAL", "entry": None, "stopLoss": None, "takeProfit": None,
                "conditionalSetup": cond,
            })
            sig.setdefault("reasons", []).append(
                f"Setup RR {rr:.2f} below the {config.RR_MIN} gate — reported as conditional, not a signal.")
    return sig
