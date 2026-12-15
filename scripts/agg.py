"""Aggregate EA reports (schema v2, kind "ea_agg"): validator / sanitiser and merge logic.

A v2 report carries ONLY aggregated statistics per period (day, rolling week, month to date):
no individual trades, no times, no prices, no SL/TP, no tickets. Method names are replaced by
codes (M001..M999) in the EA; anything that does not look like a code is folded into M000.

The validator is a whitelist: unknown keys are dropped and their names are returned so the
caller can log what was stripped (never the values).
"""
from __future__ import annotations

import datetime as dt
import math
import re

from zumi_common import mask_secrets

PERIODS = ("day", "week", "mtd", "r30")   # r30 = rolling 30 days (coordinator input)
WEEKDAYS = ("Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun")
BUCKETS = ("00", "04", "08", "12", "16", "20")  # 4-hour UTC buckets of the entry time
MIN_CELL_N = 3                                    # grid cells below this count show no win data
METHOD_RE = re.compile(r"^M\d{3}$")
PHASE_RE = re.compile(r"[^A-Za-z0-9_-]")
FLAG_KEY_RE = re.compile(r"[^a-z0-9_:.-]")
RULES = ("no_sl", "risk_cap", "news", "daily_cap")
AGG_SIDES = ("buy", "sell")   # by_side keys (coordinator R09); any other key is dropped
# bridge 2.7: session of the entry (UTC hour bands, = ZGB_SESS_*_H in mql5/ZumiGitHubBridge.mqh); by_session keys
# Each band starts on a BUCKETS boundary, so by_session is a coarsening of the mtd grid and reveals no extra entry time.
SESSION_BANDS_UTC = ((0, "ASIA"), (8, "LON"), (12, "NY"), (20, "OFF"))   # (first UTC hour, label), ascending
AGG_SESSIONS = tuple(label for _, label in SESSION_BANDS_UTC)

AGG_INT = ("n", "wins", "losses", "be", "max_ls", "cur_ls", "lead_ls", "n_hand")   # 3.2: n_hand = EA positions closed by hand
AGG_FLOAT = ("win_pct", "net_r", "avg_r", "gross_win_r", "gross_loss_r", "pf", "net_pct", "dd_pct",
             "mae_r", "mfe_r", "n_r", "n_ex")
GROUP_KEYS = {"n": int, "wins": int, "win_pct": float, "net_r": float, "net_pct": float,
              "cur_ls": int, "l20_n": int, "l20_wins": int}   # streak / last-20 trades of the group
EQ_KEYS = ("day_pl_pct", "eq_day_pct", "float_pct")
# per-trade style keys: if any of these show up anywhere they are stripped (and reported)
PER_TRADE_KEYS = {"trades", "log", "deal", "deals", "pos", "position", "ticket", "order", "t", "t_in", "t_out",
                  "time", "open_time", "close_time", "in", "out", "price", "entry", "exit", "sl", "tp", "bid",
                  "ask", "pc", "d1_open", "atr", "move", "cmt", "comment", "magic", "login", "account", "balance",
                  "equity", "profit", "pl", "volume", "vol", "vol_in"}


REASONS = ("periodic", "dayend", "flag", "manual", "deinit", "heartbeat")   # anything else -> "other"

# ---- mkt.ctx (bridge 2.4 / EA161 v1.31): EA market context, bucketed or relative values only (no prices, no times)
CTX_TFS = ("D1", "H4", "H1", "M15")
CTX_TF_INT = {"dir": (-1, 1), "rsi": (0, 100), "adx": (0, 100), "pb": (-100, 200), "ichi": (-1, 1)}
CTX_TF_SIGN = ("e50", "e200")                                     # -1 / 1 only
CTX_CANDLES = ("OTHER", "ENG_UP", "ENG_DN", "PIN_UP", "PIN_DN", "INSIDE", "OUTSIDE", "DOJI", "MARU_UP", "MARU_DN")
CTX_REV_RE = re.compile(r"^(?:(?:W1|D1|H4|H1|M15):(?:SWEEP_HI|SWEEP_LO|PIN_BULL|PIN_BEAR|ENGULF_BULL|ENGULF_BEAR|"
                        r"DIV_BULL|DIV_BEAR)|REF:R[1-9])$")
