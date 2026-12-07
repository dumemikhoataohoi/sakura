#!/usr/bin/env python3
"""Daily profit giveback per account (bridge 3.0 report block "dpp", record only).

Every aggregate report of bridge 3.0 carries "dpp": {"prev": <last closed trade-server day>, "cur": <day so far>}.
Values are % of the day-start equity (deposits / withdrawals removed) and counts; no times, prices or tickets.
This script keeps, for each account and day, the closed record ("prev") when one was reported, else the last
"cur" seen (marked "open": the day never closed in a report), and summarises the last N days:
flip days (peak >= 0.5 % and the day ended below 0), giveback, profit retained, giveback by engine family and
whether it came from positions open at the peak or opened after it. Incomplete days are counted and listed, never
filled in. Information only: nothing here changes control.json or any order.

Usage:
  python scripts/day_pp.py                  # last 30 days, every account
  python scripts/day_pp.py --days 60 --give-warn 1.0
"""
from __future__ import annotations

import argparse
import datetime as dt
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import reports_lib as rl  # noqa: E402
from zumi_common import repo_root, utc_now  # noqa: E402

FAMS = ("zumi", "dj", "e1", "gb", "twp", "other")


def collect(reports: list[dict]) -> dict[str, dict[str, dict]]:
    """{acct: {day: record}}; a closed record ('prev') always wins over a running one ('cur')."""
    out: dict[str, dict[str, dict]] = {}
    for r in sorted(reports, key=lambda x: (x.get("ts", 0), x.get("part", 1))):
        if r.get("kind") != "ea_agg":
            continue
        dpp = (r.get("data") or {}).get("dpp")
        if not isinstance(dpp, dict):
            continue
        days = out.setdefault(str(r.get("acct", "?")), {})
        cur = dpp.get("cur")
        if isinstance(cur, dict) and cur.get("day"):
            old = days.get(cur["day"])
            if old is None or old.get("_state") == "open":
                days[cur["day"]] = dict(cur, _state="open")
        prev = dpp.get("prev")
        if isinstance(prev, dict) and prev.get("day"):
            days[prev["day"]] = dict(prev, _state="closed")
    return out


def _f(x) -> float | None:
    return None if x is None else float(x)


def summarize(by_acct: dict[str, dict[str, dict]], first: dt.date, give_warn: float) -> list[str]:
    lines: list[str] = []
    if not by_acct:
        return ["no dpp blocks in the window (bridge < 3.0, or no aggregate reports)"]
    for acct, days in sorted(by_acct.items()):
        recs = [d for k, d in sorted(days.items()) if k >= first.isoformat()]
        if not recs:
            continue
        closed = [d for d in recs if d["_state"] == "closed" and d.get("end_pct") is not None]
        full = [d for d in closed if d.get("complete") == 1]
        incomplete = [d for d in recs if d["_state"] != "closed" or d.get("complete") != 1]
        lines.append(f"\n[{acct}] {len(recs)} day(s): {len(closed)} closed with an end value, {len(full)} complete, "
                     f"{len(incomplete)} incomplete or still open")
        if not closed:
            lines.append("  no closed day yet")
        else:
            flips = [d for d in closed if d.get("flip") == 1]
            gives = [_f(d.get("give_pct")) or 0.0 for d in closed]
            prof = [d for d in closed if (_f(d.get("peak_pct")) or 0.0) > 0]
            ret = [_f(d["retained"]) for d in prof if d.get("retained") is not None]
            tot_give = sum(gives)
            lines.append(f"  flip days (peak >= 0.5 %, end < 0): {len(flips)} of {len(closed)}"
                         + (f" [{', '.join(d['day'] for d in flips)}]" if flips else ""))
            lines.append(f"  giveback % of day-start equity: mean {tot_give / len(closed):.3f}, max {max(gives):.3f}, "
                         f"sum {tot_give:.3f}")
            if ret:
                ret_s = sorted(ret)
                lines.append(f"  profit retained (end / peak profit) on {len(ret)} day(s) with a profitable peak: "
                             f"median {ret_s[len(ret_s) // 2]:.2f}, mean {sum(ret) / len(ret):.2f}")
            fam = {f: 0.0 for f in FAMS}
            old = new = 0.0
            for d in closed:
                for f in FAMS:
                    fam[f] += _f((d.get("give_by") or {}).get(f)) or 0.0
                old += _f(d.get("give_old_pct")) or 0.0
                new += _f(d.get("give_new_pct")) or 0.0
            lines.append("  giveback by family (sum %): " + " ".join(f"{f} {fam[f]:.3f}" for f in FAMS))
            share = f" ({old / (old + new) * 100:.0f} % from positions open at the peak)" if old + new > 0 else ""
            lines.append(f"  from positions open at the peak {old:.3f} %, opened after the peak {new:.3f} %{share}")
            deps = [d for d in closed if (d.get("n_ops") or 0) > 0]
            if deps:
                lines.append(f"  balance operations removed on {len(deps)} day(s): "
                             + ", ".join(f"{d['day']} {d.get('dep_pct')} % ({d.get('n_ops')})" for d in deps))
            big = [d for d in closed if (_f(d.get("give_pct")) or 0.0) > give_warn]
            for d in big:
                lines.append(f"  WARN: {d['day']} gave back {d.get('give_pct')} % (peak {d.get('peak_pct')} %, end "
                             f"{d.get('end_pct')} %, complete {d.get('complete')})")
        for d in incomplete:
            why = "still open (no closed record yet)" if d["_state"] != "closed" else \
                ("end unknown" if d.get("end_pct") is None else "") + \
                (f" start {d.get('start_src')}" if d.get("start_src") == "late" else "") + \
                (f" gap {d.get('gap_min')} min" if (d.get("gap_min") or 0) > 0 else "")
            lines.append(f"  incomplete: {d['day']} {why.strip()}")
    return lines or ["no dpp records in the window"]


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--days", type=int, default=30)
    ap.add_argument("--give-warn", type=float, default=1.0, help="list days that gave back more than this %%")
    a = ap.parse_args(argv)
    root = repo_root()
    now = utc_now()
    first = (now - dt.timedelta(days=max(1, a.days) - 1)).date()
    # One day more of reports: the closed record of a day arrives in the next day's reports.
    reps = rl.load_reports(root, first, (now + dt.timedelta(days=1)).date())
    print("\n".join(summarize(collect(reps), first - dt.timedelta(days=1), a.give_warn)))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
