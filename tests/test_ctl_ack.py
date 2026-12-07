"""Bridge 2.9 report blocks: 'ctl' (applied control) and 'orisk' (open risk by engine): validator + ctl_ack summary."""
import copy
import datetime as dt
import json
import unittest

from helpers import fixture_json, make_root

import ctl_ack
import store_report
from zumi_common import parse_utc

NOW = parse_utc("2026-11-25T16:00:00Z")


def payload_29(ctl=None, orisk=None):
    p = copy.deepcopy(fixture_json("payload_agg.json"))
    p["data"]["ver"] = "2.9"
    p["data"]["ctl"] = ctl if ctl is not None else {"seq": 23, "act": 1, "g_act": 1, "rm": 0.75, "cap": 1.5, "orp": 6.0,
                                                     "side": "both", "pause_all": 0, "exp_h": 30.5}
    p["data"]["orisk"] = orisk if orisk is not None else {"tot": 1.2, "zumi": 0.75, "dj": 0.1, "e1": 0.35, "gb": 0.0,
                                                          "other": 0.0, "no_sl": 0, "max": 2.4, "max_dje1": 0.9}
    return p


class Bridge29ValidatorTest(unittest.TestCase):
    def setUp(self):
        self.root = make_root()

    def test_blocks_kept(self):
        res = store_report.store(self.root, payload_29(), NOW)
        self.assertEqual(res["stripped"], [])
        d = json.loads(res["path"].read_text())["data"]
        self.assertEqual(d["ctl"]["seq"], 23)
        self.assertEqual(d["ctl"]["side"], "both")
        self.assertEqual(d["orisk"]["max_dje1"], 0.9)

    def test_unknown_keys_and_bad_values_stripped(self):
        p = payload_29(ctl={"seq": 5, "rm": 9.0, "side": "long", "price": 3800.5, "act": 3},
                       orisk={"tot": -1, "dj": "x", "ticket": 123, "no_sl": 2})
        res = store_report.store(self.root, p, NOW)
        d = json.loads(res["path"].read_text())["data"]
        self.assertEqual(d["ctl"], {"seq": 5, "rm": 2.0})                     # rm clamped to the bridge maximum
        self.assertEqual(d["orisk"], {"tot": 0.0, "no_sl": 2})
        for k in ("data.ctl.price", "data.ctl.side", "data.ctl.act", "data.orisk.ticket", "data.orisk.dj"):
            self.assertIn(k, res["stripped"])


class CtlAckSummaryTest(unittest.TestCase):
    def rep(self, ts, ctl=None, orisk=None, ver="2.9"):
        data = {"ea": "Zumi", "ver": ver}
        if ctl is not None:
            data["ctl"] = ctl
        if orisk is not None:
            data["orisk"] = orisk
        return {"kind": "ea_agg", "acct": "a1", "ts": ts, "data": data}

    def test_ok_and_warnings(self):
        now = dt.datetime(2026, 12, 7, 12, tzinfo=dt.timezone.utc)
        t = int(now.timestamp())
        ctl = {"seq": 23, "rm": 0.75, "orp": 6.0, "side": "both"}
        reps = [self.rep(t - 7200, {"seq": 23, "g_act": 1, "rm": 0.75, "cap": 1.5, "orp": 6.0},
                         {"tot": 1.0, "dj": 0.5, "e1": 1.0, "gb": 0.2, "no_sl": 1, "max": 6.5, "max_dje1": 2.5}),
                self.rep(t - 3600, {"seq": 23, "g_act": 1, "rm": 0.75, "cap": 1.5, "orp": 6.0},
                         {"tot": 0.5, "dj": 0.0, "e1": 0.0, "gb": 0.0, "no_sl": 0, "max": 1.0, "max_dje1": 0.1})]
        out = "\n".join(ctl_ack.summarize(reps, ctl, 2.0, now))
        self.assertIn("OK (matches control.json)", out)
        self.assertIn("peak in window %: total 6.500 | DJ+E1 2.500", out)
        self.assertIn("WARN: total open risk peaked above the shared cap 6.0", out)
        self.assertIn("WARN: DJ+E1 open risk peaked at 2.500", out)
        self.assertNotIn("GB holds open risk", out)                             # only the latest report's "now" values

    def test_old_bridge_and_stale_seq(self):
        now = dt.datetime(2026, 12, 7, 12, tzinfo=dt.timezone.utc)
        t = int(now.timestamp())
        out = "\n".join(ctl_ack.summarize([self.rep(t, ver="2.8")], {"seq": 23}, 2.0, now))
        self.assertIn("bridge < 2.9", out)
        out = "\n".join(ctl_ack.summarize([self.rep(t, {"seq": 21, "g_act": 1, "rm": 0.75, "cap": 1.5}, None)],
                                          {"seq": 23, "rm": 0.75}, 2.0, now))
        self.assertIn("WARN: differs from control.json", out)


if __name__ == "__main__":
    unittest.main()