CTX_REV_MAX = 8
CTX_PHASE_RE = re.compile(r"^[A-Z]{2,8}$")
CTX_CR_RE = re.compile(r"^(?:OFF|OK|BLOCK(?::(?:VOL|SPREAD|GAP|NEWS|DAYSTOP|WEEKSTOP|SAMESIDE|OTHER))?)$")
CTX_ATR_MAX = 50.0                                                # |distance| in ATR(H1) units; a price is far above this
CTX_SCN = {"a": ("p", "to_atr"), "b": ("p", "pb_atr", "to_atr"), "c": ("p", "to_atr", "ext_atr")}
# EA161 v1.33: Confluence Direction Score (x100, -100..100), its side, the global.side the EA applies, per-TF sub-scores
CTX_CDS_TFS = ("W1", "D1", "H4", "H1", "M15", "M5")
CTX_CDS_SIDES = ("buy", "sell", "flat")
CTX_GSIDES = ("both", "buy", "sell", "auto")


# ---- data.shadow (bridge 2.5 / EA161 v1.32): blocked signals traded virtually at 1R (counts and R only, no prices / times / names)
SHADOW_REASONS = ("CELL", "CTRL", "NEWS", "CRISIS", "CAP", "SPREAD", "BREAKER", "OTHER", "SIDE", "VIRT")   # SIDE: v1.33 direction bias
# VIRT (EA v5u-zs62): trades of a virtual module that never sends orders (not a blocked signal); kept apart from the blocked totals
SHADOW_BLOCK_REASONS = tuple(r for r in SHADOW_REASONS if r != "VIRT")
SHADOW_PERIODS = ("day", "week", "mtd", "r30")
_SHADOW_RS = "|".join(SHADOW_REASONS)
SHADOW_METHOD_RE = re.compile(rf"^M\d{{3}}:(?:{_SHADOW_RS})$")
SHADOW_PHASE_RE = re.compile(rf"^(?:[A-Z]{{2,8}}|none):(?:{_SHADOW_RS})$")
SHADOW_SESSION_RE = re.compile(rf"^(?:{'|'.join(AGG_SESSIONS)}):(?:{_SHADOW_RS})$")   # bridge 2.7: "SESS:REASON"
SHADOW_METHOD_MAX = 30                                            # the EA sends the top 30 method code x reason cells
SHADOW_PHASE_MAX = 40
SHADOW_SESSION_MAX = len(AGG_SESSIONS) * len(SHADOW_REASONS)
SHADOW_N_MAX = 1_000_000
SHADOW_R_PER_TRADE = 2.5                                          # |R| of one virtual trade: SL -1, TP <= 2R (EA135 mode 2)
SHADOW_R_PER_TRADE_VIRT = 25.0                                    # VIRT: trailed breakout trades, R = move / initial stop (EA clamps at 25)


def _shadow_r_cap(reason: str) -> float:
    return SHADOW_R_PER_TRADE_VIRT if reason == "VIRT" else SHADOW_R_PER_TRADE


def session_of(hour_utc: int) -> str:
    """Session label of a UTC hour (0..23), the same bands as the bridge's ZGB_SessionOf."""
    label = SESSION_BANDS_UTC[0][1]
    for first, name in SESSION_BANDS_UTC:
        if hour_utc >= first:
            label = name
    return label


def _shadow_row(v, path: str, stripped: set, full: bool, r_cap: float = SHADOW_R_PER_TRADE) -> dict | None:
    """{"n", "wins"[, "losses", "to"], "net_r"} with wins + losses <= n and |net_r| <= r_cap x n (2.5 R, VIRT 25 R); None when invalid."""
    if not isinstance(v, dict):
        return None
    keys = ("n", "wins", "losses", "to", "net_r") if full else ("n", "wins", "net_r")
    for k in v:
        if k not in keys:
            _note(stripped, path, k)
    n = _int_in(v.get("n"), 1, SHADOW_N_MAX)
    if n is None:
        return None
    out = {"n": n}
    for k in keys[1:-1]:
        c = _int_in(v.get(k, 0), 0, n)
        if c is None:
            _note(stripped, path, k)
            return None
        out[k] = c
    if out["wins"] + out.get("losses", 0) > n:
        return None
    r = _float_in(v.get("net_r", 0.0), -r_cap * n - 0.01, r_cap * n + 0.01, 3)
    if r is None:
        _note(stripped, path, "net_r")
        return None
    out["net_r"] = r
    return out


def _shadow_cells(v, path: str, stripped: set, key_re, cap: int) -> dict:
    out: dict = {}
    if not isinstance(v, dict):
        _note(stripped, path.rsplit(".", 1)[0], path.rsplit(".", 1)[1])
        return out
    for k, row in list(v.items())[:1000]:
        if not isinstance(k, str) or not key_re.match(k):
            stripped.add(f"{path}.<invalid>")                       # the key could be a method name: never logged
            continue
        clean = _shadow_row(row, f"{path}.<cell>", stripped, False, _shadow_r_cap(k.rsplit(":", 1)[-1]))
        if clean is None:
            stripped.add(f"{path}.<invalid>")
        else:
            out[k] = clean
    if len(out) > cap:
        stripped.add(f"{path}.<truncated>")
        out = dict(sorted(out.items(), key=lambda kv: (-kv[1]["n"], kv[0]))[:cap])
    return out


