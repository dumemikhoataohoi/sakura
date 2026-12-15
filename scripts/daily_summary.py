#!/usr/bin/env python3
"""Render journal analytics: reports/daily/YYYY-MM-DD.md, reports/weekly/YYYY-Www.md,
reports/monthly/YYYY-MM.md and the dashboard data docs/dashboard/data.json.

Output is deterministic (no generation timestamp), so files change only when the
underlying trades / logs change.

Usage:
  python scripts/daily_summary.py --dates 2026-11-25 2026-11-26
  python scripts/daily_summary.py --dates-file touched.txt
  python scripts/daily_summary.py --recent 3          # today and the 2 previous UTC days
  python scripts/daily_summary.py --all               # every day present in the journal
"""
from __future__ import annotations

import argparse
import datetime as dt
import json
import math
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import agg  # noqa: E402
import calendar_events  # noqa: E402
import journal_stats as js  # noqa: E402
import reports_lib as rl  # noqa: E402
import vault  # noqa: E402
from zumi_common import UTC, dumps_pretty, load_config, repo_root, utc_now  # noqa: E402


# ---------------------------------------------------------------- formatting
def f(v, nd: int = 2, sign: bool = False) -> str:
    if v is None:
        return "-"
    if isinstance(v, float) and math.isinf(v):
        return "inf"
    return f"{v:+.{nd}f}" if sign else f"{v:.{nd}f}"


def hhmm(ts) -> str:
    return dt.datetime.fromtimestamp(int(ts), UTC).strftime("%H:%M") if ts else "-"


def md_escape(text: str) -> str:
    return (text or "").replace("|", "/").replace("\n", " ")


def metrics_table(m: dict) -> list[str]:
    return [
        "| trades | W / L / BE | win% | PF | sum R | exp R | sum % | exp % | avg win R | avg loss R | max L-streak | L-streak at end |",
        "|---|---|---|---|---|---|---|---|---|---|---|---|",
        f"| {m['n']} | {m['wins']} / {m['losses']} / {m['be']} | {f(m['win_pct'], 1)} | {f(m['pf'])} | "
        f"{f(m['sum_r'], 2, True)} | {f(m['exp_r'], 3, True)} | {f(m['sum_pct'], 3, True)} | {f(m['exp_pct'], 3, True)} | "
        f"{f(m['avg_win_r'])} | {f(m['avg_loss_r'])} | {m['max_loss_streak']} | {m['end_loss_streak']} |",
    ]


def group_table(title: str, groups) -> list[str]:
    if not groups or (len(groups) == 1 and "(none)" in groups):
        return []
    out = [f"#### {title}", "", "| key | n | win% | PF | sum R | exp R | sum % |", "|---|---|---|---|---|---|---|"]
    for k, m in groups.items():
        out.append(f"| {md_escape(str(k))} | {m['n']} | {f(m['win_pct'], 1)} | {f(m['pf'])} | "
                   f"{f(m['sum_r'], 2, True)} | {f(m['exp_r'], 3, True)} | {f(m['sum_pct'], 3, True)} |")
    return out + [""]


def heatmap_table(cells: dict) -> list[str]:
    if not cells:
        return []
    hours = sorted({h for _, h in cells})
    out = ["#### Weekday x hour (UTC entry): n / sum R", "",
           "| day | " + " | ".join(f"{h:02d}" for h in hours) + " |",
           "|---|" + "---|" * len(hours)]
    for wd in sorted({w for w, _ in cells}):
        row = []
        for h in hours:
            c = cells.get((wd, h))
            row.append(f"{c['n']} / {c['sum_r']:+.1f}" if c else "")
        out.append(f"| {js.WEEKDAYS[wd]} | " + " | ".join(row) + " |")
    return out + [""]


def trades_table(positions: list[dict]) -> list[str]:
    if not positions:
        return []
    out = ["#### Trades", "",
           "| close UTC | pos | sym | side | vol | entry | exit | SL | TP | R | P/L % | risk % | MAE R | MFE R | method | magic | phase | exit |",
           "|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|"]
    for p in positions:
        out.append(
            f"| {hhmm(p['t_out'])} | {p['pos']} | {md_escape(p['sym'])} | {p['side']} | {f(p['vol_in'])} | "
            f"{f(p['entry'], 2)} | {f(p['exit'], 2)} | {f(p['sl'], 2)} | {f(p['tp'], 2)} | {f(p['r'], 2, True)} | "
            f"{f(p['pl_pct'], 3, True)} | {f(p['risk_pct'])} | {f(p['mae_r'])} | {f(p['mfe_r'])} | "
            f"{md_escape(p['method'])} | {p['magic'] if p['magic'] is not None else '-'} | {md_escape(p['phase'])} | "
            f"{md_escape(p['reason'])} |")
    return out + [""]


