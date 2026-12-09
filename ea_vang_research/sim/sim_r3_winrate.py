"""Vong R3: tim cau hinh thoat lenh cho ty le thang >= 70 % (xem PREREG_R3.md).

MO PHONG tren nen M1, khong phai backtest MT5.
Chay: python sim_r3_winrate.py <thu_muc_du_lieu> <thu_muc_ket_qua> <nhom>
nhom: R1 (6 engine R1) hoac ZUMI (V12.2 M5, V12.2 M15, V13 M5)
"""
import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
import sim_r1 as s1  # noqa: E402
from sim_r1 import COSTS, EVAL_START, PERIODS, Exec, atr, load, random_baseline, resample, rsi, simulate, split, stats  # noqa: E402

CONFIGS = [(m_sl, m_tp) for m_sl in (1, 2, 3) for m_tp in (0.3, 0.5)]


def signals_r1(m1):
    m5, m15, h1 = resample(m1, "5min"), resample(m1, "15min"), resample(m1, "1h")
    for b in (m5, m15, h1):
        b["atr"] = atr(b)
        b["rsi14"] = rsi(b.close, 14)
        b["rsi6"] = rsi(b.close, 6)
    h1["e50"] = h1.close.ewm(span=50, adjust=False).mean()
    h1["e200"] = h1.close.ewm(span=200, adjust=False).mean()
    h1["adx"] = s1.adx(h1)
    h1x = h1.rename(columns={"e50": "h1_e50", "e200": "h1_e200", "adx": "h1_adx"})
    m5 = s1.attach_h1(m5, h1x, ["h1_e50", "h1_e200", "h1_adx"]).reset_index(drop=True)
    m15 = s1.attach_h1(m15, h1x, ["h1_e50", "h1_e200", "h1_adx"]).reset_index(drop=True)
    zones = s1.h1_zones(h1)
    sig = {"A": s1.engine_A(m5), "B": s1.engine_B(m15, m5), "C": s1.engine_C(m15, m5), "D": s1.engine_D(m5),
           "Z2": s1.engine_Z2(m15, h1, zones), "Z3": s1.engine_Z3(m5, h1, zones)}
    return sig, m5


def signals_zumi(m1):
    from sim_r2_zumi import SRC_ALL6, engine_zv122, to_signals
    from sim_r2b_v13 import engine_v13
    out = {}
    m5 = None
    for tf, rule, tfm in (("M5", "5min", 5), ("M15", "15min", 15)):
        b = resample(m1, rule)
        b["atr"] = atr(b)
        if tf == "M5":
            m5 = b
        out[f"ZV122_{tf}"] = to_signals(engine_zv122(b, SRC_ALL6, "CF_off"), f"ZV122_{tf}", 1.0, tfm)
        if tf == "M5":
            out["V13_M5"] = to_signals(engine_v13(b), "V13_M5", 1.0, tfm)
    return out, m5


def reshape(sigs, m_sl, m_tp):
    out = []
    for s in sigs:
        d = abs(s["ref"] - s["sl"])
        if not d > 0:
            continue
        x = dict(s)
        x["sl"] = s["ref"] - s["side"] * m_sl * d
        x["tp_r"] = m_tp / m_sl
        x["tp_price"] = None
        out.append(x)
    return out


def main(data_dir, out_dir, group):
    out = Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)
    m1, ev = load(data_dir)
    ex = Exec(m1)
    sigs, m5 = signals_r1(m1) if group == "R1" else signals_zumi(m1)
    rows = []
    for eng, ss in sigs.items():
        ss = [s for s in ss if s["t_known"] >= EVAL_START]
        print(eng, len(ss), flush=True)
        for m_sl, m_tp in CONFIGS:
            sg = reshape(ss, m_sl, m_tp)
            for cname, (sp, sl_) in COSTS.items():
                res = simulate(sg, ex, sp, sl_, single=True, ev=ev)
                for per, a, b in PERIODS:
                    st = stats(split(res, a, b))
                    rows.append(dict(engine=eng, m_sl=m_sl, m_tp=m_tp, cost=cname, period=per,
                                     n=st.get("n", 0), win=st.get("win"), R_per_trade=st.get("R_per_trade"),
                                     net_R=st.get("net_R"), maxDD_R=st.get("maxDD_R"),
                                     max_lose_streak=st.get("max_lose_streak"),
                                     trades_per_month=st.get("trades_per_month")))
    T = pd.DataFrame(rows)
    T.to_csv(out / f"grid_r3_{group}.csv", index=False)
    # chon tren DEV, kiem VAL/HOLDOUT
    verdict = []
    for eng, g in T.groupby("engine"):
        dev = g[(g.period == "DEV") & (g.cost == "base") & (g.n >= 100) & (g.win >= 70)]
        if dev.empty:
            verdict.append(dict(engine=eng, verdict="REJECT", why="DEV khong co cau hinh thang>=70% va >=100 lenh"))
            continue
        best = dev.sort_values("R_per_trade", ascending=False).iloc[0]
        m_sl, m_tp = best.m_sl, best.m_tp
        ss = [s for s in sigs[eng] if s["t_known"] >= EVAL_START]
        sg = reshape(ss, m_sl, m_tp)
        rnd = random_baseline(sg, ex, m5, *COSTS["base"])
        ok, det = True, {}
        for per in ("VAL", "HOLDOUT"):
            bse = g[(g.period == per) & (g.cost == "base") & (g.m_sl == m_sl) & (g.m_tp == m_tp)].iloc[0]
            stv = g[(g.period == per) & (g.cost == "stress") & (g.m_sl == m_sl) & (g.m_tp == m_tp)].iloc[0]
            r = split(rnd, *[p[1:] for p in PERIODS if p[0] == per][0])
            rr = float(r.R.mean()) if len(r) else np.nan
            det.update({f"{per}_n": bse.n, f"{per}_win": bse.win, f"{per}_R": bse.R_per_trade,
                        f"{per}_R_stress": stv.R_per_trade, f"{per}_rand_R": round(rr, 3)})
            ok = ok and bool(bse.n >= 30 and bse.win >= 70 and bse.R_per_trade > 0 and stv.R_per_trade >= 0
                             and bse.R_per_trade > rr)
        verdict.append(dict(engine=eng, m_sl=m_sl, m_tp=m_tp, DEV_win=best.win, DEV_R=best.R_per_trade, DEV_n=best.n,
                            **det, verdict="CANDIDATE" if ok else "REJECT"))
    V = pd.DataFrame(verdict)
    V.to_csv(out / f"verdict_r3_{group}.csv", index=False)
    print(V.to_string())


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2], sys.argv[3])