def sanitize_shadow(obj, stripped: set, path: str = "data.shadow") -> dict | None:
    """Whitelist validator for the EA blocked-signal shadow statistics. Returns None when nothing valid is left."""
    if not isinstance(obj, dict):
        _note(stripped, "data", "shadow")
        return None
    out: dict = {}
    for k, v in obj.items():
        val = None
        if k == "v":
            val = _int_in(v, 1, 9)
        elif k == "open":
            val = _int_in(v, 0, 100_000)
        elif k == "periods" and isinstance(v, dict):
            per: dict = {}
            for pk, pv in v.items():
                if pk not in SHADOW_PERIODS or not isinstance(pv, dict):
                    _note(stripped, f"{path}.periods", pk)
                    continue
                rows = {}
                for rk, rv in pv.items():
                    clean = (_shadow_row(rv, f"{path}.periods.{pk}.{rk}", stripped, True, _shadow_r_cap(rk))
                             if rk in SHADOW_REASONS else None)
                    if clean is None:
                        _note(stripped, f"{path}.periods.{pk}", rk)
                    else:
                        rows[rk] = clean
                per[pk] = rows
            val = per
        elif k == "by_method":
            val = _shadow_cells(v, f"{path}.by_method", stripped, SHADOW_METHOD_RE, SHADOW_METHOD_MAX)
        elif k == "by_phase":
            val = _shadow_cells(v, f"{path}.by_phase", stripped, SHADOW_PHASE_RE, SHADOW_PHASE_MAX)
        elif k == "by_session":
            val = _shadow_cells(v, f"{path}.by_session", stripped, SHADOW_SESSION_RE, SHADOW_SESSION_MAX)
        if val is None:
            _note(stripped, path, k)
        else:
            out[k] = val
    return out if "periods" in out else None


class AggError(ValueError):
    pass


def _int_in(v, lo, hi):
    """int in [lo, hi]; floats only when integral (the EA sends integers)."""
    if isinstance(v, bool) or not isinstance(v, (int, float)):
        return None
    if isinstance(v, float) and (not math.isfinite(v) or not v.is_integer()):
        return None
    v = int(v)
    return v if lo <= v <= hi else None


def _float_in(v, lo, hi, nd):
    if isinstance(v, bool) or not isinstance(v, (int, float)) or not math.isfinite(float(v)):
        return None
    v = float(v)
    return round(v, nd) if lo <= v <= hi else None


def _fields(obj, path: str, stripped: set, spec: dict) -> dict:
    """spec: key -> validator(value) returning the clean value or None. Unknown / invalid keys are noted."""
    out = {}
    for k, v in obj.items():
        val = spec[k](v) if k in spec else None
        if val is None:
            _note(stripped, path, k)
        else:
            out[k] = val
    return out


