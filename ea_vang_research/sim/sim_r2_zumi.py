"""Vong R2: tai tao engine Zumi V12.2 PP3 (phan ky RSI6 da nguon, 2 buoc) tren vang.

Cong thuc va nguong khoa truoc trong PREREG_R2.md. MO PHONG tren nen M1, khong phai backtest MT5.
Chay: python sim_r2_zumi.py <thu_muc_du_lieu> <thu_muc_ket_qua>
"""
import json
import sys
from itertools import product
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
from sim_r1 import (COSTS, PERIODS, EVAL_START, Exec, atr, load, random_baseline, resample, rsi,  # noqa: E402
                    simulate, split, stats)

PIV_L, PIV_R = 5, 1
RSI_LO, RSI_HI = 20.0, 79.0
MAX_STEP2 = 20
MAX_CONFIRM = 2
SL_ATR = 1.5
TIMEOUT_BARS = 48
SRC_ALL6 = ["LH", "L", "H", "C", "HLC3", "HLCC4"]  # thu tu uu tien cua ma goc (Open, OHLC4 tat)


def sources(b):
    hlc3 = (b.high + b.low + b.close) / 3
    hlcc4 = (b.high + b.low + 2 * b.close) / 4
    return {"LH": (b.low, b.high), "L": (b.low, b.low), "H": (b.high, b.high), "C": (b.close, b.close),
            "HLC3": (hlc3, hlc3), "HLCC4": (hlcc4, hlcc4)}


def pivots(x, low=True):
    """pv[t] = gia tri pivot o nen t-PIV_R neu duoc xac nhan tai nen t, nguoc lai nan."""
    x = np.asarray(x, dtype=float)
    n = len(x)
    pv = np.full(n, np.nan)
    for t in range(PIV_L + PIV_R, n):
        p = t - PIV_R
        v = x[p]
        if np.isnan(v):
            continue
        left = x[p - PIV_L:p]
        right = x[p + 1:t + 1]
        if np.isnan(left).any() or np.isnan(right).any():
            continue
        if low and v < left.min() and v <= right.min():
            pv[t] = v
        elif (not low) and v > left.max() and v >= right.max():
            pv[t] = v
    return pv


def reversal(o, h, l, c, t):
    """f_reversalAt(0) cua V12.2: tra ve (bullish, bearish) cho nen t."""
    if t < 2:
        return False, False
    o0, h0, l0, c0 = o[t], h[t], l[t], c[t]
    o1, c1 = o[t - 1], c[t - 1]
    o2, c2 = o[t - 2], c[t - 2]
    body0, rng0 = abs(c0 - o0), h0 - l0
    up0, dn0 = h0 - max(o0, c0), min(o0, c0) - l0
    bull0, bear0 = c0 > o0, c0 < o0
    body1, bull1, bear1 = abs(c1 - o1), c1 > o1, c1 < o1
    body2, bull2, bear2 = abs(c2 - o2), c2 > o2, c2 < o2
    mid2 = (o2 + c2) / 2
    bullish = ((rng0 > 0 and dn0 >= body0 * 2 and up0 <= body0 * 0.5)
               or (rng0 > 0 and bull0 and body0 >= rng0 * 0.9)
               or (bull0 and bear1 and o0 <= c1 and c0 >= o1 and body0 > body1)
               or (bear1 and bull0 and o0 >= c1 and c0 <= o1 and body0 < body1)
               or (bear2 and body2 > 0 and body1 <= body2 * 0.4 and bull0 and c0 > mid2))
    bearish = ((rng0 > 0 and up0 >= body0 * 2 and dn0 <= body0 * 0.5)
               or (rng0 > 0 and bear0 and body0 >= rng0 * 0.9)
               or (bear0 and bull1 and o0 >= c1 and c0 <= o1 and body0 > body1)
               or (bull1 and bear0 and o0 <= c1 and c0 >= o1 and body0 < body1)
               or (bull2 and body2 > 0 and body1 <= body2 * 0.4 and bear0 and c0 < mid2))
    return bullish, bearish


