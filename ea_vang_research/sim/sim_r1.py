"""Vong R1: mo phong 6 engine (A, B, C, D, Z2, Z3) tren nen M1 XAUUSD UTC.

Cong thuc va chi phi khoa truoc trong PREREG_R1.md. Day la MO PHONG tren nen M1, khong phai backtest MT5.
Chay: python sim_r1.py <thu_muc_du_lieu> <thu_muc_ket_qua>
"""
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

START, END = "2019-09-01", "2026-01-10"   # 4 thang dem de chi bao on dinh truoc 2020-01
EVAL_START = pd.Timestamp("2020-01-01", tz="UTC")
PERIODS = [("DEV", "2020-01-01", "2024-01-01"), ("VAL", "2024-01-01", "2025-01-01"),
           ("HOLDOUT", "2025-01-01", "2026-01-10")]
COSTS = {"base": (0.30, 0.05), "stress": (0.60, 0.10)}
PRIORITY = ["C", "B", "Z3", "A", "D", "Z2"]


# ---------------------------------------------------------------- du lieu
def load(data_dir):
    m1 = pd.read_parquet(Path(data_dir) / "xauusd_M1.parquet", columns=["time_utc", "open", "high", "low", "close"])
    m1 = m1[(m1.time_utc >= START) & (m1.time_utc < END)].reset_index(drop=True)
    ev = pd.read_csv(Path(data_dir) / "high_impact_events.csv")
    ev = pd.to_datetime(ev.event_utc, utc=True).sort_values().dt.tz_convert(None).to_numpy()
    return m1, ev


def resample(m1, rule):
    g = m1.set_index("time_utc").resample(rule, label="left", closed="left")
    b = pd.DataFrame({"open": g.open.first(), "high": g.high.max(), "low": g.low.min(), "close": g.close.last()})
    b = b.dropna().reset_index()
    b["t_close"] = b.time_utc + pd.Timedelta(rule)
    return b


# ---------------------------------------------------------------- chi bao
def atr(b, n=14):
    pc = b.close.shift(1)
    tr = np.maximum(b.high - b.low, np.maximum((b.high - pc).abs(), (b.low - pc).abs()))
    return tr.rolling(n).mean()


def rsi(c, n):
    d = c.diff()
    up = d.clip(lower=0).ewm(alpha=1 / n, adjust=False).mean()
    dn = (-d.clip(upper=0)).ewm(alpha=1 / n, adjust=False).mean()
    return 100 - 100 / (1 + up / dn.replace(0, np.nan))


def adx(b, n=14):
    up = b.high.diff()
    dn = -b.low.diff()
    pdm = np.where((up > dn) & (up > 0), up, 0.0)
    ndm = np.where((dn > up) & (dn > 0), dn, 0.0)
    pc = b.close.shift(1)
    tr = np.maximum(b.high - b.low, np.maximum((b.high - pc).abs(), (b.low - pc).abs()))
    a = 1 / n
    trs = tr.ewm(alpha=a, adjust=False).mean()
    pdi = 100 * pd.Series(pdm, index=b.index).ewm(alpha=a, adjust=False).mean() / trs
    ndi = 100 * pd.Series(ndm, index=b.index).ewm(alpha=a, adjust=False).mean() / trs
    dx = 100 * (pdi - ndi).abs() / (pdi + ndi).replace(0, np.nan)
    return dx.ewm(alpha=a, adjust=False).mean()


def bb(c, n=20, k=2.0):
    m = c.rolling(n).mean()
    s = c.rolling(n).std(ddof=0)
    return m, m + k * s, m - k * s


def attach_h1(bars, h1, cols):
    """Gan gia tri cua nen H1 DA DONG gan nhat (t_close H1 <= t_close nen nho)."""
    right = h1[["t_close"] + cols].rename(columns={"t_close": "h1_close"}).sort_values("h1_close")
    out = pd.merge_asof(bars.sort_values("t_close"), right, left_on="t_close", right_on="h1_close",
                        direction="backward")
    return out


