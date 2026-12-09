"""Vong R2b: tai tao Zumi V13.0 PP3-Don Gian 4 diem tren vang (xem PREREG_R2.md, phu luc R2b).

MO PHONG tren nen M1, khong phai backtest MT5.
Chay: python sim_r2b_v13.py <thu_muc_du_lieu> <thu_muc_ket_qua>
"""
import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
from sim_r1 import COSTS, PERIODS, EVAL_START, Exec, atr, load, random_baseline, resample, rsi, simulate, split, stats  # noqa: E402
from sim_r2_zumi import mfe_diag, to_signals  # noqa: E402

UP, LO, WAIT, POINTS = 75.0, 25.0, 15, 4


def engine_v13(b):
    r = rsi(b.close, 6).to_numpy()
    h, l, c, a = b.high.to_numpy(), b.low.to_numpy(), b.close.to_numpy(), b.atr.to_numpy()
    tc = b.t_close
    out = []
    for side in (1, -1):
        stage, base_r, base_p, base_x = 0, np.nan, np.nan, None
        for t in range(2, len(b)):
            if side == -1:
                ext = r[t - 1] > r[t - 2] and r[t - 1] > r[t] and r[t - 1] >= UP
                price = h[t - 1]
            else:
                ext = r[t - 1] < r[t - 2] and r[t - 1] < r[t] and r[t - 1] <= LO
                price = l[t - 1]
            if ext:
                pr = r[t - 1]
                if stage == 0:
                    stage, base_r, base_p, base_x = 1, pr, price, t - 1
                else:
                    good = (pr < base_r and price >= base_p) if side == -1 else (pr > base_r and price <= base_p)
                    if good and stage == POINTS - 1:
                        if not np.isnan(a[t]) and a[t] > 0:
                            out.append(dict(side=side, t_known=tc.iloc[t], close=c[t], atr=a[t], src="v13",
                                            candle=False))
                        stage, base_r, base_p, base_x = 0, np.nan, np.nan, None
                    elif good:
                        stage, base_r, base_p, base_x = stage + 1, pr, price, t - 1
                    else:
                        base_r, base_p, base_x = pr, price, t - 1
            if stage >= 1 and base_x is not None and t - base_x > WAIT:
                stage, base_r, base_p, base_x = 0, np.nan, np.nan, None
    return sorted(out, key=lambda s: s["t_known"])


def main(data_dir, out_dir):
    out = Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)
    m1, ev = load(data_dir)
    ex = Exec(m1)
    summary, mfe_rows, verdict = [], [], []
    for tf, rule, tfm in (("M5", "5min", 5), ("M15", "15min", 15)):
        b = resample(m1, rule)
        b["atr"] = atr(b)
        raw = [s for s in engine_v13(b) if s["t_known"] >= EVAL_START]
        print(tf, "tin hieu", len(raw), flush=True)
        d = mfe_diag(raw, ex)
        for per, a_, b_ in PERIODS:
            dd = split(d, a_, b_)
            if len(dd):
                mfe_rows.append(dict(tf=tf, period=per, n=len(dd),
                                     **{f"pct_ge{k}R": round(dd[f"ge{k}R"].mean() * 100, 1) for k in (1, 2, 3)}))
        for tp in (2.0, 3.0):
            name = f"V13_{tf}_TP{int(tp)}"
            sigs = to_signals(raw, name, tp, tfm)
            rows = []
            for cname, (spread, slip) in COSTS.items():
                res = simulate(sigs, ex, spread, slip, single=True, ev=ev)
                rnd = random_baseline(sigs, ex, b, spread, slip) if cname == "base" else None
                for per, a_, b_ in PERIODS:
                    row = dict(variant=name, tf=tf, tp_R=tp, cost=cname, period=per, **stats(split(res, a_, b_)))
                    if rnd is not None:
                        rs = split(rnd, a_, b_)
                        row["rand_R_per_trade"] = round(float(rs.R.mean()), 3) if len(rs) else None
                    rows.append(row)
            summary += rows
            g = pd.DataFrame(rows)
            ok = True
            for per in ("VAL", "HOLDOUT"):
                bse = g[(g.period == per) & (g.cost == "base")].iloc[0]
                stv = g[(g.period == per) & (g.cost == "stress")].iloc[0]
                ok = ok and bool(bse.get("n", 0) >= 30 and bse.R_per_trade > 0 and bse.rand_R_per_trade is not None
                                 and bse.R_per_trade > bse.rand_R_per_trade and stv.R_per_trade >= 0)
            verdict.append(dict(variant=name, primary=(name == "V13_M5_TP3"), verdict="CANDIDATE" if ok else "REJECT"))
            print("  ", name, verdict[-1]["verdict"], flush=True)
    pd.DataFrame(summary).to_csv(out / "summary_r2b.csv", index=False)
    pd.DataFrame(mfe_rows).to_csv(out / "mfe_diag_r2b.csv", index=False)
    pd.DataFrame(verdict).to_csv(out / "verdict_r2b.csv", index=False)


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])