class Src:
    """Trang thai f_pivotDiv + f_stepDiv cho mot nguon va mot chieu."""

    def __init__(self, side):
        self.side = side
        self.p1 = self.p2 = self.r1 = self.r2 = np.nan
        self.p1x = self.p2x = None
        self.waiting = False
        self.s1r = self.s1p = np.nan
        self.s1x = None
        self.seen = None
        self.ready = False
        self.wbar = None
        self.last = None  # lastLongBar_i / lastShortBar_i

    def step(self, t, pv, rv):
        if not np.isnan(pv):
            self.p1, self.p1x = self.p2, self.p2x
            self.p2, self.p2x = pv, t - PIV_R
        if not np.isnan(rv):
            self.r1, self.r2 = self.r2, rv
        ok_dist = self.p1x is not None and self.p2x - self.p1x >= 1
        have = not (np.isnan(self.p1) or np.isnan(self.p2) or np.isnan(self.r1) or np.isnan(self.r2))
        if self.side == 1:
            div = have and self.p2 <= self.p1 and self.r2 >= self.r1 and ok_dist
        else:
            div = have and self.p2 >= self.p1 and self.r2 <= self.r1 and ok_dist
        pbar, price, prsi = self.p2x, self.p2, self.r2
        if pbar is not None and pbar != self.seen:
            self.seen = pbar
            if not self.waiting:
                extreme = (prsi <= RSI_LO) if self.side == 1 else (prsi >= RSI_HI)
                if div and extreme:
                    self.waiting, self.s1r, self.s1p, self.s1x = True, prsi, price, pbar
            else:
                price_ok = (price <= self.s1p) if self.side == 1 else (price >= self.s1p)
                if prsi > self.s1r and price_ok:  # ca hai chieu: RSI sau CAO HON (dung nhu ma goc)
                    self.ready, self.wbar = True, pbar
                    self.waiting, self.s1r, self.s1p, self.s1x = False, np.nan, np.nan, None
                else:
                    self.s1r, self.s1p, self.s1x = prsi, price, pbar
        if self.waiting and self.s1x is not None and t - self.s1x > MAX_STEP2:
            self.waiting, self.s1r, self.s1p, self.s1x = False, np.nan, np.nan, None

    def ok(self):
        return self.ready and (self.last is None or self.wbar != self.last)


def engine_zv122(b, src_names, cf):
    """Tra ve danh sach tin hieu (t_known = gio dong nen tin hieu) cua PP3 V12.2."""
    o, h, l, c = (b[x].to_numpy() for x in ("open", "high", "low", "close"))
    r6 = rsi(b.close, 6).to_numpy()
    rpl, rph = pivots(r6, True), pivots(r6, False)
    srcs = sources(b)
    piv = {k: (pivots(srcs[k][0], True), pivots(srcs[k][1], False)) for k in src_names}
    st = {k: (Src(1), Src(-1)) for k in src_names}
    rng = h - l
    buy_ratio = np.where(rng > 0, (c - l) / np.where(rng > 0, rng, 1), 0.5)
    fired_for = {1: None, -1: None}
    last_fired = {1: None, -1: None}
    a = b.atr.to_numpy()
    tc = b.t_close
    out = []
    for t in range(len(b)):
        for k in src_names:
            st[k][0].step(t, piv[k][0][t], rpl[t])
            st[k][1].step(t, piv[k][1][t], rph[t])
        bull, bear = reversal(o, h, l, c, t)
        for side, si, candle in ((1, 0, bull), (-1, 1, bear)):
            oks = [k for k in src_names if st[k][si].ok()]
            if not oks:
                continue
            wbar = st[oks[0]][si].wbar
            raw = (candle or t - wbar >= MAX_CONFIRM) and fired_for[side] != wbar
            cond = raw and (last_fired[side] is None or t - last_fired[side] >= MAX_CONFIRM)
            if not cond:
                continue
            if cf == "CF_delta" and not ((buy_ratio[t] > 0.5) if side == 1 else (buy_ratio[t] < 0.5)):
                continue
            fired_for[side], last_fired[side] = wbar, t
            for k in oks:
                st[k][si].last = st[k][si].wbar
            if np.isnan(a[t]) or a[t] <= 0:
                continue
            out.append(dict(side=side, t_known=tc.iloc[t], close=c[t], atr=a[t], src=oks[0],
                            candle=bool(candle)))
    return out


def to_signals(raw, name, tp_r, tf_min):
    return [dict(engine=name, side=s["side"], t_known=s["t_known"], sl=s["close"] - s["side"] * SL_ATR * s["atr"],
                 tp_r=tp_r, tp_price=None, timeout_min=TIMEOUT_BARS * tf_min, ref=s["close"], note=s["src"])
            for s in raw]