def dd_table(eps: list[dict]) -> list[str]:
    if not eps:
        return []
    out = ["#### Drawdown episodes (closed P/L %, additive)", "", "| from | trough | recovered | depth % |",
           "|---|---|---|---|"]
    for e in eps:
        out.append(f"| {rl._iso(e['start']) or 'start'} | {rl._iso(e['trough'])} | {rl._iso(e['end']) or 'open'} | {f(e['depth_pct'], 2)} |")
    return out + [""]


def flags_list(flags: list[dict]) -> list[str]:
    if not flags:
        return []
    return ["#### Rule breaks", ""] + [f"- **{fl['rule']}**: {fl['en']} / {fl['vi']}" for fl in flags] + [""]


# ---------------------------------------------------------------- data access
def closed_positions(root: Path) -> dict[str, list[dict]]:
    out = {}
    for acct in rl.list_accounts(root):
        pos = rl.build_positions(rl.read_deals(root, acct))
        rl.write_positions_csv(root, acct, pos)
        out[acct] = [p for p in pos if p["closed"] and p.get("t_out")]
    return out


def day_extras(root: Path, day: dt.date, rcfg: dict) -> dict[str, dict]:
    """Phase/analysis log lines, EA flags and the last equity/market snapshot of ``day`` per account."""
    first = day - dt.timedelta(days=rcfg.get("summary_window_before_d", 1))
    last = day + dt.timedelta(days=rcfg.get("summary_window_after_d", 3))
    out: dict[str, dict] = {}
    for rep in rl.load_reports(root, first, last):
        if rep.get("kind") == "ea_agg":
            continue   # aggregate reports are rendered by agg_section()
        acct = rep.get("acct", "unknown")
        x = out.setdefault(acct, {"log": {}, "flags": {}, "eq": None, "mkt": None, "eq_ts": 0, "phase": None})
        data = rep.get("data", {})
        for item in data.get("log", []):
            if dt.datetime.fromtimestamp(item["t"], UTC).date() == day:
                x["log"][(item["t"], item["m"])] = item
        for item in data.get("flags", []):
            if dt.datetime.fromtimestamp(item["t"], UTC).date() == day:
                x["flags"][(item["key"], item["msg"])] = item
        if dt.datetime.fromtimestamp(rep["ts"], UTC).date() == day and rep["ts"] >= x["eq_ts"]:
            if data.get("eq"):
                x["eq"], x["eq_ts"] = data["eq"], rep["ts"]
            if data.get("mkt"):
                x["mkt"] = data["mkt"]
            if data.get("phase"):
                x["phase"] = data["phase"]
    return out


# ---------------------------------------------------------------- pages
def account_section(acct: str, positions: list[dict], cfg: dict, events: list[dict], kind: str,
                    extra: dict | None = None, history: list[dict] | None = None) -> list[str]:
    out = [f"## Account `{acct}`", ""]
    m = js.metrics(positions)
    out += metrics_table(m) + [""]
    if history is not None and positions:
        _, cur = js.streaks(history)
        out += [f"Losing streak across the journal at the end of this period: **{cur}**", ""]
    if extra and extra.get("eq"):
        eq = extra["eq"]
        out += ["| EA day P/L % | equity vs day start % | floating % | margin level % |", "|---|---|---|---|",
                f"| {f(eq.get('day_pl_pct'), 3, True)} | {f(eq.get('eq_day_pct'), 3, True)} | "
                f"{f(eq.get('float_pct'), 3, True)} | {f(eq.get('margin_level'), 0)} |", ""]
    if extra and extra.get("mkt"):
        mk = extra["mkt"]
        out += [f"Market at last report: {md_escape(mk.get('sym', ''))} bid {f(mk.get('bid'))}, "
                f"move vs prev close {f(mk.get('move'), 2, True)} = {f(mk.get('move_atr'), 2, True)} x ATR14(D1) "
                f"(ATR {f(mk.get('atr'))})", ""]
    out += group_table("By method (EA comment)", js.group_metrics(positions, lambda p: p["method"]))
    out += group_table("By phase", js.group_metrics(positions, lambda p: p["phase"]))
    if len({p["magic"] for p in positions}) > 1:
        out += group_table("By magic", js.group_metrics(positions, lambda p: str(p["magic"])))
    if kind != "daily":
        out += heatmap_table(js.heatmap(positions))
    out += dd_table(js.drawdown_episodes(positions, cfg.get("rules", {}).get("dd_episode_min_pct", 1.0)))
    out += flags_list(js.rule_breaks(positions, cfg.get("rules", {}), events))
    if kind == "daily":
        out += trades_table(positions)
        if extra and extra.get("flags"):
            out += ["#### EA flags", ""]
            out += [f"- {hhmm(fl['t'])} `{fl['key']}` {md_escape(fl['msg'])}" for fl in sorted(extra["flags"].values(), key=lambda x: x["t"])]
            out += [""]
        if extra and extra.get("log"):
            out += ["#### Phase / analysis log", ""]
            out += [f"- {hhmm(item['t'])} {md_escape(item['m'])}" for item in sorted(extra["log"].values(), key=lambda x: x["t"])]
            out += [""]
    return out


