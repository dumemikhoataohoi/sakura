"""D1-slope side rule (scripts/trend_side.py). Offline, pure function."""
import unittest

import helpers  # noqa: F401  (adds scripts/ to sys.path)
from trend_side import decide_side


def ctx(d1, h4=0, h1=0, w1=0):
    return {"cds_tf": {"W1": w1}, "tf": {"D1": {"dir": d1}, "H4": {"dir": h4}, "H1": {"dir": h1}}, "mv": {}}


class TrendSide(unittest.TestCase):
    def test_follows_d1_slope(self):
        self.assertEqual(decide_side(ctx(-1, h4=1, h1=1))[0], "sell")   # 30/11 London: H4/H1 up, D1 down
        self.assertEqual(decide_side(ctx(1, h4=-1))[0], "buy")
        self.assertEqual(decide_side(ctx(0))[0], "both")

    def test_missing_data_is_both(self):
        self.assertEqual(decide_side({})[0], "both")
        self.assertEqual(decide_side({"tf": {"D1": {"dir": None}}})[0], "both")


if __name__ == "__main__":
    unittest.main()
