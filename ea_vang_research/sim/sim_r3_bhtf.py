"""R3-B: engine B (FVG + retest) tren khung lon. Xem PREREG_R3.md muc R3-B. MO PHONG, khong phai MT5."""
import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
from sim_r1 import COSTS, EVAL_START, PERIODS, Exec, atr, attach_h1, load, random_baseline, resample, sig, simulate, split, stats  # noqa: E402


def engine_Bx(big, small, trend, name, tf_min):
    big = big.copy()
    tr = trend.copy()
    tr["e50"] = tr.close.ewm(span=50, adjust=False).mean()
    tr["e200"] = tr.close.ewm(span=200, adjust=False).mean()
    big = attach_h1(big, tr.rename(columns={"e50": "h1_e50", "e200": "h1_e200"}), ["h1_e50", "h1_e200"]).reset_index(drop=True)
    t_s = small.t_close.to_numpy()
    out = []
    for i in range(2, len(big)):
        r, r2 = big.iloc[i], big.iloc[i - 2]
        if np.isnan(r.atr) or np.isnan(r.h1_e200):
            continue
        up = r.h1_e50 > r.h1_e200
        bull = up and r.low > r2.high and (r.low - r2.high) >= 0.1 * r.atr
        bear = (not up) and r.high < r2.low and (r2.low - r.high) >= 0.1 * r.atr
        if not (bull or bear):
            continue
        top, bot = (r.low, r2.high) if bull else (r2.low, r.high)
        j0 = np.searchsorted(t_s, r.t_close, side="right")
        for j in range(j0, min(j0 + 8, len(small))):
            b = small.iloc[j]
            if np.isnan(b.atr):
                break
            if bull:
                if b.close < bot:
                    break
                if b.low <= top and b.close > top:
                    out.append(sig(name, 1, b.t_close, bot - 0.2 * b.atr, tp_r=1.5, timeout=48, ref_price=b.close, tf_min=tf_min))
                    break
            else:
                if b.close > top:
                    break
                if b.high >= bot and b.close < bot:
                    out.append(sig(name, -1, b.t_close, top + 0.2 * b.atr, tp_r=1.5, timeout=48, ref_price=b.close, tf_min=tf_min))
                    break
    return out


def main(data_dir, out_dir):
    out = Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)
    m1, ev = load(data_dir)
    ex = Exec(m1)
    bars = {k: resample(m1, r) for k, r in (("M15", "15min"), ("H1", "1h"), ("H4", "4h"), ("D1", "1D"))}
    for b in bars.values():
        b["atr"] = atr(b)
    sets = {"B_H1": engine_Bx(bars["H1"], bars["M15"], bars["H4"], "B_H1", 15),
            "B_H4": engine_Bx(bars["H4"], bars["H1"], bars["D1"], "B_H4", 60)}
    rows, verdict = [], []
    for name, ss in sets.items():
        ss = [s for s in ss if s["t_known"] >= EVAL_START]
        print(name, len(ss), flush=True)
        for tp in (1.5, 2.0):
            sg = [dict(s, tp_r=tp) for s in ss]
            v = f"{name}_TP{tp}"
            rnd = random_baseline(sg, ex, bars["M15"] if name == "B_H1" else bars["H1"], *COSTS["base"])
            g = []
            for cname, (sp, sl_) in COSTS.items():
                res = simulate(sg, ex, sp, sl_, single=True, ev=ev)
                for per, a, b in PERIODS:
                    st = stats(split(res, a, b))
                    row = dict(variant=v, cost=cname, period=per, n=st.get("n", 0), win=st.get("win"),
                               R_per_trade=st.get("R_per_trade"), net_R=st.get("net_R"), maxDD_R=st.get("maxDD_R"),
                               trades_per_month=st.get("trades_per_month"))
                    if cname == "base":
                        r = split(rnd, a, b)
                        row["rand_R"] = round(float(r.R.mean()), 3) if len(r) else None
                    g.append(row)
            rows += g
            G = pd.DataFrame(g)
            ok = True
            for per in ("VAL", "HOLDOUT"):
                bse = G[(G.period == per) & (G.cost == "base")].iloc[0]
                stv = G[(G.period == per) & (G.cost == "stress")].iloc[0]
                ok = ok and bool(bse.n >= 30 and bse.R_per_trade > 0 and bse.rand_R is not None
                                 and bse.R_per_trade > bse.rand_R and stv.R_per_trade >= 0)
            verdict.append(dict(variant=v, primary=(v == "B_H1_TP1.5"), verdict="CANDIDATE" if ok else "REJECT"))
    pd.DataFrame(rows).to_csv(out / "summary_r3b.csv", index=False)
    pd.DataFrame(verdict).to_csv(out / "verdict_r3b.csv", index=False)
    print(pd.DataFrame(rows).to_string())
    print(pd.DataFrame(verdict).to_string())


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])