# ---------------------------------------------------------------- aggregate (v2) sections
def agg_metrics_table(a: dict) -> list[str]:
    return [
        "| trades | W / L / BE | win% | PF | net R | avg R | net % | DD % | max L-streak | L-streak at end |",
        "|---|---|---|---|---|---|---|---|---|---|",
        f"| {a.get('n', 0)} | {a.get('wins', 0)} / {a.get('losses', 0)} / {a.get('be', 0)} | {f(a.get('win_pct'), 1)} | "
        f"{f(a.get('pf'))} | {f(a.get('net_r'), 2, True)} | {f(a.get('avg_r'), 3, True)} | {f(a.get('net_pct'), 3, True)} | "
        f"{f(a.get('dd_pct'), 2)} | {a.get('max_ls', 0)} | {a.get('cur_ls', 0)} |",
    ]


def agg_group_table(title: str, groups: dict) -> list[str]:
    if not groups:
        return []
    out = [f"#### {title}", "", "| key | n | win% | net R |", "|---|---|---|---|"]
    for k, g in sorted(groups.items(), key=lambda kv: (-kv[1].get("n", 0), kv[0])):
        out.append(f"| {md_escape(k)} | {g.get('n', 0)} | {f(g.get('win_pct'), 1)} | {f(g.get('net_r'), 2, True)} |")
    return out + [""]


def agg_grid_table(grid: dict) -> list[str]:
    if not grid:
        return []
    out = ["#### Weekday x 4-hour bucket (UTC entry): n / win% (win% hidden when n < 3)", "",
           "| day | " + " | ".join(agg.BUCKETS) + " |", "|---|" + "---|" * len(agg.BUCKETS)]
    for wd in agg.WEEKDAYS:
        row = grid.get(wd)
        if not row:
            continue
        cells = []
        for b in agg.BUCKETS:
            c = row.get(b)
            cells.append("" if not c else f"{c['n']} / {f(c.get('win_pct'), 0)}" if "win_pct" in c else str(c["n"]))
        out.append(f"| {wd} | " + " | ".join(cells) + " |")
    return out + [""]


def agg_section(acct: str, label: str, a: dict, rep: dict | None, flags: list[dict] | None = None) -> list[str]:
    out = [f"## Account `{acct}` ({label})", ""] + agg_metrics_table(a) + [""]
    rules = {k: v for k, v in (a.get("rule") or {}).items() if v}
    if rules:
        out += ["Rule breaks: " + ", ".join(f"**{k}** {v}" for k, v in sorted(rules.items())), ""]
    if a.get("n_hand"):   # bridge 3.2
        out += [f"EA positions closed by hand: {a['n_hand']} (included above at their real result)", ""]
    man = a.get("man") or {}
    if man.get("n"):      # bridge 3.2
        out += [f"Positions opened by hand (not EA, not in the statistics above): {man['n']}, "
                f"wins {man.get('wins', 0)}, net {f(man.get('net_pct'), 3, True)} %", ""]
    if a.get("mae_r") is not None or a.get("mfe_r") is not None:
        out += [f"Average MAE {f(a.get('mae_r'), 2)} R, average MFE {f(a.get('mfe_r'), 2)} R", ""]
    if rep:
        eq, mk = rep["data"].get("eq") or {}, rep["data"].get("mkt") or {}
        if eq:
            out += ["| EA day P/L % | equity vs day start % | floating % |", "|---|---|---|",
                    f"| {f(eq.get('day_pl_pct'), 3, True)} | {f(eq.get('eq_day_pct'), 3, True)} | {f(eq.get('float_pct'), 3, True)} |", ""]
        if mk.get("move_atr") is not None:
            out += [f"Market at the last report: {md_escape(mk.get('sym', ''))} daily move {f(mk['move_atr'], 2, True)} x ATR14(D1)", ""]
        if rep["data"].get("phase"):
            out += [f"EA phase at the last report: `{md_escape(rep['data']['phase'])}`", ""]
    out += agg_group_table("By method code", a.get("by_method") or {})
    out += agg_group_table("By phase", a.get("by_phase") or {})
    out += agg_group_table("By side", a.get("by_side") or {})                        # bridge 2.7
    out += agg_group_table("By session (UTC entry: ASIA 00-08, LON 08-12, NY 12-20, OFF 20-24)",
                           a.get("by_session") or {})                                # bridge 2.7
    out += agg_grid_table(a.get("grid") or {})
    if flags:
        out += ["#### EA flags", ""] + [f"- `{fl['key']}` {md_escape(fl.get('msg', ''))}" for fl in flags] + [""]
    return out


