"""Alignment must only require timeframes that the monitor actually scans."""
import unittest
from btc_reversal import ALIGNMENT_FRAMES, alignment
from smc_monitor import FRAMES


class AlignmentFrames(unittest.TestCase):
    def test_same_frames_as_monitor(self):
        self.assertEqual(FRAMES, ALIGNMENT_FRAMES)

    def test_every_scanned_frame_can_align(self):
        for bias, side, other in (("Bullish", "Long", "Short"), ("Bearish", "Short", "Long")):
            for tf, step in FRAMES.items():
                biases = {k: bias for k, v in FRAMES.items() if v > step}
                expected = ("HTF aligned", "Countertrend candidate") if biases else ("Top timeframe",) * 2
                self.assertEqual((alignment(tf, side, biases), alignment(tf, other, biases)), expected, tf)

    def test_missing_scanned_frame_is_still_incomplete(self):
        biases = {k: "Bullish" for k in FRAMES if k not in ("1M", "4H")}
        self.assertEqual(alignment("1M", "Long", biases), "Incomplete HTF evidence")

    def test_three_minute_chart_still_works(self):
        biases = {k: "Bullish" for k, v in FRAMES.items() if v > 180}
        self.assertEqual(alignment("3M", "Long", biases), "HTF aligned")


if __name__ == "__main__":
    unittest.main()
