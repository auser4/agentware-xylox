"""Human-readable summary of a signal, printed after the JSON in demo mode.

The JSON stays the machine-readable record (and the audit trail); this
summary is the screen a human — or a judge watching the demo video —
actually reads. Style: a big ASCII banner, a two-column snapshot table
and plain bullets — the Store CLI look, terminal-native. ASCII only, so
it renders identically in cmd, PowerShell and Windows Terminal. Colours
are ANSI and only emitted when stdout is a terminal (never into a pipe
or a file). Display only: it never changes a signal.
"""

from __future__ import annotations

from . import config

WIDTH = 50

_BANNER_LETTERS = {
    "X": ["\\   /", " \\ / ", "  X  ", " / \\ ", "/   \\"],
    "Y": ["\\   /", " \\ / ", "  |  ", "  |  ", "  |  "],
    "L": ["|    ", "|    ", "|    ", "|    ", "|___ "],
    "O": [" ___ ", "/   \\", "|   |", "|   |", "\\___/"],
}

_BOLD = "\033[1m"
_CYAN = "\033[96m"
_GREEN = "\033[92m"
_RED = "\033[91m"
_YELLOW = "\033[93m"
_RESET = "\033[0m"

_SIDE_COLOR = {"LONG": _GREEN, "SHORT": _RED, "NEUTRAL": _YELLOW}


def _banner(word: str) -> str:
    return "\n".join(
        " ".join(_BANNER_LETTERS[ch][i] for ch in word) for i in range(5)
    )


def _paint(text: str, code: str, enabled: bool) -> str:
    return f"{code}{text}{_RESET}" if enabled else text


def _money(value) -> str:
    try:
        return f"{float(value):,.0f}"
    except (TypeError, ValueError):
        return "n/a"


def _rr(value) -> str:
    try:
        return f"{float(value):.2f}"
    except (TypeError, ValueError):
        return "n/a"


def render_summary(signal: dict, color: bool = False) -> str:
    """Render a signal as a short readable summary. Never raises on a
    half-empty signal — missing fields print as n/a or are skipped."""
    side = signal.get("side") or "NEUTRAL"
    confidence = signal.get("confidence")
    conf_txt = f"{confidence}%" if isinstance(confidence, (int, float)) else "n/a"
    reasons = signal.get("reasons") or []
    dvol = signal.get("dvol") or {}

    side_txt = _paint(side, _SIDE_COLOR.get(side, _YELLOW) + _BOLD, color)
    banner = _paint(_banner("XYLOX"), _CYAN + _BOLD, color)
    head = _paint("XYLOX - options-speaking market analyst (BTC)", _BOLD, color)

    if side in {"LONG", "SHORT"}:
        trade = (
            f"{side} @ {_money(signal.get('entry'))} - "
            f"SL {_money(signal.get('stopLoss'))}, "
            f"TP {_money(signal.get('takeProfit'))}, "
            f"RR {_rr(signal.get('rr_computed'))}"
        )
    elif any("unavailable" in str(r).lower() for r in reasons):
        trade = "No trade at market - no live data."
    else:
        trade = (
            f"No trade at market - RR gate not met "
            f"(needs RR >= {config.RR_MIN})."
        )

    if dvol.get("value") is not None:
        try:
            dvol_txt = f"{float(dvol['value']):.2f} - {dvol.get('regime', 'n/a')}"
        except (TypeError, ValueError):
            dvol_txt = str(dvol.get("regime", "n/a"))
    elif dvol.get("regime"):
        dvol_txt = str(dvol["regime"])
    else:
        dvol_txt = "n/a"

    cond = signal.get("conditionalSetup") or {}
    if cond:
        cond_txt = (
            f"{cond.get('side')} - {cond.get('trigger')}; "
            f"entry {_money(cond.get('entry'))}, "
            f"SL {_money(cond.get('stopLoss'))}, "
            f"TP {_money(cond.get('takeProfit'))}, RR {_rr(cond.get('rr'))}"
        )
    else:
        cond_txt = "none"

    rows = [
        ("Verdict", f"{side_txt} (confidence {conf_txt})"),
        ("DVOL", dvol_txt),
        ("Trade", trade),
        ("Conditional", cond_txt),
    ]
    label_w = max(len(label) for label, _ in rows)
    table = "\n".join(f"{label:<{label_w}}  {value}" for label, value in rows)

    lines = [
        banner,
        head,
        "=" * WIDTH,
        table,
        "-" * WIDTH,
        "Why:",
    ]
    if reasons:
        lines.extend(f"  - {r}" for r in reasons)
    else:
        lines.append("  - (no reasons recorded)")

    risks = signal.get("risks") or []
    if risks:
        lines.append("-" * WIDTH)
        lines.append("Watch out:")
        lines.extend(f"  - {r}" for r in risks)

    gaps = signal.get("gaps") or []
    if gaps:
        lines.append("-" * WIDTH)
        lines.append("Gaps (missing data):")
        lines.extend(f"  - {g}" for g in gaps)

    invalidation = signal.get("invalidation")
    if invalidation:
        lines.append("-" * WIDTH)
        lines.append(f"Invalidation: {invalidation}")

    lines.append("=" * WIDTH)
    return "\n".join(lines)
