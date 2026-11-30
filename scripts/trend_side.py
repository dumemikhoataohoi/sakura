"""Fixed multi-timeframe trend procedure -> recommended control `global.side` (restrict only).

Why: the coordinator must act on a clear trend instead of only reporting it (user request 30/11/2026).
The rule is fixed in advance so every session decides the same way and the outcome can be audited
(blocked entries appear in the EA shadow log with reason SIDE).

Inputs: the newest aggregate report's `mkt.ctx` (bridge 2.4+): tf.{D1,H4,H1}.dir, cds_tf.W1, mv.h4/h24, rev.

Rule (down side; up is the exact mirror):
  1. core   : W1 score < 0 AND D1 dir = -1 AND H4 dir = -1
  2. confirm: H1 dir = -1 OR the last 24 h moved <= -0.5 ATR
  3. enter `sell` when core AND confirm.
  4. while `sell` is active it is kept as long as D1 = -1 and H4 = -1, unless a bullish H4 reversal
     (H4 ENGULF_BULL / PIN_BULL / DIV_BULL / SWEEP_LO) is confirmed by H1 dir = +1 AND the last 4 h moved up (> 0).
  5. anything else -> `both`.
Research note: the EA's own direction score had no reliable out-of-sample edge (rx/ea161v133, AUC ~0.51),
so this is a risk tool against fighting a clear trend, not a profit signal. Measure it with the shadow log.

Usage: python scripts/trend_side.py [--current sell|buy|both] [--max-age-h 6]
"""
from __future__ import annotations

import argparse
import datetime as dt
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import reports_lib as rl  # noqa: E402

REV_UP = ("H4:ENGULF_BULL", "H4:PIN_BULL", "H4:DIV_BULL", "H4:SWEEP_LO")
REV_DN = ("H4:ENGULF_BEAR", "H4:PIN_BEAR", "H4:DIV_BEAR", "H4:SWEEP_HI")


def _sign(x) -> int:
    try:
        v = float(x)
    except (TypeError, ValueError):
        return 0
    return (v > 0) - (v < 0)


def decide_side(ctx: dict, current: str = "both") -> tuple[str, list[str]]:
    """Return (side, reasons) from an EA mkt.ctx block. Pure function, no I/O."""
    tf = ctx.get("tf") or {}
    d1 = _sign((tf.get("D1") or {}).get("dir"))
    h4 = _sign((tf.get("H4") or {}).get("dir"))
    h1 = _sign((tf.get("H1") or {}).get("dir"))
    w1 = _sign((ctx.get("cds_tf") or {}).get("W1"))
    mv = ctx.get("mv") or {}
    h24 = float(mv.get("h24") or 0.0)
    h4m = float(mv.get("h4") or 0.0)
    rev = set(ctx.get("rev") or [])
    why = [f"W1 {w1:+d}", f"D1 {d1:+d}", f"H4 {h4:+d}", f"H1 {h1:+d}", f"mv24 {h24:+.2f} ATR", f"mv4 {h4m:+.2f} ATR"]

    for sd, side, opp_rev in ((-1, "sell", REV_UP), (1, "buy", REV_DN)):
        if current == side:
            if d1 == sd and h4 == sd:
                rv = sorted(rev & set(opp_rev))
                if rv and h1 == -sd and h4m * sd < 0:
                    return "both", why + [f"release: {rv[0]} confirmed by H1 and the 4 h move"]
                return side, why + ["keep: D1 and H4 still agree"]
            return "both", why + ["release: D1 or H4 no longer agrees"]
    for sd, side in ((-1, "sell"), (1, "buy")):
        core = w1 == sd and d1 == sd and h4 == sd
        confirm = h1 == sd or h24 * sd >= 0.5
        if core and confirm:
            return side, why + ["enter: W1, D1 and H4 agree and H1 or the 24 h move confirms"]
    return "both", why + ["no clear multi-timeframe trend"]


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--root", default=str(Path(__file__).resolve().parent.parent))
    ap.add_argument("--current", default="both", choices=("both", "buy", "sell", "auto"))
    ap.add_argument("--max-age-h", type=float, default=6.0)
    a = ap.parse_args(argv)
    root = Path(a.root)
    now = dt.datetime.now(dt.timezone.utc)
    reps = [r for r in rl.load_reports(root, now.date() - dt.timedelta(days=2), now.date() + dt.timedelta(days=1))
            if r.get("kind") == "ea_agg" and r.get("ts", 0) >= now.timestamp() - a.max_age_h * 3600]
    ctxs = [((r.get("data") or {}).get("mkt") or {}).get("ctx") for r in reps]
    ctxs = [c for c in ctxs if c and c.get("tf")]
    if not ctxs:
        print(json.dumps({"side": "both", "reasons": ["no fresh mkt.ctx: keep both"]}, sort_keys=True))
        return 0
    side, why = decide_side(ctxs[-1], a.current)
    print(json.dumps({"side": side, "current": a.current, "reasons": why}, ensure_ascii=False, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