# ---------------------------------------------------------------- vung S/R H1 (Zumi chuyen the)
def h1_zones(h1):
    """Tra ve list theo tung nen H1: (vung ho tro, vung khang cu) biet tai t_close cua nen do.
    Fractal 2 nen moi ben: dinh/day tai i duoc biet khi nen i+2 dong."""
    hi, lo, at = h1.high.to_numpy(), h1.low.to_numpy(), h1.atr.to_numpy()
    n = len(h1)
    fh = np.zeros(n, bool)
    fl = np.zeros(n, bool)
    for i in range(2, n - 2):
        fh[i] = hi[i] > max(hi[i - 2], hi[i - 1]) and hi[i] >= max(hi[i + 1], hi[i + 2])
        fl[i] = lo[i] < min(lo[i - 2], lo[i - 1]) and lo[i] <= min(lo[i + 1], lo[i + 2])
    zones = [None] * n
    for k in range(n):
        known = k - 2  # fractal tai i chi duoc biet o nen k >= i+2
        if known < 2 or np.isnan(at[k]):
            continue
        lo_i = [i for i in range(max(2, k - 120), known + 1) if fl[i]]
        hi_i = [i for i in range(max(2, k - 120), known + 1) if fh[i]]
        zones[k] = (cluster([lo[i] for i in lo_i], 0.3 * at[k], 0.2 * at[k]),
                    cluster([hi[i] for i in hi_i], 0.3 * at[k], 0.2 * at[k]))
    return zones


def cluster(levels, tol, minw):
    levels = sorted(levels)
    out, cur = [], []
    for v in levels:
        if cur and v - cur[0] > tol:
            if len(cur) >= 2:
                out.append(cur)
            cur = []
        cur.append(v)
    if len(cur) >= 2:
        out.append(cur)
    res = []
    for c in out:
        a, b = min(c), max(c)
        if b - a < minw:
            mid = (a + b) / 2
            a, b = mid - minw / 2, mid + minw / 2
        res.append((a, b, len(c)))
    return res


# ---------------------------------------------------------------- engine
def sig(engine, side, t_known, sl, tp_r=None, tp_price=None, timeout=None, ref_price=None, tf_min=5, note=""):
    return dict(engine=engine, side=side, t_known=t_known, sl=sl, tp_r=tp_r, tp_price=tp_price,
                timeout_min=timeout * tf_min, ref=ref_price, note=note)


def engine_A(m5):
    out = []
    mid = ((m5.high + m5.low + m5.close) / 3).rolling(20).mean()
    rng = m5.high.rolling(20).mean() - m5.low.rolling(20).mean()
    ku, kl = mid + 1.5 * rng, mid - 1.5 * rng
    _, bu, bl = bb(m5.close)
    sq = (bu < ku) & (bl > kl)
    rel = sq.shift(1, fill_value=False) & ((bu >= ku) | (bl <= kl))
    hh5 = m5.high.shift(1).rolling(5).max()
    ll5 = m5.low.shift(1).rolling(5).min()
    for i in np.flatnonzero(rel.to_numpy()):
        r = m5.iloc[i]
        if np.isnan(r.atr) or np.isnan(r.h1_e50):
            continue
        up = r.h1_e50 > r.h1_e200
        if up and r.close > hh5.iat[i] and r.close > r.open:
            out.append(sig("A", 1, r.t_close, r.close - 1.5 * r.atr, tp_r=2.0, timeout=12, ref_price=r.close))
        elif (not up) and r.close < ll5.iat[i] and r.close < r.open:
            out.append(sig("A", -1, r.t_close, r.close + 1.5 * r.atr, tp_r=2.0, timeout=12, ref_price=r.close))
    return out