SCN_ROWS = (("a", "a continuation"), ("b", "b pullback, then resume"), ("c", "c reversal"))


def _ctx(rep: dict) -> dict:
    return ((rep.get("data") or {}).get("mkt") or {}).get("ctx") or {}


def _sd(v) -> str:
    return "-" if v is None else "BUY" if v > 0 else "SELL"


def ctx_section(rep: dict, day_reports: list[dict]) -> list[str]:
    """EA market context (bridge 2.4 mkt.ctx) of the last report of the day, plus the day's scenario log so
    forecasts can be graded later. Everything is relative (ATR units, %, codes): no prices."""
    ctx = _ctx(rep)
    if not ctx:
        return []
    out = [f"#### Market context (EA report {hhmm(rep['ts'])} UTC)", "",
           "Relative values only (no prices). Context and a risk filter, not a trading signal: the analog direction "
           "AUC is about 0.5.", ""]
    facts = []
    if ctx.get("phase"):
        facts.append(f"phase `{ctx['phase']}`")
    if "ref" in ctx:
        facts.append(f"reference side {_sd(ctx['ref'])}")
    if ctx.get("cr"):
        facts.append(f"crisis layer `{ctx['cr']}`")
    vol = ctx.get("vol") or {}
    if vol:
        facts.append(f"ATR(H1) {f(vol.get('atrp'))} % of price (tercile {vol.get('terc', '-')}, rank {vol.get('rk', '-')})")
    if facts:
        out += ["; ".join(facts) + ".", ""]
    if "cds" in ctx:   # EA161 v1.33 confluence direction score (x100); out of sample it has no reliable edge (AUC ~0.51)
        per = ctx.get("cds_tf") or {}
        tf_txt = ", ".join(f"{tf} {per[tf]:+d}" for tf in agg.CTX_CDS_TFS if tf in per)
        out += [f"CDS {ctx['cds']:+d} -> {ctx.get('side', '-')} (EA applies global.side `{ctx.get('gside', '-')}`)"
                + (f"; per TF {tf_txt}" if tf_txt else "") + ". Summary of the multi-TF criteria, not a signal.", ""]
    tfs = ctx.get("tf") or {}
    if tfs:
        side = {1: "above", -1: "below", 0: "in"}
        out += ["| TF | dir | RSI | ADX | %B x100 | vs EMA50 | vs EMA200 | Ichimoku cloud |", "|---|---|---|---|---|---|---|---|"]
        for tf in agg.CTX_TFS:
            r = tfs.get(tf)
            if r:
                out.append(f"| {tf} | {r.get('dir', '-')} | {r.get('rsi', '-')} | {r.get('adx', '-')} | {r.get('pb', '-')} | "
                           f"{side.get(r.get('e50'), '-')} | {side.get(r.get('e200'), '-')} | {side.get(r.get('ichi'), '-')} |")
        out.append("")
    line = []
    cand = [f"{k.upper()} `{ctx[k]}`" for k in ("w1", "d1", "h4") if ctx.get(k)]
    if cand:
        line.append("last closed candles " + ", ".join(cand))
    line.append("patterns " + (", ".join(f"`{c}`" for c in ctx.get("rev") or []) or "none"))
    if ctx.get("sr_up_atr") is not None or ctx.get("sr_dn_atr") is not None:
        line.append(f"nearest S/R up {f(ctx.get('sr_up_atr'))} / down {f(ctx.get('sr_dn_atr'))} ATR(H1)")
    mv = ctx.get("mv") or {}
    if mv:
        line.append(f"move over 4 h {f(mv.get('h4'), 2, True)}, over 24 h {f(mv.get('h24'), 2, True)} ATR(H1)")
    out += ["; ".join(line) + ".", ""]
    an = ctx.get("an") or {}
    if an or ctx.get("dir_auc") is not None:
        out += [f"Analogs: P(long target first) {f(an.get('pl'))}, P(short first) {f(an.get('ps'))} over {an.get('n', '-')} "
                f"resolved; direction AUC over 30 days {f(ctx.get('dir_auc'), 3)}.", ""]
    scn = ctx.get("scn") or {}
    if scn:
        out += [f"Scenario forecast ({scn.get('n', '-')} analogs, {scn.get('h', '-')} h; signed distances from the price at the "
                f"report in ATR(H1)):", "",
                "| scenario | p % | pullback | target | extreme |", "|---|---|---|---|---|"]
        for k, name in SCN_ROWS:
            s = scn.get(k)
            if s:
                out.append(f"| {name} | {s.get('p', '-')} | {f(s.get('pb_atr'), 2, True)} | {f(s.get('to_atr'), 2, True)} | "
                           f"{f(s.get('ext_atr'), 2, True)} |")
        if scn.get("none") is not None:
            out.append(f"| none of these | {scn['none']} | - | - | - |")
        out.append("")
    log = {}
    for r in day_reports:
        if _ctx(r).get("scn"):
            log[r["ts"]] = r
    if len(log) > 1:
        out += ["Scenario log of the day (grade each row with the `mv` 24 h move of a report 24 h later):", "",
                "| UTC | phase | ref | a p / target | b p / pullback / target | c p / target / extreme | none | 24 h move so far |",
                "|---|---|---|---|---|---|---|---|"]
        for ts in sorted(log)[-30:]:
            c = _ctx(log[ts]); s = c["scn"]; a, b, cc = s.get("a") or {}, s.get("b") or {}, s.get("c") or {}
            out.append(f"| {hhmm(ts)} | {c.get('phase', '-')} | {_sd(c.get('ref'))} | {a.get('p', '-')} / {f(a.get('to_atr'), 2, True)} | "
                       f"{b.get('p', '-')} / {f(b.get('pb_atr'), 2, True)} / {f(b.get('to_atr'), 2, True)} | "
                       f"{cc.get('p', '-')} / {f(cc.get('to_atr'), 2, True)} / {f(cc.get('ext_atr'), 2, True)} | "
                       f"{s.get('none', '-')} | {f((c.get('mv') or {}).get('h24'), 2, True)} |")
        out.append("")
    return out