def sanitize_ctx(obj, stripped: set, path: str = "data.mkt.ctx") -> dict | None:
    """Whitelist validator for the EA market context. Every key, range and code is checked; anything else is
    dropped (key names only are noted). Returns None when nothing valid is left."""
    if not isinstance(obj, dict):
        _note(stripped, path.rsplit(".", 1)[0], path.rsplit(".", 1)[1])
        return None
    sign = lambda v: _int_in(v, -1, 1) if v in (-1, 1) else None   # noqa: E731
    atr = lambda v: _float_in(v, -CTX_ATR_MAX, CTX_ATR_MAX, 2)       # noqa: E731
    pct = lambda v: _int_in(v, 0, 100)                              # noqa: E731
    out: dict = {}
    for k, v in obj.items():
        val = None
        if k == "tf" and isinstance(v, dict):
            tfs = {}
            for tf, row in v.items():
                if tf not in CTX_TFS or not isinstance(row, dict):
                    _note(stripped, f"{path}.tf", tf)
                    continue
                spec = {f: (lambda x, lo=lo, hi=hi: _int_in(x, lo, hi)) for f, (lo, hi) in CTX_TF_INT.items()}
                spec.update({f: sign for f in CTX_TF_SIGN})
                clean = _fields(row, f"{path}.tf.{tf}", stripped, spec)
                if clean:
                    tfs[tf] = clean
            val = tfs or None
        elif k == "phase":
            val = v if isinstance(v, str) and CTX_PHASE_RE.match(v) else None
        elif k == "ref":
            val = sign(v)
        elif k == "rev" and isinstance(v, list):
            codes: list[str] = []
            for item in v[:64]:
                if isinstance(item, str) and CTX_REV_RE.match(item):
                    if item not in codes:
                        codes.append(item)
                else:
                    stripped.add(f"{path}.rev.<invalid>")
            if len(codes) > CTX_REV_MAX:
                stripped.add(f"{path}.rev.<truncated>")
            val = codes[:CTX_REV_MAX]
        elif k in ("sr_up_atr", "sr_dn_atr"):
            val = _float_in(v, 0.0, 20.0, 2)                        # the EA caps the S/R distance at 20 ATR
        elif k == "vol" and isinstance(v, dict):
            val = _fields(v, f"{path}.vol", stripped, {
                "atrp": lambda x: _float_in(x, 0.0, 10.0, 2),        # ATR(H1) in % of price
                "terc": lambda x: x if x in ("L", "N", "H") else None,
                "rk": pct}) or None
        elif k == "mv" and isinstance(v, dict):
            val = _fields(v, f"{path}.mv", stripped, {"h4": atr, "h24": atr}) or None
        elif k in ("w1", "d1", "h4"):
            val = v if v in CTX_CANDLES else None
        elif k == "an" and isinstance(v, dict):
            val = _fields(v, f"{path}.an", stripped, {"pl": lambda x: _float_in(x, 0.0, 1.0, 2),
                                                       "ps": lambda x: _float_in(x, 0.0, 1.0, 2),
                                                       "n": lambda x: _int_in(x, 0, 1000)}) or None
        elif k == "scn" and isinstance(v, dict):
            scn: dict = {}
            for sk, sv in v.items():
                if sk == "n":
                    sval = _int_in(sv, 1, 1000)
                elif sk == "h":
                    sval = _int_in(sv, 1, 168)
                elif sk == "none":
                    sval = pct(sv)
                elif sk in CTX_SCN and isinstance(sv, dict):
                    spec = {f: (pct if f == "p" else atr) for f in CTX_SCN[sk]}
                    sval = _fields(sv, f"{path}.scn.{sk}", stripped, spec)
                    sval = sval if "p" in sval else None             # a scenario without its probability is useless
                else:
                    sval = None
                if sval is None:
                    _note(stripped, f"{path}.scn", sk)
                else:
                    scn[sk] = sval
            val = scn if any(s in scn for s in CTX_SCN) else None
        elif k == "cds":
            val = _int_in(v, -100, 100)
        elif k == "side":
            val = v if v in CTX_CDS_SIDES else None
        elif k == "gside":
            val = v if v in CTX_GSIDES else None
        elif k == "cds_tf" and isinstance(v, dict):
            val = _fields(v, f"{path}.cds_tf", stripped, {tf: (lambda x: _int_in(x, -100, 100)) for tf in CTX_CDS_TFS}) or None
        elif k == "dir_auc":
            val = _float_in(v, 0.0, 1.0, 3)
        elif k == "cr":
            val = v if isinstance(v, str) and CTX_CR_RE.match(v) else None
        if val is None:
            _note(stripped, path, k)
        else:
            out[k] = val
    return out or None


def _num(v, typ):
    if isinstance(v, bool) or v is None:
        return None
    try:
        out = typ(v)
    except (TypeError, ValueError):
        return None
    if isinstance(out, float) and not math.isfinite(out):
        return None
    return out


SAFE_KEY_RE = re.compile(r"^[A-Za-z0-9_]{1,24}$")


def _note(stripped: set, path: str, key) -> None:
    # Only report key names that look like identifiers: an arbitrary key could be a method name.
    key = str(key) if SAFE_KEY_RE.match(str(key)) else "<other>"
    stripped.add(f"{path}.{key}" if path else key)


def _group(obj, path: str, stripped: set) -> dict | None:
    if not isinstance(obj, dict):
        return None
    out = {}
    for k, v in obj.items():
        if k in GROUP_KEYS:
            val = _num(v, GROUP_KEYS[k])
            if val is not None:
                out[k] = val
        else:
            _note(stripped, path, k)
    if "n" not in out:
        return None
    if "wins" not in out and out.get("win_pct") is not None:
        out["wins"] = int(round(out["n"] * out["win_pct"] / 100.0))
    return out