def engine_B(m15, m5):
    out = []
    t5 = m5.t_close.to_numpy()
    for i in range(2, len(m15)):
        r, r2 = m15.iloc[i], m15.iloc[i - 2]
        if np.isnan(r.atr) or np.isnan(r.h1_e50):
            continue
        up = r.h1_e50 > r.h1_e200
        bull = up and r.low > r2.high and (r.low - r2.high) >= 0.1 * r.atr
        bear = (not up) and r.high < r2.low and (r2.low - r.high) >= 0.1 * r.atr
        if not (bull or bear):
            continue
        top, bot = (r.low, r2.high) if bull else (r2.low, r.high)
        j0 = np.searchsorted(t5, r.t_close, side="right")  # nen M5 dau tien ket thuc sau khi FVG xac nhan
        for j in range(j0, min(j0 + 8, len(m5))):
            b = m5.iloc[j]
            if np.isnan(b.atr):
                break
            if bull:
                if b.close < bot:
                    break
                if b.low <= top and b.close > top:
                    out.append(sig("B", 1, b.t_close, bot - 0.2 * b.atr, tp_r=1.5, timeout=18, ref_price=b.close))
                    break
            else:
                if b.close > top:
                    break
                if b.high >= bot and b.close < bot:
                    out.append(sig("B", -1, b.t_close, top + 0.2 * b.atr, tp_r=1.5, timeout=18, ref_price=b.close))
                    break
    return out


def engine_C(m15, m5):
    out = []
    m15d = m15.assign(d=m15.time_utc.dt.floor("D"))
    asia = m15d[(m15d.time_utc.dt.hour < 7)].groupby("d").agg(hi=("high", "max"), lo=("low", "min"), n=("high", "size"))
    asia = asia[asia.n >= 20]  # can it nhat 20/28 nen M15 de vung co nghia
    m5d = m5.assign(d=m5.time_utc.dt.floor("D"))
    win = m5d[(m5d.time_utc.dt.hour >= 7) & (m5d.time_utc.dt.hour < 12)]
    rs = m5.rsi14.to_numpy()
    for d, g in win.groupby("d"):
        if d not in asia.index:
            continue
        hi, lo = asia.at[d, "hi"], asia.at[d, "lo"]
        done = {1: False, -1: False}
        idx = g.index.to_numpy()
        for j in idx:
            b = m5.iloc[j]
            if np.isnan(b.atr):
                continue
            for side in (1, -1):
                if done[side]:
                    continue
                if side == 1 and b.low < lo - 0.1 * b.atr and b.close > lo:
                    for k in range(j + 1, min(j + 4, len(m5))):
                        c = m5.iloc[k]
                        if c.time_utc.hour >= 12:
                            break
                        if rs[k - 1] < 35 <= rs[k] and c.close > b.high:
                            out.append(sig("C", 1, c.t_close, b.low - 0.2 * c.atr, tp_r=1.5, timeout=12, ref_price=c.close))
                            done[1] = True
                            break
                if side == -1 and b.high > hi + 0.1 * b.atr and b.close < hi:
                    for k in range(j + 1, min(j + 4, len(m5))):
                        c = m5.iloc[k]
                        if c.time_utc.hour >= 12:
                            break
                        if rs[k - 1] > 65 >= rs[k] and c.close < b.low:
                            out.append(sig("C", -1, c.t_close, b.high + 0.2 * c.atr, tp_r=1.5, timeout=12, ref_price=c.close))
                            done[-1] = True
                            break
    return out