SHADOW_PERIOD_NAME = {"day": "today", "week": "rolling 7 days", "mtd": "month to date"}


def _wpct(w: int, l: int):
    return round(100.0 * w / (w + l), 1) if w + l else None


def shadow_section(rep: dict, pkey: str, real: dict) -> list[str]:
    """Blocked signals (bridge 2.5 data.shadow): per block reason, how the signals the EA did NOT take would have done as virtual 1R
    trades (same SL, TP as the order would have had, 24 h time-out), next to the real trades of the same period."""
    sh = (rep.get("data") or {}).get("shadow") or {}
    if not sh:
        return []
    rows = (sh.get("periods") or {}).get(pkey) or {}
    out = [f"#### Blocked signals (shadow), {SHADOW_PERIOD_NAME.get(pkey, pkey)}", "",
           "Signals the EA blocked, traded virtually with the same SL and TP (first touch on closed M1 bars, 24 h time-out at its R). "
           "Attributed to the day the virtual trade closed. A shadow win% above the real win% means the block cost trades; below means it helped.", ""]
    rw, rl = real.get("wins", 0) or 0, real.get("losses", 0) or 0
    real_wp = _wpct(rw, rl)
    real_avg = round(real["net_r"] / real["n"], 3) if real.get("n") and real.get("net_r") is not None else None
    v = rows.get("VIRT")
    virt = []
    if v:   # EA v5u-zs62: virtual modules (never sent to the broker), not blocked signals: outside the blocked totals
        virt = ["Virtual modules (VIRT: trades of modules that only run virtually, outside the blocked totals; "
                "R = move / initial stop, trailed exits):", "",
                "| reason | n | W / L | win% | net R | avg R |", "|---|---|---|---|---|---|",
                f"| VIRT | {v['n']} | {v.get('wins', 0)} / {v.get('losses', 0)} | {f(_wpct(v.get('wins', 0), v.get('losses', 0)), 1)} | "
                f"{f(v.get('net_r'), 2, True)} | {f(v['net_r'] / v['n'], 3, True)} |", ""]
    if not any(rows.get(rs) for rs in agg.SHADOW_BLOCK_REASONS):
        out += [f"No blocked signal resolved in this period ({sh.get('open', 0)} virtual trades still open).", ""]
        return out + virt
    out += ["| reason | blocked n | W / L | time-outs | shadow win% | net R | avg R | vs real win% (pp) |", "|---|---|---|---|---|---|---|---|"]
    tot = {"n": 0, "wins": 0, "losses": 0, "to": 0, "net_r": 0.0}
    for rs in agg.SHADOW_BLOCK_REASONS:
        r = rows.get(rs)
        if not r:
            continue
        for k in tot:
            tot[k] += r.get(k, 0) or 0
        wp = _wpct(r.get("wins", 0), r.get("losses", 0))
        diff = round(wp - real_wp, 1) if wp is not None and real_wp is not None else None
        out.append(f"| {rs} | {r['n']} | {r.get('wins', 0)} / {r.get('losses', 0)} | {r.get('to', 0)} | {f(wp, 1)} | "
                   f"{f(r.get('net_r'), 2, True)} | {f(r['net_r'] / r['n'], 3, True)} | {f(diff, 1, True)} |")
    wp = _wpct(tot["wins"], tot["losses"])
    diff = round(wp - real_wp, 1) if wp is not None and real_wp is not None else None
    out.append(f"| all blocked | {tot['n']} | {tot['wins']} / {tot['losses']} | {tot['to']} | {f(wp, 1)} | "
               f"{f(tot['net_r'], 2, True)} | {f(tot['net_r'] / tot['n'], 3, True)} | {f(diff, 1, True)} |")
    out.append(f"| real trades | {real.get('n', 0)} | {rw} / {rl} | - | {f(real_wp, 1)} | {f(real.get('net_r'), 2, True)} | "
               f"{f(real_avg, 3, True)} | - |")
    out += ["", f"Virtual trades still open: {sh.get('open', 0)}.", ""] + virt
    for title, key in (("By method code x reason (rolling 30 days, top 10 by n)", "by_method"),
                       ("By phase x reason (rolling 30 days, top 10 by n)", "by_phase"),
                       ("By session x reason (rolling 30 days, top 10 by n)", "by_session")):
        cells = sh.get(key) or {}
        if not cells:
            continue
        out += [f"##### {title}", "", "| cell | n | shadow win% (wins / n) | net R |", "|---|---|---|---|"]
        for k, c in sorted(cells.items(), key=lambda kv: (-kv[1]["n"], kv[0]))[:10]:
            out.append(f"| {md_escape(k)} | {c['n']} | {f(100.0 * c.get('wins', 0) / c['n'], 1)} | {f(c.get('net_r'), 2, True)} |")
        out.append("")
    return out


