"""Public market-data fetchers. No keys, no logins, read-only.

Every fetcher degrades gracefully: on failure it returns
{"available": False, "reason": ...} instead of crashing the run, and the
analysis records the gap honestly (block 7 of the template).
"""

from .bitget import get_candles
from .deribit import get_dvol, get_index_price
from .gex import get_gex
from .hyperliquid import get_perp_context

__all__ = ["get_candles", "get_dvol", "get_index_price", "get_gex", "get_perp_context"]
