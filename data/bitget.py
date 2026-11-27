"""Bitget public API: 1H candles for the perp symbol (default BTCUSDT).

Endpoint: GET /api/v2/mix/market/candles?symbol=...&productType=USDT-FUTURES
&granularity=1H&limit=N. Rows are [ts, open, high, low, close, volume, ...]
and arrive newest-first; we sort ascending.
"""

from __future__ import annotations

from agent import guardrails

BASE = "https://api.bitget.com/api/v2"


def get_candles(symbol: str = "BTCUSDT", granularity: str = "1H",
                limit: int = 120) -> dict:
    """Returns {"available": True, "candles": [...]} or an unavailable dict."""
    url = (f"{BASE}/mix/market/candles?symbol={symbol}"
           f"&productType=USDT-FUTURES&granularity={granularity}&limit={limit}")
    try:
        data = guardrails.http_get_json(url)
        rows = data["data"]
        candles = [{
            "ts": int(r[0]),
            "open": float(r[1]), "high": float(r[2]), "low": float(r[3]),
            "close": float(r[4]), "volume": float(r[5]),
        } for r in rows]
        candles.sort(key=lambda c: c["ts"])
        if not candles:
            return {"available": False, "reason": "Bitget returned no candles."}
        return {"available": True, "candles": candles}
    except Exception as exc:
        return {"available": False, "reason": f"Bitget candles fetch failed: {exc}"}
