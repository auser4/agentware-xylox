"""Deribit public API: DVOL volatility index + BTC index price.

Endpoints need no key. get_volatility_index_data REQUIRES start/end
timestamps (milliseconds), otherwise it answers 400.
"""

from __future__ import annotations

import time

from agent import guardrails

BASE = "https://www.deribit.com/api/v2"


def get_dvol(currency: str = "BTC", hours: int = 72,
             resolution: str = "3600") -> dict:
    """Hourly DVOL closes for the last `hours` hours.

    Returns {"available": True, "value": latest, "recent": [closes],
    "history": [(ts_ms, close), ...]} or {"available": False, "reason": ...}.
    """
    end_ms = int(time.time() * 1000)
    start_ms = end_ms - hours * 3600 * 1000
    url = (f"{BASE}/public/get_volatility_index_data?currency={currency}"
           f"&start_timestamp={start_ms}&end_timestamp={end_ms}"
           f"&resolution={resolution}")
    try:
        data = guardrails.http_get_json(url)
        rows = data["result"]["data"]
        history = [(int(r[0]), float(r[4])) for r in rows if len(r) >= 5]
        if not history:
            return {"available": False, "reason": "Deribit returned no DVOL rows."}
        closes = [c for _, c in history]
        return {"available": True, "value": closes[-1], "recent": closes,
                "history": history}
    except Exception as exc:
        return {"available": False, "reason": f"Deribit DVOL fetch failed: {exc}"}


def get_index_price(currency: str = "BTC") -> dict:
    """Deribit index price (e.g. btc_usd)."""
    url = f"{BASE}/public/get_index_price?index_name={currency.lower()}_usd"
    try:
        data = guardrails.http_get_json(url)
        return {"available": True, "value": float(data["result"]["index_price"])}
    except Exception as exc:
        return {"available": False, "reason": f"Deribit index fetch failed: {exc}"}
