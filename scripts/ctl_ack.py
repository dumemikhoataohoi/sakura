#!/usr/bin/env python3
"""Control acknowledgement and open risk of every engine, per account (bridge 2.9 report blocks "ctl" / "orisk").

After each control change the coordinator runs this to confirm the EA applied the new seq and multiplier, and on every
coordination run to watch the open risk of DJ and E1 (they send orders outside the EA's shared open-risk cap).

Usage:
  python scripts/ctl_ack.py                 # last 2 days of reports, every account
  python scripts/ctl_ack.py --days 7 --dje1-warn 2.0
Exit code 0 always (information only); WARN lines mark what needs attention.
"""
from __future__ import annotations

import argparse
import datetime as dt
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import reports_lib as rl  # noqa: E402
import vault  # noqa: E402
from zumi_common import UTC, repo_root, utc_now  # noqa: E402


def control_now(root: Path) -> dict:
    p = root / "control" / "control.json"
    if not vault.exists(p):
        return {}
    c = json.loads(vault.read_text(p))
    g = c.get("global") or {}
    return {"seq": c.get("seq"), "rm": g.get("risk_mult"), "orp": g.get("open_risk_pct"), "side": g.get("side") or "both"}


def summarize(reports: list[dict], ctl: dict, dje1_warn: float, now: dt.datetime) -> list[str]:
    by_acct: dict = {}
    for r in sorted(reports, key=lambda x: x["ts"]):
        if r.get("kind") == "ea_agg":
            by_acct.setdefault(r["acct"], []).append(r)
    lines = [f"control.json now: seq {ctl.get('seq')} risk_mult {ctl.get('rm')} open_risk_pct {ctl.get('orp')} "
             f"side {ctl.get('side')}"]
    if not by_acct:
        lines.append("no aggregate reports in the window")
    for acct, reps in sorted(by_acct.items()):
        last = reps[-1]
        d = last["data"]
        age_h = (now.timestamp() - last["ts"]) / 3600
        head = f"\n[{acct}] EA {d.get('ea', '?')} bridge {d.get('ver', '?')}, last report {age_h:.1f} h ago"
        lines.append(head)
        withc = [r for r in reps if r["data"].get("ctl")]
        if not withc:
            lines.append("  ctl: not in the reports (bridge < 2.9): confirm the applied seq from the Experts log "
                         "('ZumiGitHubBridge control: applying seq N')")
        else:
            c = withc[-1]["data"]["ctl"]
            ok = c.get("seq") == ctl.get("seq") and c.get("g_act") == 1
            lines.append(f"  ctl applied: seq {c.get('seq')} active {c.get('act')} global {c.get('g_act')} risk_mult "
                         f"{c.get('rm')} (cap x{c.get('cap')}) open_risk_pct {c.get('orp')} side {c.get('side')} "
                         f"pause_all {c.get('pause_all')} expires in {c.get('exp_h')} h -> "
                         + ("OK (matches control.json)" if ok else "WARN: differs from control.json "
                            "(EA not yet polled, or not received)"))
            if ctl.get("rm") is not None and c.get("rm") is not None and c.get("g_act") == 1 \
                    and abs(float(c["rm"]) - min(float(ctl["rm"]), float(c.get("cap") or 0))) > 1e-6:
                lines.append("  WARN: applied risk_mult differs from min(control risk_mult, EA cap)")
        witho = [r for r in reps if r["data"].get("orisk")]
        if not witho:
            lines.append("  orisk: not in the reports (bridge < 2.9): DJ / E1 open risk only from the account history")
            continue
        o = witho[-1]["data"]["orisk"]
        peak = max(float(r["data"]["orisk"].get("max", 0) or 0) for r in witho)
        peak_dje1 = max(float(r["data"]["orisk"].get("max_dje1", 0) or 0) for r in witho)
        lines.append(f"  open risk now %: total {o.get('tot')} | zumi {o.get('zumi')} dj {o.get('dj')} e1 {o.get('e1')} "
                     f"gb {o.get('gb')} twp {o.get('twp', '-')} other {o.get('other')} | no SL {o.get('no_sl')}")
        if o.get("twp_shadow") is not None:   # bridge 3.1: TWP virtual positions, not in total (no real order)
            lines.append(f"  TWP shadow (virtual) open risk %: {o.get('twp_shadow')} | total + shadow "
                         f"{float(o.get('tot') or 0) + float(o.get('twp_shadow') or 0):.3f}")
        lines.append(f"  peak in window %: total {peak:.3f} | DJ+E1 {peak_dje1:.3f} ({len(witho)} reports)")
        orp = (withc[-1]["data"]["ctl"].get("orp") if withc else None) or ctl.get("orp")
        if orp and peak > float(orp) + 1e-9:
            lines.append(f"  WARN: total open risk peaked above the shared cap {orp} % (DJ / E1 are outside it)")
        if peak_dje1 > dje1_warn:
            lines.append(f"  WARN: DJ+E1 open risk peaked at {peak_dje1:.3f} % (> {dje1_warn} %)")
        if (o.get("gb") or 0) > 0:
            lines.append("  WARN: GB holds open risk: GB should run in shadow (no real orders)")
        if (o.get("no_sl") or 0) > 0:
            lines.append(f"  WARN: {o.get('no_sl')} open position(s) without SL (risk unknown)")
    return lines


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--days", type=int, default=2)
    ap.add_argument("--dje1-warn", type=float, default=2.0, help="warn when DJ+E1 open risk peaks above this %%")
    a = ap.parse_args(argv)
    root = repo_root()
    now = utc_now()
    reps = rl.load_reports(root, (now - dt.timedelta(days=max(1, a.days) - 1)).date(), now.date())
    print("\n".join(summarize(reps, control_now(root), a.dje1_warn, now)))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
