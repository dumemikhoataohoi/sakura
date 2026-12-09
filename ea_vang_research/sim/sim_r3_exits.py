"""R3-X: thoat lenh linh hoat cho tin hieu Zumi PP3 (PREREG_R3.md muc R3-X). MO PHONG, khong phai MT5."""
import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
from sim_r1 import COSTS, EVAL_START, PERIODS, Exec, atr, in_news, load, resample, split, stats  # noqa: E402
from sim_r2_zumi import SRC_ALL6, engine_zv122, to_signals  # noqa: E402
from sim_r2b_v13 import engine_v13  # noqa: E402

EXITS = {"X1": (False, 2.0, True), "X2": (True, 2.0, True), "X3": (True, 3.0, True), "X4": (False, 1.0, False)}


def run_managed(ex, s, spread, slip, partial, tp_r, be):
    t, o, h, l, c = ex.t, ex.o, ex.h, ex.l, ex.c
    i = np.searchsorted(t, np.datetime64(pd.Timestamp(s["t_known"]).tz_convert(None)), side="left")
    if i >= len(t):
        return None
    sd = s["side"]
    entry = o[i] + spread + slip if sd == 1 else o[i] - slip
    sl = s["sl"]
    risk = (entry - sl) if sd == 1 else (sl - entry)
    if risk <= 0:
        return None
    tp = entry + sd * tp_r * risk
    one = entry + sd * risk
    t_end = t[i] + np.timedelta64(int(s["timeout_min"]), "m")
    cur_sl, booked, frac, armed, pend = sl, 0.0, 1.0, False, False
    j = i
    reason = None
    while j < len(t) and t[j] < t_end:
        if pend:  # doi SL co hieu luc tu nen sau
            cur_sl, pend = entry, False
        if sd == 1:
            lo, hi = l[j], h[j]
            if lo <= cur_sl:
                ex_px = cur_sl - slip
                reason = "SL" if not armed else "BE"
                break
            if hi >= tp:
                ex_px, reason = tp, "TP"
                break
            if be and not armed and hi >= one:
                armed = True
                if partial:
                    booked += 0.5 * 1.0
                    frac = 0.5
                pend = True
        else:
            lo, hi = l[j] + spread, h[j] + spread
            if hi >= cur_sl:
                ex_px = cur_sl + slip
                reason = "SL" if not armed else "BE"
                break
            if lo <= tp:
                ex_px, reason = tp, "TP"
                break
            if be and not armed and lo <= one:
                armed = True
                if partial:
                    booked += 0.5 * 1.0
                    frac = 0.5
                pend = True
        j += 1
    if reason is None:
        j = max(i, j - 1)
        ex_px = (c[j] - slip) if sd == 1 else (c[j] + spread + slip)
        reason = "TIMEOUT"
    R = booked + frac * (((ex_px - entry) if sd == 1 else (entry - ex_px)) / risk)
    return dict(status="FILLED", t_entry=t[i], t_exit=t[j], R=R, reason=reason)


def simulate_m(sigs, ex, spread, slip, ev, cfg):
    busy, rows = None, []
    for s in sorted(sigs, key=lambda x: x["t_known"]):
        if in_news(s["t_known"], ev):
            continue
        if busy is not None and np.datetime64(s["t_known"].tz_convert(None)) < busy:
            continue
        r = run_managed(ex, s, spread, slip, *cfg)
        if r is None:
            continue
        busy = r["t_exit"] + np.timedelta64(1, "m")
        rows.append(dict(t_known=s["t_known"], **r))
    return pd.DataFrame(rows)


def random_m(sigs, ex, bars, spread, slip, cfg, reps=20, seed=7):
    rng = np.random.default_rng(seed)
    by_year = {y: g for y, g in bars.groupby(bars.t_close.dt.year)}
    bt = bars.set_index("t_close")
    out = []
    for s in sigs:
        tk = s["t_known"]
        a = bt.atr.asof(tk)
        if not a > 0:
            continue
        slm = abs(s["ref"] - s["sl"]) / a
        g = by_year.get(tk.year)
        cand = g[(g.t_close.dt.hour == tk.hour) & (g.t_close.dt.minute == tk.minute)]
        if len(cand) < 5:
            continue
        for _ in range(reps):
            r = cand.iloc[rng.integers(len(cand))]
            if not r.atr > 0:
                continue
            rs = dict(side=s["side"], t_known=r.t_close, sl=r.close - s["side"] * slm * r.atr,
                      timeout_min=s["timeout_min"])
            x = run_managed(ex, rs, spread, slip, *cfg)
            if x:
                out.append(dict(t_known=r.t_close, R=x["R"]))
    return pd.DataFrame(out)


def main(data_dir, out_dir):
    out = Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)
    m1, ev = load(data_dir)
    ex = Exec(m1)
    sets, bars = {}, {}
    for tf, rule, tfm in (("M5", "5min", 5), ("M15", "15min", 15)):
        b = resample(m1, rule)
        b["atr"] = atr(b)
        bars[tf] = b
        sets[f"ZV122_{tf}"] = (to_signals(engine_zv122(b, SRC_ALL6, "CF_off"), "z", 1.0, tfm), tf)
        if tf == "M5":
            sets["V13_M5"] = (to_signals(engine_v13(b), "v", 1.0, tfm), tf)
    rows, verdict = [], []
    for name, (ss, tf) in sets.items():
        ss = [s for s in ss if s["t_known"] >= EVAL_START]
        for xk, cfg in EXITS.items():
            v = f"{name}_{xk}"
            rnd = random_m(ss, ex, bars[tf], *COSTS["base"], cfg)
            g = []
            for cname, (sp, sl_) in COSTS.items():
                res = simulate_m(ss, ex, sp, sl_, ev, cfg)
                for per, a, b in PERIODS:
                    st = stats(split(res.assign(status="FILLED"), a, b)) if len(res) else {"n": 0}
                    row = dict(variant=v, cost=cname, period=per, n=st.get("n", 0), win=st.get("win"),
                               R_per_trade=st.get("R_per_trade"), net_R=st.get("net_R"), maxDD_R=st.get("maxDD_R"))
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
            verdict.append(dict(variant=v, primary=(v == "ZV122_M5_X2"), verdict="CANDIDATE" if ok else "REJECT"))
            print(v, verdict[-1]["verdict"], flush=True)
    pd.DataFrame(rows).to_csv(out / "summary_r3x.csv", index=False)
    pd.DataFrame(verdict).to_csv(out / "verdict_r3x.csv", index=False)


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])