def agg_reports(root: Path, first: dt.date, last: dt.date) -> list[dict]:
    return [r for r in rl.load_reports(root, first, last) if r.get("kind") == "ea_agg"]


def last_by_acct(reports: list[dict], pred) -> dict[str, dict]:
    out: dict[str, dict] = {}
    for r in reports:   # load_reports sorts by ts
        if pred(dt.date.fromisoformat(r["data"]["day"])):
            out[r["acct"]] = r
    return out


def render_page(title: str, kind: str, per_acct: dict[str, list[dict]], cfg: dict, events: list[dict],
                extras: dict[str, dict] | None = None, history: dict[str, list[dict]] | None = None,
                agg_parts: dict[str, list[str]] | None = None) -> str:
    accts = sorted(set(per_acct) | set(extras or {}) | set(agg_parts or {}))
    lines = [f"# {title}", "",
             "Aggregated statistics only. Money is shown as % of balance; R uses the stop-loss at entry; "
             "methods appear as codes. Times are UTC.", ""]
    if not accts:
        lines += ["No trades or reports for this period.", ""]
    for acct in accts:
        if agg_parts and acct in agg_parts:
            lines += agg_parts[acct]
        if acct in per_acct or acct in (extras or {}):
            lines += account_section(acct, per_acct.get(acct, []), cfg, events, kind,
                                     (extras or {}).get(acct), (history or {}).get(acct))
    return "\n".join(lines).rstrip() + "\n"


def write_if_changed(path: Path, text: str) -> bool:
    """Plaintext or .zv per config/settings.json > vault; no change on disk when the content is the same."""
    return vault.write_text(path, text)


def iso_week(d: dt.date) -> str:
    y, w, _ = d.isocalendar()
    return f"{y}-W{w:02d}"