def mfe_diag(raw, ex, days=5):
    """Ty le cham +kR truoc -1R (vao o gia dong nen, khong phi), giong cot %>=kR cua bao cao BTC."""
    rows = []
    for s in raw:
        i = np.searchsorted(ex.t, np.datetime64(pd.Timestamp(s["t_known"]).tz_convert(None)), side="left")
        if i >= len(ex.t):
            continue
        e, R, sd = s["close"], SL_ATR * s["atr"], s["side"]
        end = ex.t[i] + np.timedelta64(days, "D")
        j_end = np.searchsorted(ex.t, end, side="left")
        hh, ll = ex.h[i:j_end], ex.l[i:j_end]
        if sd == 1:
            sl_hit = np.nonzero(ll <= e - R)[0]
            fav = hh - e
        else:
            sl_hit = np.nonzero(hh >= e + R)[0]
            fav = e - ll
        k_sl = sl_hit[0] if len(sl_hit) else len(hh)
        row = dict(t_known=s["t_known"], side=sd)
        for k in (1, 2, 3):
            hit = np.nonzero(fav[:k_sl] >= k * R)[0]  # nen cham SL tinh SL truoc
            row[f"ge{k}R"] = bool(len(hit))
        rows.append(row)
    return pd.DataFrame(rows)


def main(data_dir, out_dir, only_tf=None):
    out = Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)
    m1, ev = load(data_dir)
    ex = Exec(m1)
    tfs = {"M5": ("5min", 5), "M15": ("15min", 15)}
    if only_tf:
        tfs = {only_tf: tfs[only_tf]}
    bars = {}
    for tf, (rule, _) in tfs.items():
        b = resample(m1, rule)
        b["atr"] = atr(b)
        bars[tf] = b
    summary, mfe_rows, trades = [], [], []
    for tf, cf, srcset in product(tfs, ["CF_off", "CF_delta"], ["ALL6", "LH_only"]):
        names = SRC_ALL6 if srcset == "ALL6" else ["LH"]
        raw = engine_zv122(bars[tf], names, cf)
        raw = [s for s in raw if s["t_known"] >= EVAL_START]
        print(tf, cf, srcset, "tin hieu", len(raw), flush=True)
        d = mfe_diag(raw, ex)
        for per, a_, b_ in PERIODS:
            dd = split(d, a_, b_)
            if len(dd):
                mfe_rows.append(dict(tf=tf, cf=cf, src=srcset, period=per, n=len(dd),
                                     **{f"pct_ge{k}R": round(dd[f"ge{k}R"].mean() * 100, 1) for k in (1, 2, 3)}))
        for tp in (1.0, 2.0, 3.0):
            name = f"ZV122_{tf}_TP{int(tp)}_{cf}_{srcset}"
            sigs = to_signals(raw, name, tp, tfs[tf][1])
            for cname, (spread, slip) in COSTS.items():
                res = simulate(sigs, ex, spread, slip, single=True, ev=ev)
                if cname == "base":
                    rnd = random_baseline(sigs, ex, bars[tf].rename(columns={}), spread, slip)
                    res.assign(variant=name).to_csv(out / "trades_tmp.csv", mode="a", index=False,
                                                    header=not (out / "trades_tmp.csv").exists())
                for per, a_, b_ in PERIODS:
                    st_ = stats(split(res, a_, b_))
                    row = dict(variant=name, tf=tf, tp_R=tp, cf=cf, src=srcset, cost=cname, period=per, **st_)
                    if cname == "base":
                        rs = split(rnd, a_, b_)
                        row["rand_R_per_trade"] = round(float(rs.R.mean()), 3) if len(rs) else None
                    summary.append(row)
            print("  ", name, flush=True)
    sm = pd.DataFrame(summary)
    sm.to_csv(out / "summary_r2.csv", index=False)
    pd.DataFrame(mfe_rows).to_csv(out / "mfe_diag_r2.csv", index=False)
    # danh gia theo PREREG_R2
    verdict = []
    for v, g in sm.groupby("variant"):
        okall = True
        for per in ("VAL", "HOLDOUT"):
            bse = g[(g.period == per) & (g.cost == "base")].iloc[0]
            stv = g[(g.period == per) & (g.cost == "stress")].iloc[0]
            ok = (bse.n >= 30 and bse.R_per_trade > 0 and bse.rand_R_per_trade is not None
                  and bse.R_per_trade > bse.rand_R_per_trade and stv.R_per_trade >= 0)
            okall = okall and bool(ok)
        verdict.append(dict(variant=v, primary=(v == "ZV122_M5_TP2_CF_off_ALL6"),
                            verdict="CANDIDATE" if okall else "REJECT"))
    pd.DataFrame(verdict).to_csv(out / "verdict_r2.csv", index=False)
    print(json.dumps(verdict, indent=1))


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2], sys.argv[3] if len(sys.argv) > 3 else None)
