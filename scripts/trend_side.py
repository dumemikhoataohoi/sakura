"""Fixed multi-timeframe trend procedure -> recommended control `global.side` (restrict only).

Why: the coordinator must act on a clear trend instead of only reporting it (user request 30/11/2026).
The rule is fixed in advance so every session decides the same way and the outcome can be audited
(blocked entries appear in the EA shadow log with reason SIDE).

Inputs: the newest aggregate report's `mkt.ctx` (bridge 2.4+): tf.{D1,H4,H1}.dir, cds_tf.W1, mv.h4/h24, rev.

Rule v2 (30/11/2026, data-backed): side = direction of the D1 EMA50 slope (tf.D1.dir = sign(EMA50[1]-EMA50[4])
on closed D1 bars, the same value the EA reports): D1 dir -1 -> `sell`, +1 -> `buy`, 0 or missing -> `both`.
Evidence (rx/ea161v181, FULL130 candidate pool 1.3M signals): blocking candidates against the D1 slope raised the
mean R of the kept trades in all four periods 2023-01..2024-06 / 2024H2 / 2025-01..11 / 2025-12..2026-11
(blocked trades were worse every time) and raised the summed R in each period; it blocks about half of the candidates.
The H4/H1 slopes were NOT used: on 30/11 they pointed up during the London rally while D1 pointed down,
and the 7 rules tested showed no gain from requiring them. W1 and the moves are reported for context only.
Research note: this is a risk tool; the EA's composite CDS showed no edge (rx/ea161v133).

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



def _sign(x) -> int:
    try:
        v = float(x)
    except (TypeError, ValueError):
        return 0
    return (v > 0) - (v < 0)


def decide_side(ctx: dict, current: str = "both") -> tuple[str, list[str]]:
    """Return (side, reasons) from an EA mkt.ctx block. Pure function, no I/O. `current` is reported only."""
    tf = ctx.get("tf") or {}
    d1 = _sign((tf.get("D1") or {}).get("dir"))
    h4 = _sign((tf.get("H4") or {}).get("dir"))
    h1 = _sign((tf.get("H1") or {}).get("dir"))
    w1 = _sign((ctx.get("cds_tf") or {}).get("W1"))
    mv = ctx.get("mv") or {}
    why = [f"D1 slope {d1:+d}", f"(context: W1 {w1:+d}, H4 {h4:+d}, H1 {h1:+d}, "
           f"mv24 {float(mv.get('h24') or 0.0):+.2f} ATR, mv4 {float(mv.get('h4') or 0.0):+.2f} ATR)"]
    if d1 < 0:
        return "sell", why + ["D1 EMA50 slope down: sell only"]
    if d1 > 0:
        return "buy", why + ["D1 EMA50 slope up: buy only"]
    return "both", why + ["D1 slope flat or missing: both sides"]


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