def engine_D(m5):
    out = []
    _, bu, bl = bb(m5.close)
    c, rs, adxh = m5.close.to_numpy(), m5.rsi14.to_numpy(), m5.h1_adx.to_numpy()
    bu, bl = bu.to_numpy(), bl.to_numpy()
    last = -10
    for i in range(1, len(m5)):
        if np.isnan(adxh[i]) or adxh[i] >= 20 or np.isnan(bu[i]) or i - last < 3:
            continue
        r = m5.iloc[i] if False else None
        for side in (1, -1):
            outside = [(c[k] < bl[k]) if side == 1 else (c[k] > bu[k]) for k in range(max(0, i - 3), i)]
            if not any(outside):
                continue
            inside = (c[i] > bl[i]) if side == 1 else (c[i] < bu[i])
            cross = (rs[i - 1] < 35 <= rs[i]) if side == 1 else (rs[i - 1] > 65 >= rs[i])
            if inside and cross:
                a = m5.atr.iat[i]
                if np.isnan(a):
                    continue
                out.append(sig("D", side, m5.t_close.iat[i], c[i] - side * 1.5 * a, tp_r=1.5, timeout=12, ref_price=c[i]))
                last = i
                break
    return out


def zone_hit(zones, price, side, pad=0.0):
    """side=1: tim vung ho tro chua price; side=-1: vung khang cu."""
    if zones is None:
        return None
    zs = zones[0] if side == 1 else zones[1]
    for a, b, n in zs:
        if a - pad <= price <= b + pad:
            return (a, b, n)
    return None


def next_target(zones, entry, side):
    if zones is None:
        return None
    if side == 1:
        c = [a for a, b, n in zones[1] if a > entry]
        return min(c) if c else None
    c = [b for a, b, n in zones[0] if b < entry]
    return max(c) if c else None


def h1_index_for(t_close, h1_tc):
    k = np.searchsorted(h1_tc, t_close, side="right") - 1
    return k


def engine_Z2(m15, h1, zones):
    out = []
    h1_tc = h1.t_close.to_numpy()
    rs = m15.rsi14.to_numpy()
    n = len(m15)
    i = 0
    while i < n:
        r = m15.iloc[i]
        k = h1_index_for(r.t_close, h1_tc)
        z = zones[k] if k >= 0 else None
        fired = False
        for side in (1, -1):
            if np.isnan(rs[i]) or np.isnan(r.atr):
                continue
            cond_rsi = rs[i] <= 30 if side == 1 else rs[i] >= 70
            if not cond_rsi:
                continue
            zz = zone_hit(z, r.low if side == 1 else r.high, side)
            if zz is None:
                continue
            a, b, _ = zz
            for j in range(i, min(i + 4, n)):  # nen xac nhan: chinh nen i hoac 3 nen sau
                c = m15.iloc[j]
                ok = (c.close > c.open and c.close > b) if side == 1 else (c.close < c.open and c.close < a)
                if not ok:
                    continue
                lo_ = min(a, m15.low.iloc[i:j + 1].min())
                hi_ = max(b, m15.high.iloc[i:j + 1].max())
                sl = lo_ - 0.1 * c.atr if side == 1 else hi_ + 0.1 * c.atr
                tgt = next_target(z, c.close, side)
                out.append(sig("Z2", side, c.t_close, sl, tp_r=None if tgt else 1.5, tp_price=tgt,
                               timeout=32, ref_price=c.close, tf_min=15))
                fired = True
                i = j
                break
            if fired:
                break
        i += 1
    return out


def fractals(hi, lo):
    n = len(hi)
    fh = np.zeros(n, bool)
    fl = np.zeros(n, bool)
    for i in range(2, n - 2):
        fh[i] = hi[i] > max(hi[i - 2], hi[i - 1]) and hi[i] >= max(hi[i + 1], hi[i + 2])
        fl[i] = lo[i] < min(lo[i - 2], lo[i - 1]) and lo[i] <= min(lo[i + 1], lo[i + 2])
    return fh, fl