def summarize(root: Path, dates: list[dt.date], cfg: dict | None = None) -> list[Path]:
    cfg = cfg or load_config(root)
    rcfg = cfg.get("reports", {})
    events = calendar_events.load_events(root / cfg.get("calendar", {}).get("file", "data/calendar/events_us.csv"))
    allpos = closed_positions(root)
    written: list[Path] = []

    for day in sorted(set(dates)):
        per = {a: [p for p in ps if js.close_date(p) == day] for a, ps in allpos.items()}
        per = {a: ps for a, ps in per.items() if ps}
        hist = {a: [p for p in ps if js.close_date(p) <= day] for a, ps in allpos.items()}
        extras = day_extras(root, day, rcfg)
        reps = agg_reports(root, day - dt.timedelta(days=1), day + dt.timedelta(days=2))
        parts = {}
        for acct, r in last_by_acct(reps, lambda d: d == day).items():
            flags = {fl["key"]: fl for x in reps if x["acct"] == acct and x["data"]["day"] == day.isoformat()
                     for fl in x["data"].get("flags", [])}
            parts[acct] = agg_section(acct, f"day {day.isoformat()}", r["data"]["periods"].get("day", {"n": 0}), r,
                                      [flags[k] for k in sorted(flags)])
            parts[acct] += shadow_section(r, "day", r["data"]["periods"].get("day", {"n": 0}))
            parts[acct] += ctx_section(r, [x for x in reps if x["acct"] == acct and x["data"]["day"] == day.isoformat()])
        text = render_page(f"Zumi daily report {day.isoformat()} (UTC)", "daily", per, cfg, events, extras, hist, parts)
        path = root / "reports" / "daily" / f"{day.isoformat()}.md"
        if write_if_changed(path, text):
            written.append(path)

    for wk in sorted({iso_week(d) for d in dates}):
        per = {a: [p for p in ps if iso_week(js.close_date(p)) == wk] for a, ps in allpos.items()}
        per = {a: ps for a, ps in per.items() if ps}
        monday = dt.date.fromisocalendar(int(wk[:4]), int(wk[6:]), 1)
        reps = agg_reports(root, monday, monday + dt.timedelta(days=6))
        parts = {}
        for acct, r in last_by_acct(reps, lambda d: iso_week(d) == wk).items():
            week = r["data"]["periods"].get("week")
            if week is None:   # fall back to merging the daily aggregates of the week
                days = last_by_acct_all(reps, acct, lambda d: iso_week(d) == wk)
                week = agg.merge_aggs([x["data"]["periods"].get("day", {"n": 0}) for x in days])
            parts[acct] = agg_section(acct, f"rolling 7 days ending {r['data']['day']}", week, r)
            parts[acct] += shadow_section(r, "week", week)
        text = render_page(f"Zumi weekly report {wk} (UTC)", "weekly", per, cfg, events, agg_parts=parts)
        path = root / "reports" / "weekly" / f"{wk}.md"
        if write_if_changed(path, text):
            written.append(path)

    for mo in sorted({d.strftime("%Y-%m") for d in dates}):
        per = {a: [p for p in ps if js.close_date(p).strftime("%Y-%m") == mo] for a, ps in allpos.items()}
        per = {a: ps for a, ps in per.items() if ps}
        first = dt.date(int(mo[:4]), int(mo[5:]), 1)
        reps = agg_reports(root, first, (first + dt.timedelta(days=32)).replace(day=1) + dt.timedelta(days=1))
        parts = {}
        for acct, r in last_by_acct(reps, lambda d: d.strftime("%Y-%m") == mo).items():
            parts[acct] = agg_section(acct, f"month to date {r['data']['day']}", r["data"]["periods"].get("mtd", {"n": 0}), r)
            parts[acct] += shadow_section(r, "mtd", r["data"]["periods"].get("mtd", {"n": 0}))
        text = render_page(f"Zumi monthly report {mo} (UTC)", "monthly", per, cfg, events, agg_parts=parts)
        path = root / "reports" / "monthly" / f"{mo}.md"
        if write_if_changed(path, text):
            written.append(path)

    if write_dashboard_data(root, allpos, cfg, all_agg_reports(root)):
        written.append(root / "docs" / "dashboard" / "data.json")
    return written


def _clean_num(v):
    return None if isinstance(v, float) and (math.isinf(v) or math.isnan(v)) else v


def last_by_acct_all(reports: list[dict], acct: str, pred) -> list[dict]:
    """Last report of each day for one account (chronological), restricted by ``pred`` on the day."""
    per_day: dict[str, dict] = {}
    for r in reports:
        if r["acct"] == acct and pred(dt.date.fromisoformat(r["data"]["day"])):
            per_day[r["data"]["day"]] = r
    return [per_day[d] for d in sorted(per_day)]


def all_agg_reports(root: Path) -> list[dict]:
    out = []
    for p in vault.glob(root / "reports", "[0-9][0-9][0-9][0-9]/[0-9][0-9]/[0-9][0-9]/*.json"):
        try:
            r = json.loads(vault.read_text(p, root))
        except (OSError, json.JSONDecodeError):
            continue
        if r.get("kind") == "ea_agg":
            out.append(r)
    out.sort(key=lambda r: r.get("ts", 0))
    return out


