"""Bridge 3.0 report block 'dpp' (daily profit giveback, record only): validator + day_pp summary."""
import copy
import json
import unittest

from helpers import fixture_json, make_root

import day_pp
import store_report
from zumi_common import parse_utc

NOW = parse_utc("2026-11-25T16:00:00Z")
FAM0 = {"zumi": 0.0, "dj": 0.0, "e1": 0.0, "gb": 0.0, "twp": 0.0, "other": 0.0}
NFAM0 = {"zumi": 0, "dj": 0, "e1": 0, "gb": 0, "twp": 0, "other": 0}


def day(d, peak, end, give_by=None, old=None, new=0.0, complete=1, closed=True, **kw):
    rec = {"day": d, "complete": complete, "start_src": "full", "gap_min": 0, "tz_h": 2, "peak_pct": peak,
           ("end_pct" if closed else "cur_pct"): end, "give_pct": round(peak - end, 3) if end is not None else None,
           "retained": round(end / peak, 3) if (end is not None and peak > 0) else None,
           "flip": (1 if peak >= 0.5 and end < 0 else 0) if end is not None else None, "dep_pct": 0.0, "n_ops": 0,
           "give_by": dict(FAM0, **(give_by or {})), "give_old_pct": old if old is not None else
           (round(peak - end, 3) if end is not None else None), "give_new_pct": new,
           "n_open_peak": dict(NFAM0, zumi=2), "n_new_after_peak": 0}
    rec.update(kw)
    return rec


def payload_30(dpp):
    p = copy.deepcopy(fixture_json("payload_agg.json"))
    p["data"]["ver"] = "3.0"
    p["data"]["dpp"] = dpp
    return p


class Bridge30ValidatorTest(unittest.TestCase):
    def setUp(self):
        self.root = make_root()

    def test_block_kept(self):
        dpp = {"prev": day("2026-11-24", 1.2, -0.3, give_by={"zumi": 1.3, "e1": 0.2}),
               "cur": day("2026-11-25", 0.4, 0.1, closed=False)}
        res = store_report.store(self.root, payload_30(dpp), NOW)
        self.assertEqual(res["stripped"], [])
        d = json.loads(res["path"].read_text())["data"]["dpp"]
        self.assertEqual(d["prev"]["end_pct"], -0.3)
        self.assertEqual(d["prev"]["flip"], 1)
        self.assertEqual(d["prev"]["give_by"]["zumi"], 1.3)
        self.assertEqual(d["cur"]["cur_pct"], 0.1)
        self.assertNotIn("end_pct", d["cur"])

    def test_nulls_kept_for_unknown_end(self):
        prev = day("2026-11-24", 0.8, None, complete=0, start_src="late", gap_min=40)
        prev["give_by"] = {f: None for f in FAM0}
        res = store_report.store(self.root, payload_30({"prev": prev, "cur": None}), NOW)
        d = json.loads(res["path"].read_text())["data"]["dpp"]
        self.assertIsNone(d["prev"]["end_pct"])
        self.assertIsNone(d["prev"]["give_pct"])
        self.assertIsNone(d["prev"]["flip"])
        self.assertEqual(d["prev"]["start_src"], "late")
        self.assertEqual(d["prev"]["gap_min"], 40)
        self.assertNotIn("cur", d)

    def test_unknown_keys_stripped_and_clamped(self):
        cur = day("2026-11-25", 0.4, 0.1, closed=False, price=3800.5, ticket=123, peak_time="10:15", gap_min=99999,
                  tz_h=40, n_ops=-3, complete=2, start_src="guess", flip=0.5)
        cur["peak_pct"] = 500.0
        cur["give_by"]["M101"] = 0.2
        cur["give_by"]["zumi"] = "x"
        cur["n_open_peak"]["dj"] = 1.5
        res = store_report.store(self.root, payload_30({"cur": cur, "acct": "x", "prev": "bad"}), NOW)
        d = json.loads(res["path"].read_text())["data"]["dpp"]
        c = d["cur"]
        for k in ("price", "ticket", "peak_time", "complete", "start_src", "flip"):
            self.assertNotIn(k, c)
        self.assertEqual(c["peak_pct"], 100.0)
        self.assertEqual(c["gap_min"], 1440)
        self.assertEqual(c["tz_h"], 14)
        self.assertEqual(c["n_ops"], 0)
        self.assertNotIn("M101", c["give_by"])
        self.assertNotIn("zumi", c["give_by"])
        self.assertNotIn("dj", c["n_open_peak"])
        self.assertNotIn("prev", d)
        for k in ("data.dpp.cur.price", "data.dpp.cur.ticket", "data.dpp.cur.peak_time", "data.dpp.cur.give_by.M101",
                  "data.dpp.cur.give_by.zumi", "data.dpp.cur.n_open_peak.dj", "data.dpp.acct", "data.dpp.prev"):
            self.assertIn(k, res["stripped"])
        self.assertNotIn("3800", json.dumps(d))

    def test_day_must_be_iso(self):
        res = store_report.store(self.root, payload_30({"cur": day("25/11/2026", 0.4, 0.1, closed=False)}), NOW)
        d = json.loads(res["path"].read_text())["data"]
        self.assertNotIn("dpp", d)
        self.assertIn("data.dpp.cur.day", res["stripped"])