def _merge_group(a: dict, b: dict) -> dict:
    # cur_ls / l20_* describe the END of one sequence and are not additive: they are dropped here
    out = {"n": a.get("n", 0) + b.get("n", 0), "wins": a.get("wins", 0) + b.get("wins", 0),
           "net_r": round(a.get("net_r", 0.0) + b.get("net_r", 0.0), 3)}
    if "net_pct" in a or "net_pct" in b:
        out["net_pct"] = round(a.get("net_pct", 0.0) + b.get("net_pct", 0.0), 4)
    out["win_pct"] = round(100.0 * out["wins"] / out["n"], 1) if out["n"] else None
    return out


def _groups(obj, path: str, stripped: set, key_ok) -> dict:
    out: dict = {}
    if not isinstance(obj, dict):
        return out
    for raw_key, val in obj.items():
        key = key_ok(str(raw_key))
        g = _group(val, f"{path}.{key}", stripped)   # mapped key only: raw names never reach the log
        if g is None:
            continue
        if key != raw_key:
            stripped.add(f"{path}.<renamed>")
        out[key] = _merge_group(out[key], g) if key in out else g
    return out


def _method_key(k: str) -> str:
    return k if METHOD_RE.match(k) else "M000"   # raw method names are never kept


def _phase_key(k: str) -> str:
    return PHASE_RE.sub("", k)[:24] or "none"


def _method_phase_key(k: str) -> str:
    code, _, phase = k.partition(":")
    return f"{_method_key(code)}:{_phase_key(phase)}"


def _grid(obj, path: str, stripped: set) -> dict:
    out: dict = {}
    if not isinstance(obj, dict):
        return out
    for wd, row in obj.items():
        if wd not in WEEKDAYS or not isinstance(row, dict):
            _note(stripped, path, wd)
            continue
        for b, cell in row.items():
            if b not in BUCKETS or not isinstance(cell, dict):
                _note(stripped, f"{path}.{wd}", b)
                continue
            n = _num(cell.get("n"), int)
            if not n or n <= 0:
                continue
            c = {"n": n}
            wins = _num(cell.get("wins"), int)
            if wins is None and cell.get("win_pct") is not None:
                wins = int(round(n * float(cell["win_pct"]) / 100.0))
            if n >= MIN_CELL_N and wins is not None:   # small cells: count only
                c["wins"] = max(0, min(wins, n))
                c["win_pct"] = round(100.0 * c["wins"] / n, 1)
            out.setdefault(wd, {})[b] = c
    return out


MAN_KEYS = ("n", "wins", "net_pct")
MAN_N_MAX = 100_000
MAN_PCT_MAX = 1000.0


def _man_block(v, path: str, stripped: set) -> dict | None:
    """{"n", "wins", "net_pct"} of positions opened by hand; wins <= n; None when invalid."""
    if not isinstance(v, dict):
        return None
    for k in v:
        if k not in MAN_KEYS:
            _note(stripped, path, k)
    n = _int_in(v.get("n", 0), 0, MAN_N_MAX)
    w = _int_in(v.get("wins", 0), 0, MAN_N_MAX)
    pct = _float_in(v.get("net_pct", 0.0), -MAN_PCT_MAX, MAN_PCT_MAX, 3)
    if n is None or w is None or pct is None or w > n:
        return None
    return {"n": n, "wins": w, "net_pct": pct}


def sanitize_agg_block(obj, path: str, stripped: set) -> dict | None:
    if not isinstance(obj, dict):
        return None
    out: dict = {}
    for k, v in obj.items():
        if k in AGG_INT:
            val = _num(v, int)
        elif k in AGG_FLOAT:
            val = _num(v, float)
        elif k in ("from", "to"):
            val = str(v)[:10] if re.match(r"^\d{4}-\d{2}-\d{2}$", str(v)[:10]) else None
        elif k == "rule":
            val = {r: _num(c, int) for r, c in (v or {}).items() if r in RULES and _num(c, int) is not None} \
                if isinstance(v, dict) else None
        elif k == "by_method":
            val = _groups(v, f"{path}.by_method", stripped, _method_key)
        elif k == "by_phase":
            val = _groups(v, f"{path}.by_phase", stripped, _phase_key)
        elif k == "by_method_phase":
            val = _groups(v, f"{path}.by_method_phase", stripped, _method_phase_key)
        elif k in ("by_side", "by_session"):
            allowed, norm = (AGG_SIDES, str.lower) if k == "by_side" else (AGG_SESSIONS, str.upper)
            keep = {}
            for sk, sv in (v.items() if isinstance(v, dict) else []):
                if norm(str(sk)) in allowed:
                    keep[norm(str(sk))] = sv
                else:
                    stripped.add(f"{path}.{k}.<invalid>")   # never log the raw key
            val = _groups(keep, f"{path}.{k}", stripped, lambda x: x)
        elif k == "grid":
            val = _grid(v, f"{path}.grid", stripped)
        elif k == "man":   # 3.2: positions opened by hand, kept apart from the EA statistics (counts and % only)
            val = _man_block(v, f"{path}.man", stripped)
        else:
            _note(stripped, path, k)
            continue
        if val is not None:
            out[k] = val
    if "n" not in out:
        out["n"] = 0
    return out