def _brief(a: dict) -> dict:
    keys = ("n", "wins", "losses", "be", "win_pct", "net_r", "avg_r", "pf", "net_pct", "dd_pct", "max_ls", "cur_ls")
    return {k: _clean_num(a.get(k)) for k in keys}


def dashboard_agg(reports: list[dict]) -> dict:
    out: dict = {}
    for acct in sorted({r["acct"] for r in reports}):
        days = last_by_acct_all(reports, acct, lambda d: True)
        if not days:
            continue
        months: dict[str, dict] = {}
        for r in days:
            if "mtd" in r["data"]["periods"]:
                months[r["data"]["day"][:7]] = r["data"]["periods"]["mtd"]
        last = days[-1]["data"]["periods"]
        mtd = last.get("mtd") or {}
        out[acct] = {
            "as_of": days[-1]["data"]["day"],
            "daily": {r["data"]["day"]: _brief(r["data"]["periods"].get("day", {"n": 0})) for r in days[-120:]},
            "week": _brief(last.get("week") or {}),
            "mtd": _brief(mtd),
            "months": {m: _brief(a) for m, a in sorted(months.items())},
            "all": _brief(agg.merge_aggs([months[m] for m in sorted(months)])),
            "by_method": mtd.get("by_method") or {},
            "by_phase": mtd.get("by_phase") or {},
            "grid": mtd.get("grid") or {},
            "rule": mtd.get("rule") or {},
        }
    return out


def write_dashboard_data(root: Path, allpos: dict[str, list[dict]], cfg: dict, agg_reps: list[dict] | None = None) -> bool:
    """Static dashboard data (percent and R only, account hashes only, no individual trades
    unless the repository runs in private detail mode)."""
    limit = int(cfg.get("reports", {}).get("dashboard_max_positions", 2000))
    accounts = {}
    for acct, ps in allpos.items():
        ps = ps[-limit:]
        daily: dict[str, dict] = {}
        for p in ps:
            d = js.close_date(p).isoformat()
            x = daily.setdefault(d, {"n": 0, "pl_pct": 0.0, "r": 0.0})
            x["n"] += 1
            x["pl_pct"] = round(x["pl_pct"] + (p.get("pl_pct") or 0.0), 4)
            x["r"] = round(x["r"] + (p.get("r") or 0.0), 3)
        accounts[acct] = {
            "metrics": {k: _clean_num(v) for k, v in js.metrics(ps).items()},
            "by_method": {k: {kk: _clean_num(vv) for kk, vv in m.items()} for k, m in js.group_metrics(ps, lambda p: p["method"]).items()},
            "by_phase": {k: {kk: _clean_num(vv) for kk, vv in m.items()} for k, m in js.group_metrics(ps, lambda p: p["phase"]).items()},
            "daily": daily,
            "positions": [{"t": p["t_out"], "r": p["r"], "pl": p["pl_pct"], "m": p["method"], "ph": p["phase"],
                           "s": p["side"]} for p in ps],
        }
    text = dumps_pretty({"schema": "zumi.dashboard", "v": 2, "accounts": accounts,
                         "aggregates": dashboard_agg(agg_reps or [])})
    return write_if_changed(root / "docs" / "dashboard" / "data.json", text)


def all_dates(root: Path) -> list[dt.date]:
    dates = set()
    for ps in closed_positions(root).values():
        dates.update(js.close_date(p) for p in ps)
    dates.update(dt.date.fromisoformat(r["data"]["day"]) for r in all_agg_reports(root))
    return sorted(dates)


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="Render daily/weekly/monthly journal pages")
    ap.add_argument("--root")
    ap.add_argument("--dates", nargs="*", default=[])
    ap.add_argument("--dates-file")
    ap.add_argument("--recent", type=int, default=0)
    ap.add_argument("--all", action="store_true")
    args = ap.parse_args(argv)
    root = repo_root(args.root)
    dates = [dt.date.fromisoformat(d) for d in args.dates]
    if args.dates_file and Path(args.dates_file).exists():
        dates += [dt.date.fromisoformat(x) for x in Path(args.dates_file).read_text().split() if x.strip()]
    today = utc_now().date()
    dates += [today - dt.timedelta(days=i) for i in range(args.recent)]
    if args.all:
        dates += all_dates(root)
    if not dates:
        dates = [today]
    for p in summarize(root, dates):
        print(f"wrote {p.relative_to(root)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
