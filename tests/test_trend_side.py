"""Fixed multi-timeframe side rule (scripts/trend_side.py). Offline, pure function."""
import unittest

import helpers  # noqa: F401  (adds scripts/ to sys.path)
from trend_side import decide_side


def ctx(w1, d1, h4, h1, h24=0.0, h4m=0.0, rev=()):
    return {"cds_tf": {"W1": w1}, "tf": {"D1": {"dir": d1}, "H4": {"dir": h4}, "H1": {"dir": h1}},
            "mv": {"h24": h24, "h4": h4m}, "rev": list(rev)}


class TrendSide(unittest.TestCase):
    def test_enter_sell_when_aligned_and_confirmed(self):
        self.assertEqual(decide_side(ctx(-89, -1, -1, -1))[0], "sell")
        self.assertEqual(decide_side(ctx(-89, -1, -1, 1, h24=-1.4))[0], "sell")

    def test_no_entry_without_confirmation_or_alignment(self):
        self.assertEqual(decide_side(ctx(-89, -1, -1, 1, h24=-0.2))[0], "both")
        self.assertEqual(decide_side(ctx(-89, -1, 1, -1))[0], "both")
        self.assertEqual(decide_side(ctx(30, -1, -1, -1))[0], "both")

    def test_mirror_buy(self):
        self.assertEqual(decide_side(ctx(50, 1, 1, 1))[0], "buy")

    def test_keep_and_release(self):
        self.assertEqual(decide_side(ctx(-89, -1, -1, 1, h4m=-0.5, rev=["H4:PIN_BULL"]), "sell")[0], "sell")
        self.assertEqual(decide_side(ctx(-89, -1, -1, 1, h4m=0.4, rev=["H4:PIN_BULL"]), "sell")[0], "both")
        self.assertEqual(decide_side(ctx(-89, -1, 1, 1), "sell")[0], "both")
        self.assertEqual(decide_side(ctx(-89, -1, -1, 1, h24=0.1), "sell")[0], "sell")

    def test_missing_data_is_both(self):
        self.assertEqual(decide_side({})[0], "both")


if __name__ == "__main__":
    unittest.main()