def engine_Z3(m5, h1, zones):
    out = []
    hi, lo, op, cl = (m5[c].to_numpy() for c in ("high", "low", "open", "close"))
    r6 = m5.rsi6.to_numpy()
    at = m5.atr.to_numpy()
    fh, fl = fractals(hi, lo)
    h1_tc = h1.t_close.to_numpy()
    t5 = m5.t_close.to_numpy()
    last_l = last_h = None
    for i in range(2, len(m5) - 2):
        # fractal tai i duoc biet khi nen i+2 dong
        for side, flag in ((1, fl[i]), (-1, fh[i])):
            if not flag:
                continue
            prev = last_l if side == 1 else last_h
            if side == 1:
                last_l = i
            else:
                last_h = i
            if prev is None or not (5 <= i - prev <= 40) or np.isnan(at[i]):
                continue
            px2, px1 = (lo[i], lo[prev]) if side == 1 else (hi[i], hi[prev])
            rr2 = np.nanmin(r6[i - 1:i + 2]) if side == 1 else np.nanmax(r6[i - 1:i + 2])
            div = (px2 < px1 and r6[i] > r6[prev]) if side == 1 else (px2 > px1 and r6[i] < r6[prev])
            ext = rr2 <= 20 if side == 1 else rr2 >= 79
            if not (div and ext):
                continue
            k = h1_index_for(t5[i + 2], h1_tc)
            z = zones[k] if k >= 0 else None
            if z is None:
                continue
            pad = 0.2 * h1.atr.iat[k]
            if zone_hit(z, px2, side, pad) is None:
                continue
            for j in range(i + 3, min(i + 6, len(m5))):
                ok = (cl[j] > op[j] and cl[j] > hi[i]) if side == 1 else (cl[j] < op[j] and cl[j] < lo[i])
                if ok:
                    sl = lo[i] - 0.2 * at[j] if side == 1 else hi[i] + 0.2 * at[j]
                    tgt = next_target(z, cl[j], side)
                    out.append(sig("Z3", side, t5[j], sl, tp_r=None if tgt else 1.5, tp_price=tgt,
                                   timeout=36, ref_price=cl[j]))
                    break
    return out


# ---------------------------------------------------------------- mo phong khop lenh
class Exec:
    def __init__(self, m1):
        self.t = m1.time_utc.dt.tz_convert(None).to_numpy()
        self.o, self.h, self.l, self.c = (m1[x].to_numpy() for x in ("open", "high", "low", "close"))

    def run(self, s, spread, slip):
        """Tra ve dict ket qua hoac None neu khong vao duoc (RR<1, SL sai phia...)."""
        t, o, h, l, c = self.t, self.o, self.h, self.l, self.c
        i = np.searchsorted(t, np.datetime64(pd.Timestamp(s["t_known"]).tz_convert(None)), side="left")
        if i >= len(t):
            return None
        side = s["side"]
        entry = o[i] + spread + slip if side == 1 else o[i] - slip
        sl = s["sl"]
        risk = (entry - sl) if side == 1 else (sl - entry)
        if risk <= 0:
            return dict(status="SKIP_SL_WRONG_SIDE")
        if s["tp_price"] is not None:
            tp = s["tp_price"]
            rr = ((tp - entry) if side == 1 else (entry - tp)) / risk
            if rr < 1.0:
                return dict(status="SKIP_RR_LT_1", rr=rr)
        else:
            tp = entry + side * s["tp_r"] * risk
        t_end = t[i] + np.timedelta64(int(s["timeout_min"]), "m")
        j = i
        exit_px, reason = None, None
        while j < len(t) and t[j] < t_end:
            if side == 1:
                bo, bh, bl_ = o[j], h[j], l[j]
                if j > i and bo <= sl:
                    exit_px, reason = bo - slip, "SL_GAP"
                    break
                if bl_ <= sl:
                    exit_px, reason = sl - slip, "SL"
                    break
                if bh >= tp:
                    exit_px, reason = tp, "TP"
                    break
            else:
                ao, ah, al = o[j] + spread, h[j] + spread, l[j] + spread
                if j > i and ao >= sl:
                    exit_px, reason = ao + slip, "SL_GAP"
                    break
                if ah >= sl:
                    exit_px, reason = sl + slip, "SL"
                    break
                if al <= tp:
                    exit_px, reason = tp, "TP"
                    break
            j += 1
        if exit_px is None:
            j = max(i, j - 1)
            exit_px = (c[j] - slip) if side == 1 else (c[j] + spread + slip)
            reason = "TIMEOUT"
        R = ((exit_px - entry) if side == 1 else (entry - exit_px)) / risk
        return dict(status="FILLED", t_entry=t[i], t_exit=t[j], entry=entry, sl=sl, tp=tp, risk=risk,
                    exit=exit_px, reason=reason, R=R)