CTL_NUM = {"rm": (0.0, 2.0), "cap": (0.0, 2.0), "orp": (0.0, 100.0), "exp_h": (-1e4, 1e4)}
CTL_FLAGS = ("act", "g_act", "pause_all")
CTL_SIDES = ("both", "buy", "sell", "auto")
ORISK_NUM = ("tot", "zumi", "dj", "e1", "gb", "twp", "twp_shadow", "other", "max", "max_dje1")  # 3.1: twp, twp_shadow


def sanitize_ctl(v: dict, stripped: set) -> dict:
    """Bridge 2.9 'ctl' block: applied control seq and global values. Numbers only, clamped; unknown keys stripped."""
    out: dict = {}
    for k, x in v.items():
        if k == "seq" and _num(x, int) is not None and 0 <= _num(x, int) < 10 ** 9:
            out["seq"] = _num(x, int)
        elif k in CTL_FLAGS and x in (0, 1):
            out[k] = int(x)
        elif k in CTL_NUM and _num(x, float) is not None:
            lo, hi = CTL_NUM[k]
            out[k] = round(min(max(_num(x, float), lo), hi), 2)
        elif k == "side" and x in CTL_SIDES:
            out[k] = x
        else:
            _note(stripped, "data.ctl", k)
    return out


def sanitize_orisk(v: dict, stripped: set) -> dict:
    """Bridge 2.9 'orisk' block: open risk % of balance by engine family (aggregate, no trade detail)."""
    out: dict = {}
    for k, x in v.items():
        if k in ORISK_NUM and _num(x, float) is not None:
            out[k] = round(min(max(_num(x, float), 0.0), 1000.0), 3)
        elif k == "no_sl" and _num(x, int) is not None and 0 <= _num(x, int) < 10000:
            out[k] = _num(x, int)
        else:
            _note(stripped, "data.orisk", k)
    return out


DPP_FAMS = ("zumi", "dj", "e1", "gb", "twp", "other")
DPP_PCT = ("peak_pct", "end_pct", "cur_pct", "give_pct", "dep_pct", "give_old_pct", "give_new_pct")
DPP_INT = {"gap_min": (0, 1440), "tz_h": (-12, 14), "n_ops": (0, 1000), "n_new_after_peak": (0, 1000)}


def _dpp_day(v, stripped: set, path: str) -> dict | None:
    """One day of the bridge 3.0 'dpp' block: % of day-start equity and counts only, clamped; unknown keys stripped."""
    if not isinstance(v, dict):
        return None
    out: dict = {}
    for k, x in v.items():
        if k == "day" and isinstance(x, str) and re.match(r"^\d{4}-\d{2}-\d{2}$", x):
            out[k] = x
        elif k in ("complete", "flip") and (x is None or (x in (0, 1) and not isinstance(x, float))):
            out[k] = None if x is None else int(x)
        elif k == "start_src" and x in ("full", "late"):
            out[k] = x
        elif k in DPP_PCT and (x is None or _num(x, float) is not None):
            out[k] = None if x is None else round(min(max(_num(x, float), -100.0), 100.0), 3)
        elif k == "retained" and (x is None or _num(x, float) is not None):
            out[k] = None if x is None else round(min(max(_num(x, float), -100.0), 100.0), 3)
        elif k in DPP_INT and _num(x, int) is not None and not isinstance(x, float):
            lo, hi = DPP_INT[k]
            out[k] = min(max(_num(x, int), lo), hi)
        elif k in ("give_by", "n_open_peak") and isinstance(x, dict):
            sub: dict = {}
            for fk, fx in x.items():
                if fk not in DPP_FAMS:
                    _note(stripped, f"{path}.{k}", fk)
                elif k == "give_by" and (fx is None or _num(fx, float) is not None):
                    sub[fk] = None if fx is None else round(min(max(_num(fx, float), -100.0), 100.0), 3)
                elif k == "n_open_peak" and _num(fx, int) is not None and not isinstance(fx, float):
                    sub[fk] = min(max(_num(fx, int), 0), 1000)
                else:
                    _note(stripped, f"{path}.{k}", fk)
            out[k] = sub
        else:
            _note(stripped, path, k)
    return out if out.get("day") else None


