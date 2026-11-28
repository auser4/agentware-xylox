"""Display: the summary renders for every signal shape and never crashes."""

import unittest

from agent.display import render_summary


def _neutral():
    return {
        "side": "NEUTRAL", "entry": None, "stopLoss": None, "takeProfit": None,
        "confidence": 60,
        "reasons": ["Mark 59,841; 24h -3.0%.",
                    "Market setups: LONG RR 1.94; SHORT RR 0.44; gate is RR >= 2.0."],
        "risks": ["A level alone does not predict direction."],
        "dvol": {"value": 52.59, "regime": "mid-range", "implication": "..."},
        "invalidation": "Reclaim above 62,201 or break below 58,756 changes the structure.",
        "conditionalSetup": {"side": "SHORT", "trigger": "retest of 62,201 rejected",
                             "entry": 62201, "stopLoss": 62386, "takeProfit": 58756,
                             "rr": 12.64},
        "gaps": [],
    }


class TestDisplay(unittest.TestCase):
    def test_neutral_shows_verdict_and_conditional(self):
        out = render_summary(_neutral())
        self.assertIn("NEUTRAL", out)
        self.assertIn("No trade at market", out)
        self.assertIn("62,201", out)
        self.assertIn("RR 12.64", out)

    def test_long_signal_shows_trade_line(self):
        sig = _neutral()
        sig.update({"side": "LONG", "entry": 60000, "stopLoss": 59500,
                    "takeProfit": 61000, "rr_computed": 2.5,
                    "conditionalSetup": None})
        out = render_summary(sig)
        self.assertIn("LONG @ 60,000", out)
        self.assertIn("SL 59,500", out)
        self.assertIn("TP 61,000", out)
        self.assertIn("RR 2.50", out)

    def test_gaps_are_listed(self):
        sig = _neutral()
        sig["gaps"] = ["DVOL: timeout"]
        out = render_summary(sig)
        self.assertIn("Gaps (missing data)", out)
        self.assertIn("DVOL: timeout", out)

    def test_empty_signal_does_not_crash(self):
        out = render_summary({})
        self.assertIn("NEUTRAL", out)
        self.assertIn("No trade at market", out)

    def test_banner_and_table_present(self):
        out = render_summary(_neutral())
        self.assertIn("XYLOX", out)
        self.assertIn("Verdict", out)
        self.assertIn("Conditional", out)

    def test_color_adds_ansi_only_when_asked(self):
        plain = render_summary(_neutral())
        coloured = render_summary(_neutral(), color=True)
        self.assertNotIn("\033[", plain)
        self.assertIn("\033[", coloured)
        self.assertIn("NEUTRAL", coloured)


if __name__ == "__main__":
    unittest.main()