# ---------------------------------------------------------------- ghep va thong ke
def in_news(t, ev, before=30, after=30):
    t64 = np.datetime64(pd.Timestamp(t).tz_convert(None)) if pd.Timestamp(t).tzinfo else np.datetime64(t)
    k = np.searchsorted(ev, t64 + np.timedelta64(before, "m"), side="right")
    return k > 0 and ev[k - 1] >= t64 - np.timedelta64(after, "m")


def simulate(signals, ex, spread, slip, single=True, ev=None, rank=None):
    signals = sorted(signals, key=lambda s: (s["t_known"], rank.index(s["engine"]) if rank else 0))
    busy_until = None
    rows = []
    for s in signals:
        row = dict(engine=s["engine"], side=s["side"], t_known=s["t_known"])
        if ev is not None and in_news(s["t_known"], ev):
            row["status"] = "BLOCKED_NEWS"
            rows.append(row)
            continue
        if single and busy_until is not None and np.datetime64(s["t_known"].tz_convert(None)) < busy_until:
            row["status"] = "BLOCKED_POSITION"
            rows.append(row)
            continue
        r = ex.run(s, spread, slip)
        if r is None:
            continue
        row.update(r)
        if r["status"] == "FILLED":
            busy_until = r["t_exit"] + np.timedelta64(1, "m")
        rows.append(row)
    return pd.DataFrame(rows)


def stats(df):
    f = df[df.status == "FILLED"] if len(df) else df
    if len(f) == 0:
        return dict(n=0)
    R = f.R.to_numpy()
    eq = np.cumsum(R)
    dd = np.max(np.maximum.accumulate(np.concatenate([[0], eq]))[1:] - eq) if len(eq) else 0
    streak = cur = 0
    for x in R:
        cur = cur + 1 if x < 0 else 0
        streak = max(streak, cur)
    d = pd.Series(R, index=pd.to_datetime(f.t_entry)).groupby(lambda x: x.date()).sum()
    w = pd.Series(R, index=pd.to_datetime(f.t_entry)).resample("W").sum()
    mo = pd.Series(R, index=pd.to_datetime(f.t_entry)).resample("MS").sum()
    gp, gl = R[R > 0].sum(), -R[R < 0].sum()
    return dict(n=int(len(R)), win=round(float((R > 0).mean()) * 100, 1), R_per_trade=round(float(R.mean()), 3),
                net_R=round(float(R.sum()), 1), PF=round(float(gp / gl), 2) if gl > 0 else None,
                maxDD_R=round(float(dd), 1), max_lose_streak=int(streak),
                worst_day_R=round(float(d.min()), 2), loss_days=int((d < 0).sum()), days=int(len(d)),
                loss_weeks=int((w[w != 0] < 0).sum()), loss_months=int((mo[mo != 0] < 0).sum()),
                months=int((mo != 0).sum()), trades_per_month=round(len(R) / max(1, (mo != 0).sum()), 1),
                tp=int((f.reason == "TP").sum()), sl=int(f.reason.str.startswith("SL").sum()),
                timeout=int((f.reason == "TIMEOUT").sum()))


def split(df, a, b):
    if len(df) == 0:
        return df
    t = pd.to_datetime(df.t_known, utc=True)
    return df[(t >= pd.Timestamp(a, tz="UTC")) & (t < pd.Timestamp(b, tz="UTC"))]