class DayPpSummaryTest(unittest.TestCase):
    def rep(self, ts, prev=None, cur=None, acct="a1"):
        return {"kind": "ea_agg", "acct": acct, "ts": ts, "data": {"ea": "Zumi", "ver": "3.0",
                                                                   "dpp": {"prev": prev, "cur": cur}}}

    def test_collect_prefers_closed_record(self):
        reps = [self.rep(1, cur=day("2026-12-01", 0.9, 0.5, closed=False)),
                self.rep(2, cur=day("2026-12-01", 1.0, 0.2, closed=False)),
                self.rep(3, prev=day("2026-12-01", 1.0, -0.1), cur=day("2026-12-02", 0.2, 0.1, closed=False)),
                self.rep(4, prev=None, cur=day("2026-12-01", 3.0, 3.0, closed=False))]   # late 'cur' never replaces 'prev'
        by = day_pp.collect(reps)
        self.assertEqual(by["a1"]["2026-12-01"]["_state"], "closed")
        self.assertEqual(by["a1"]["2026-12-01"]["end_pct"], -0.1)
        self.assertEqual(by["a1"]["2026-12-02"]["_state"], "open")

    def test_summary(self):
        import datetime as dt
        reps = [self.rep(1, prev=day("2026-12-01", 1.2, -0.3, give_by={"zumi": 1.3, "e1": 0.2}, old=1.3, new=0.2)),
                self.rep(2, prev=day("2026-12-02", 0.6, 0.5, give_by={"dj": 0.1}, old=0.1, new=0.0)),
                self.rep(3, prev=day("2026-12-03", 0.7, None, complete=0, start_src="late", gap_min=12)),
                self.rep(4, cur=day("2026-12-04", 0.3, 0.2, closed=False)),
                self.rep(5, prev=day("2026-12-02", 0.6, 0.5, dep_pct=4.8, n_ops=1, give_by={"dj": 0.1}, old=0.1),
                         acct="b2")]
        out = "\n".join(day_pp.summarize(day_pp.collect(reps), dt.date(2026, 12, 1), give_warn=1.0))
        self.assertIn("[a1] 4 day(s): 2 closed with an end value, 2 complete, 2 incomplete or still open", out)
        self.assertIn("flip days (peak >= 0.5 %, end < 0): 1 of 2 [2026-12-01]", out)
        self.assertIn("max 1.500", out)
        self.assertIn("zumi 1.300", out)
        self.assertIn("from positions open at the peak 1.400 %, opened after the peak 0.200 % (88 %", out)
        self.assertIn("WARN: 2026-12-01 gave back 1.5 %", out)
        self.assertIn("incomplete: 2026-12-03 end unknown start late gap 12 min", out)
        self.assertIn("incomplete: 2026-12-04 still open", out)
        self.assertIn("balance operations removed on 1 day(s): 2026-12-02 4.8 % (1)", out)

    def test_no_blocks(self):
        import datetime as dt
        out = day_pp.summarize(day_pp.collect([{"kind": "ea_agg", "acct": "a", "ts": 1, "data": {"ver": "2.9"}}]),
                               dt.date(2026, 12, 1), 1.0)
        self.assertIn("no dpp blocks", out[0])


if __name__ == "__main__":
    unittest.main()