def sanitize_dpp(v: dict, stripped: set) -> dict:
    """Bridge 3.0 'dpp' block: daily equity peak / giveback, record only. Keeps 'prev' and 'cur' days."""
    out: dict = {}
    for k, x in v.items():
        if k in ("prev", "cur") and (x is None or isinstance(x, dict)):
            day = _dpp_day(x, stripped, f"data.dpp.{k}")
            if day:
                out[k] = day
        else:
            _note(stripped, "data.dpp", k)
    return out


def sanitize_v2(payload: dict, rcfg: dict, now: dt.datetime, acct: str) -> tuple[dict, list[str]]:
    """Whitelist validator for kind 'ea_agg'. Returns (report, sorted list of stripped key paths)."""
    stripped: set = set()
    for k in payload:
        if k not in ("v", "kind", "acct", "rid", "part", "parts", "ts", "data"):
            _note(stripped, "", k)
    data = payload.get("data") or {}
    if not isinstance(data, dict):
        raise AggError("data must be an object")
    ts = _num(payload.get("ts"), int) or int(now.timestamp())
    if abs(ts - now.timestamp()) > 400 * 86400:
        ts = int(now.timestamp())
    day = str(data.get("day", ""))[:10]
    if not re.match(r"^\d{4}-\d{2}-\d{2}$", day):
        day = dt.datetime.fromtimestamp(ts, dt.timezone.utc).date().isoformat()
    out: dict = {"day": day, "periods": {}, "flags": []}
    for k, v in data.items():
        if k in ("ea", "ver"):
            out[k] = mask_secrets(str(v))[:32]
        elif k == "reason":
            out[k] = v if v in REASONS else "other"
            if out[k] == "other":
                _note(stripped, "data", "reason")
        elif k == "phase":
            out[k] = _phase_key(str(v))
        elif k == "day":
            continue
        elif k == "eq" and isinstance(v, dict):
            eq = {}
            for ek, ev in v.items():
                if ek in EQ_KEYS and _num(ev, float) is not None:
                    eq[ek] = _num(ev, float)
                else:
                    _note(stripped, "data.eq", ek)
            out["eq"] = eq
        elif k == "ctl" and isinstance(v, dict):    # bridge 2.9: control the EA applies (ack)
            ctl = sanitize_ctl(v, stripped)
            if ctl:
                out["ctl"] = ctl
        elif k == "orisk" and isinstance(v, dict):  # bridge 2.9: open risk % of balance by engine family
            orisk = sanitize_orisk(v, stripped)
            if orisk:
                out["orisk"] = orisk
        elif k == "dpp" and isinstance(v, dict):    # bridge 3.0: daily profit giveback (record only)
            dpp = sanitize_dpp(v, stripped)
            if dpp:
                out["dpp"] = dpp
        elif k == "mkt" and isinstance(v, dict):
            mkt = {}
            for mk, mv in v.items():
                if mk == "sym":
                    mkt["sym"] = re.sub(r"[^A-Za-z0-9._#-]", "", str(mv))[:16]
                elif mk == "move_atr" and _num(mv, float) is not None:
                    mkt["move_atr"] = round(_num(mv, float), 2)
                elif mk == "ctx":
                    ctx = sanitize_ctx(mv, stripped)
                    if ctx:
                        mkt["ctx"] = ctx
                else:
                    _note(stripped, "data.mkt", mk)
            out["mkt"] = mkt
        elif k == "periods" and isinstance(v, dict):
            for pk, pv in v.items():
                if pk in PERIODS:
                    block = sanitize_agg_block(pv, f"data.periods.{pk}", stripped)
                    if block is not None:
                        out["periods"][pk] = block
                else:
                    _note(stripped, "data.periods", pk)
        elif k == "shadow":
            shadow = sanitize_shadow(v, stripped)
            if shadow:
                out["shadow"] = shadow
        elif k == "flags" and isinstance(v, list):
            for item in v[: int(rcfg.get("max_flags", 50))]:
                if isinstance(item, dict) and item.get("key"):
                    flag = {"key": FLAG_KEY_RE.sub("", str(item["key"]).lower())[:40] or "ea"}
                    if item.get("msg"):
                        flag["msg"] = mask_secrets(str(item["msg"]))[:160]
                    out["flags"].append(flag)
        else:
            _note(stripped, "data", k)
    rep = {"v": 2, "kind": "ea_agg", "acct": acct, "rid": f"{acct}-{ts}", "part": 1, "parts": 1, "ts": ts, "data": out}
    return rep, sorted(stripped)