def random_baseline(signals, ex, m5, spread, slip, reps=20, seed=7):
    """Moi tin hieu that -> tin hieu cung chieu, cung gio trong ngay, cung SL theo ATR, cung TP(R), ngay khac cung nam."""
    rng = np.random.default_rng(seed)
    m5t = m5.set_index("t_close")
    by_year = {y: g for y, g in m5.groupby(m5.t_close.dt.year)}
    out = []
    for s in signals:
        t = s["t_known"]
        a = m5t.atr.asof(t)
        if np.isnan(a) or a <= 0:
            continue
        slm = abs(s["ref"] - s["sl"]) / a
        g = by_year.get(t.year)
        cand = g[(g.t_close.dt.hour == t.hour) & (g.t_close.dt.minute == t.minute)]
        if len(cand) < 5:
            continue
        for _ in range(reps):
            r = cand.iloc[rng.integers(len(cand))]
            if np.isnan(r.atr):
                continue
            tp_r = s["tp_r"] if s["tp_r"] else 1.5
            rs = dict(engine=s["engine"], side=s["side"], t_known=r.t_close,
                      sl=r.close - s["side"] * slm * r.atr, tp_r=tp_r, tp_price=None,
                      timeout_min=s["timeout_min"], ref=r.close)
            res = ex.run(rs, spread, slip)
            if res and res.get("status") == "FILLED":
                out.append(dict(engine=s["engine"], t_known=r.t_close, R=res["R"], status="FILLED",
                                t_entry=res["t_entry"], reason=res["reason"]))
    return pd.DataFrame(out)


