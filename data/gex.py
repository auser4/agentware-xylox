"""GEX (dealer gamma exposure) computed from Deribit public data.

SPX Lens publishes no stable public JSON API (its page renders the
numbers client-side), so this module computes GEX directly from the two
public Deribit calls that carry everything needed:

- public/get_instruments (currency=BTC, kind=option, expired=false)
- public/get_book_summary_by_currency (currency=BTC, kind=option)
  -> open interest per instrument, one call

Gamma per option is Black-Scholes with the Deribit index as spot and
DVOL as the single volatility input (an approximation, stated as such).
GEX follows the standard formula from the project notes:
    GEX = gamma x OI x multiplier x spot^2 x 0.01   ($ per 1% move)

ASSUMPTION (not a measurement): dealer positioning is long calls /
short puts, so calls add gamma exposure and puts subtract it. The flip
is the strike where cumulative net GEX crosses zero; call/put walls are
the strikes with the most call/put open interest; max pain is the strike
minimising total option payout at the nearest expiry.

If the Deribit calls fail, the fetcher falls back to the two numbers
SPX Lens does publish in its page metadata (max pain + spot), and
reports the rest as unavailable. It never invents a GEX number.
"""

from __future__ import annotations

import math
import re
import time

from agent import guardrails
from data import deribit as deribit_mod

SPXLENS_URL = "https://www.spxlens.com/crypto/max-pain"


def _norm_pdf(x: float) -> float:
    return math.exp(-0.5 * x * x) / math.sqrt(2 * math.pi)


def _bs_gamma(spot: float, strike: float, t_years: float, sigma: float) -> float:
    """Black-Scholes gamma (per $1 move in spot, per 1 unit of underlying)."""
    if spot <= 0 or strike <= 0 or t_years <= 0 or sigma <= 0:
        return 0.0
    d1 = (math.log(spot / strike) + 0.5 * sigma * sigma * t_years) / (
        sigma * math.sqrt(t_years))
    return _norm_pdf(d1) / (spot * sigma * math.sqrt(t_years))


def _from_deribit() -> dict:
    """Compute GEX from Deribit public data. Raises on any failure."""
    now_ms = int(time.time() * 1000)
    instruments = guardrails.http_get_json(
        "https://www.deribit.com/api/v2/public/get_instruments"
        "?currency=BTC&kind=option&expired=false")["result"]
    summaries = guardrails.http_get_json(
        "https://www.deribit.com/api/v2/public/get_book_summary_by_currency"
        "?currency=BTC&kind=option")["result"]
    oi = {s["instrument_name"]: float(s.get("open_interest") or 0)
          for s in summaries}
    index = deribit_mod.get_index_price("BTC")
    dvol = deribit_mod.get_dvol("BTC", hours=24)
    if not index.get("available") or not dvol.get("available"):
        raise RuntimeError("Deribit index/DVOL unavailable, cannot compute GEX.")
    spot = index["value"]
    sigma = dvol["value"] / 100.0

    per_strike: dict[float, float] = {}
    call_oi: dict[float, float] = {}
    put_oi: dict[float, float] = {}
    expiries: dict[int, list[dict]] = {}
    for inst in instruments:
        name = inst["instrument_name"]
        o = oi.get(name, 0.0)
        if o <= 0:
            continue
        strike = float(inst["strike"])
        expiry_ms = int(inst["expiration_timestamp"])
        t_years = max((expiry_ms - now_ms) / 1000.0 / 31_557_600, 1.0 / 365 / 24)
        gamma = _bs_gamma(spot, strike, t_years, sigma)
        exposure = gamma * o * 1.0 * spot * spot * 0.01
        sign = 1.0 if inst["option_type"] == "call" else -1.0
        per_strike[strike] = per_strike.get(strike, 0.0) + sign * exposure
        if inst["option_type"] == "call":
            call_oi[strike] = call_oi.get(strike, 0.0) + o
        else:
            put_oi[strike] = put_oi.get(strike, 0.0) + o
        expiries.setdefault(expiry_ms, []).append(
            {"strike": strike, "type": inst["option_type"], "oi": o})

    if not per_strike:
        raise RuntimeError("No open option interest found on Deribit.")
    net_gex = sum(per_strike.values())
    # Flip: first strike (ascending) where cumulative net GEX turns positive.
    flip = None
    running = 0.0
    for strike in sorted(per_strike):
        prev = running
        running += per_strike[strike]
        if prev < 0 <= running:
            flip = strike
            break
    call_wall = max(call_oi, key=call_oi.get) if call_oi else None
    put_wall = max(put_oi, key=put_oi.get) if put_oi else None
    # Max pain at the nearest expiry.
    nearest = min(expiries)
    max_pain = None
    best_payout = None
    strikes = sorted({o["strike"] for o in expiries[nearest]})
    for candidate in strikes:
        payout = sum(
            max(candidate - o["strike"], 0) * o["oi"] if o["type"] == "call"
            else max(o["strike"] - candidate, 0) * o["oi"]
            for o in expiries[nearest])
        if best_payout is None or payout < best_payout:
            best_payout, max_pain = payout, candidate
    return {
        "available": True,
        "source": "deribit-computed",
        "net_gex": round(net_gex),
        "flip": flip,
        "call_wall": call_wall,
        "put_wall": put_wall,
        "max_pain": max_pain,
        "spot": spot,
        "assumption": "dealer long calls / short puts; DVOL as single sigma",
    }


def _from_spxlens_meta() -> dict:
    """Fallback: the two numbers SPX Lens publishes in page metadata."""
    html = guardrails.http_get_text(SPXLENS_URL)
    m = re.search(
        r"BTC max pain \$([\d,]+) \([^)]*\) vs \$([\d,]+) spot", html)
    if not m:
        raise RuntimeError("SPX Lens metadata has no max-pain line.")
    return {
        "available": True,
        "source": "spxlens-meta",
        "net_gex": None,
        "flip": None,
        "call_wall": None,
        "put_wall": None,
        "max_pain": float(m.group(1).replace(",", "")),
        "spot": float(m.group(2).replace(",", "")),
        "assumption": "max pain + spot only; GEX unavailable",
    }


def get_gex() -> dict:
    """Returns {"available": True, ...fields} or {"available": False, "reason": ...}."""
    try:
        return _from_deribit()
    except Exception as exc:
        deribit_error = str(exc)
    try:
        out = _from_spxlens_meta()
        out["deribit_error"] = deribit_error
        return out
    except Exception as exc2:
        return {"available": False,
                "reason": f"GEX unavailable (Deribit: {deribit_error}; "
                          f"SPX Lens: {exc2})"}