# ---------------------------------------------------------------- merging
def empty_agg() -> dict:
    return {"n": 0, "wins": 0, "losses": 0, "be": 0, "net_r": 0.0, "gross_win_r": 0.0, "gross_loss_r": 0.0,
            "net_pct": 0.0, "max_ls": 0, "cur_ls": 0, "lead_ls": 0, "dd_pct": 0.0, "n_hand": 0,
            "man": {"n": 0, "wins": 0, "net_pct": 0.0},
            "rule": {}, "by_method": {}, "by_phase": {}, "by_side": {}, "by_session": {}, "grid": {}}


def finish(a: dict) -> dict:
    n, wins, losses = a.get("n", 0), a.get("wins", 0), a.get("losses", 0)
    a["win_pct"] = round(100.0 * wins / (wins + losses), 1) if wins + losses else None
    a["avg_r"] = round(a.get("net_r", 0.0) / n, 3) if n else None
    gl = a.get("gross_loss_r") or 0.0
    a["pf"] = round((a.get("gross_win_r") or 0.0) / gl, 2) if gl > 0 else None
    return a


def merge_aggs(aggs: list[dict]) -> dict:
    """Combine chronologically ordered, non-overlapping period aggregates (e.g. the daily
    aggregates of a week). Counts and R add up exactly; streaks chain through lead_ls/cur_ls;
    the drawdown is a lower bound (max of each part and of the end-of-part P/L path)."""
    out = empty_agg()
    cum = peak = 0.0
    path_dd = 0.0
    mae_w = mfe_w = 0.0
    mae_n = mfe_n = 0
    for a in aggs:
        man = a.get("man") or {}
        for k in ("n", "wins"):
            out["man"][k] += man.get(k, 0) or 0
        out["man"]["net_pct"] = round(out["man"]["net_pct"] + (man.get("net_pct") or 0.0), 4)
        n = a.get("n", 0) or 0
        if not n:
            continue
        out["n_hand"] += a.get("n_hand", 0) or 0
        all_losses = a.get("lead_ls", 0) == n
        if out["n"] == 0:
            out["lead_ls"] = a.get("lead_ls", 0)
        elif out["lead_ls"] == out["n"]:
            out["lead_ls"] += a.get("lead_ls", 0)
        chained = out["cur_ls"] + a.get("lead_ls", 0)
        out["max_ls"] = max(out["max_ls"], a.get("max_ls", 0), chained)
        out["cur_ls"] = chained if all_losses else a.get("cur_ls", 0)
        for k in ("n", "wins", "losses", "be"):
            out[k] += a.get(k, 0) or 0
        for k in ("net_r", "gross_win_r", "gross_loss_r", "net_pct"):
            out[k] = round(out[k] + (a.get(k) or 0.0), 4)
        out["dd_pct"] = max(out["dd_pct"], a.get("dd_pct") or 0.0)
        cum += a.get("net_pct") or 0.0
        peak = max(peak, cum)
        path_dd = max(path_dd, peak - cum)
        for r, c in (a.get("rule") or {}).items():
            out["rule"][r] = out["rule"].get(r, 0) + c
        for fld in ("by_method", "by_phase", "by_side", "by_session"):
            for k, g in (a.get(fld) or {}).items():
                out[fld][k] = _merge_group(out[fld][k], g) if k in out[fld] else dict(g)
        for wd, row in (a.get("grid") or {}).items():
            for b, c in row.items():
                cur = out["grid"].setdefault(wd, {}).setdefault(b, {"n": 0, "wins": 0})
                cur["n"] += c.get("n", 0)
                # a part with a suppressed (small) cell makes the merged win count unknown
                cur["wins"] = None if cur["wins"] is None or "wins" not in c else cur["wins"] + c["wins"]
        if a.get("mae_r") is not None:
            mae_w += a["mae_r"] * n
            mae_n += n
        if a.get("mfe_r") is not None:
            mfe_w += a["mfe_r"] * n
            mfe_n += n
    out["dd_pct"] = round(max(out["dd_pct"], path_dd), 3)
    for row in out["grid"].values():
        for c in row.values():
            if c["n"] >= MIN_CELL_N and c["wins"] is not None:
                c["win_pct"] = round(100.0 * c["wins"] / c["n"], 1)
            else:
                c.pop("wins", None)
    if mae_n:
        out["mae_r"] = round(mae_w / mae_n, 3)
    if mfe_n:
        out["mfe_r"] = round(mfe_w / mfe_n, 3)
    return finish(out)