def main(data_dir, out_dir):
    out = Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)
    m1, ev = load(data_dir)
    print("M1 rows", len(m1))
    m5, m15, h1 = resample(m1, "5min"), resample(m1, "15min"), resample(m1, "1h")
    for b in (m5, m15, h1):
        b["atr"] = atr(b)
        b["rsi14"] = rsi(b.close, 14)
        b["rsi6"] = rsi(b.close, 6)
    h1["e50"] = h1.close.ewm(span=50, adjust=False).mean()
    h1["e200"] = h1.close.ewm(span=200, adjust=False).mean()
    h1["adx"] = adx(h1)
    h1x = h1.rename(columns={"e50": "h1_e50", "e200": "h1_e200", "adx": "h1_adx"})
    m5 = attach_h1(m5, h1x, ["h1_e50", "h1_e200", "h1_adx"]).reset_index(drop=True)
    m15 = attach_h1(m15, h1x, ["h1_e50", "h1_e200", "h1_adx"]).reset_index(drop=True)
    zones = h1_zones(h1)
    print("bars", len(m5), len(m15), len(h1))

    sigs = {}
    sigs["A"] = engine_A(m5)
    sigs["B"] = engine_B(m15, m5)
    sigs["C"] = engine_C(m15, m5)
    sigs["D"] = engine_D(m5)
    sigs["Z2"] = engine_Z2(m15, h1, zones)
    sigs["Z3"] = engine_Z3(m5, h1, zones)
    for k in sigs:
        sigs[k] = [s for s in sigs[k] if s["t_known"] >= EVAL_START]
        print(k, "signals", len(sigs[k]))

    # trang thai H1 luc tin hieu (de lap bang trang thai x engine)
    h1s = h1.set_index("t_close")

    def state(t):
        try:
            r = h1s.loc[:t].iloc[-1]
        except IndexError:
            return "UNKNOWN"
        if np.isnan(r.adx) or np.isnan(r.e200):
            return "UNKNOWN"
        if r.adx < 20:
            return "RANGE"
        return "UP" if r.e50 > r.e200 else "DOWN"

    ex = Exec(m1)
    res = {"periods": {}, "signals": {k: len(v) for k, v in sigs.items()}}
    alltrades = []
    for cname, (sp, sl_) in COSTS.items():
        for eng, ss in sigs.items():
            df = simulate(ss, ex, sp, sl_)
            df["cost"] = cname
            df["mode"] = "solo"
            alltrades.append(df)
        allsig = [s for v in sigs.values() for s in v]
        for mode, evx in (("combo", None), ("combo_news", ev)):
            df = simulate(allsig, ex, sp, sl_, ev=evx, rank=PRIORITY)
            df["cost"] = cname
            df["mode"] = mode
            alltrades.append(df)
    T = pd.concat(alltrades, ignore_index=True)
    T["state"] = [state(t) for t in T.t_known]
    T["session"] = [("ASIA" if t.hour < 7 else "LONDON" if t.hour < 12 else "NY" if t.hour < 17 else "LATE")
                    for t in T.t_known]

    # doi chung ngau nhien (chi phi co so)
    rb = []
    for eng, ss in sigs.items():
        df = random_baseline(ss, ex, m5, *COSTS["base"])
        rb.append(df)
    RB = pd.concat(rb, ignore_index=True)

    table = []
    for pname, a, b in PERIODS:
        for cname in COSTS:
            for mode in ("solo", "combo", "combo_news"):
                sub = T[(T.cost == cname) & (T["mode"] == mode)]
                engines = list(sigs) if mode == "solo" else ["ALL"]
                for eng in engines:
                    d = sub if eng == "ALL" else sub[sub.engine == eng]
                    d = split(d, a, b)
                    st = stats(d)
                    st.update(period=pname, cost=cname, mode=mode, engine=eng,
                              blocked_pos=int((d.status == "BLOCKED_POSITION").sum()) if len(d) else 0,
                              blocked_news=int((d.status == "BLOCKED_NEWS").sum()) if len(d) else 0,
                              skipped=int(d.status.str.startswith("SKIP").sum()) if len(d) else 0)
                    if mode == "solo" and cname == "base":
                        r = split(RB[RB.engine == eng], a, b)
                        st["random_R_per_trade"] = round(float(r.R.mean()), 3) if len(r) else None
                        st["edge_vs_random"] = (round(st["R_per_trade"] - st["random_R_per_trade"], 3)
                                                if st.get("n") and st["random_R_per_trade"] is not None else None)
                    table.append(st)
    tab = pd.DataFrame(table)
    tab.to_csv(out / "summary_r1.csv", index=False)

    # bang trang thai x engine x chieu, chi phi co so, solo, VAL+HOLDOUT
    f = T[(T.cost == "base") & (T["mode"] == "solo") & (T.status == "FILLED")]
    f = split(f, "2024-01-01", "2026-01-10")
    st_tab = f.groupby(["engine", "state", "side"]).R.agg(n="size", R_mean="mean", win=lambda x: (x > 0).mean() * 100)
    st_tab.round(3).to_csv(out / "state_engine_side_val_holdout.csv")
    ses = f.groupby(["engine", "session"]).R.agg(n="size", R_mean="mean").round(3)
    ses.to_csv(out / "session_engine_val_holdout.csv")

    # theo thang, combo co tin, chi phi co so
    cm = T[(T.cost == "base") & (T["mode"] == "combo_news") & (T.status == "FILLED")].copy()
    cm["month"] = pd.to_datetime(cm.t_entry).dt.to_period("M")
    mon = cm.groupby("month").R.agg(n="size", net_R="sum", win=lambda x: round((x > 0).mean() * 100, 1))
    mon.round(2).to_csv(out / "monthly_combo_news.csv")
    sm = T[(T.cost == "base") & (T["mode"] == "solo") & (T.status == "FILLED")].copy()
    sm["month"] = pd.to_datetime(sm.t_entry).dt.to_period("M")
    sm.groupby(["engine", "month"]).R.agg(n="size", net_R="sum").round(2).to_csv(out / "monthly_solo.csv")

    T.drop(columns=[c for c in ("t_entry", "t_exit") if c not in T]).to_csv(out / "trades_r1.csv.gz", index=False)
    print(tab[(tab.cost == "base")].to_string())


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])
