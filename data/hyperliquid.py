"""Hyperliquid public API: perp funding, open interest, mark price.

POST /info {"type": "metaAndAssetCtxs"} returns [meta, assetCtxs];
BTC is the first asset in the universe. No key needed.

Note: this VM's urllib truncates some large responses (IncompleteRead),
so a curl fallback is used when the stdlib read fails.
"""

from __future__ import annotations

import json
import subprocess

from agent import guardrails

URL = "https://api.hyperliquid.xyz/info"


def _post_via_curl(payload: dict) -> dict | list:
    """curl fallback for large responses urllib truncates."""
    guardrails.assert_allowed_url(URL)
    proc = subprocess.run(
        ["curl", "-s", "-m", "20", "-X", "POST", URL,
         "-H", "Content-Type: application/json",
         "-d", json.dumps(payload)],
        capture_output=True, text=True, timeout=25)
    if proc.returncode != 0:
        raise RuntimeError(f"curl failed: {proc.stderr.strip()[:200]}")
    return json.loads(proc.stdout)


def get_perp_context(symbol: str = "BTC") -> dict:
    """Returns {"available": True, "funding": ..., "openInterest": ...,
    "markPx": ..., "prevDayPx": ...} or an unavailable dict."""
    try:
        meta, ctxs = guardrails.http_post_json(URL, {"type": "metaAndAssetCtxs"})
    except Exception:
        try:
            meta, ctxs = _post_via_curl({"type": "metaAndAssetCtxs"})
        except Exception as exc:
            return {"available": False, "reason": f"Hyperliquid fetch failed: {exc}"}
    try:
        universe = meta["universe"]
        idx = next(i for i, a in enumerate(universe) if a["name"] == symbol)
        ctx = ctxs[idx]
        return {
            "available": True,
            "funding": float(ctx["funding"]),
            "openInterest": float(ctx["openInterest"]),
            "markPx": float(ctx["markPx"]),
            "prevDayPx": float(ctx["prevDayPx"]),
        }
    except Exception as exc:
        return {"available": False, "reason": f"Hyperliquid parse failed: {exc}"}
