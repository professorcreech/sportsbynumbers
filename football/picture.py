"""NFL playoff picture: seeds if the playoffs started today, plus simulated odds for the rest of the season.

Format: 7 teams per conference. The four division winners are seeds 1-4 (by record), the three best remaining records
are the wild cards, 5-7. Seed 1 has a bye. Wild-card round 2v7, 3v6, 4v5, then the lowest surviving seed visits seed 1,
the other two play, the conference final, and a neutral-site Super Bowl. Higher seeds host everything but the Super Bowl.

"Today" standings apply the NFL tiebreakers in this order: head-to-head, division record (for division ties), conference
record, strength of victory, strength of schedule, then point differential (standing in for the net-points tiebreakers).
Common-games and the coin-toss steps are left out. Simulations use a lighter version (division record, conference record,
point differential) because they run 10,000 seasons; that can differ from the official order in rare multi-team ties.
"""
from __future__ import annotations

import numpy as np
import pandas as pd
from scipy.stats import norm

DIVS = {
    "AFC East": ["BUF", "MIA", "NE", "NYJ"], "AFC North": ["BAL", "CIN", "CLE", "PIT"],
    "AFC South": ["HOU", "IND", "JAX", "TEN"], "AFC West": ["DEN", "KC", "LAC", "LV"],
    "NFC East": ["DAL", "NYG", "PHI", "WSH"], "NFC North": ["CHI", "DET", "GB", "MIN"],
    "NFC South": ["ATL", "CAR", "NO", "TB"], "NFC West": ["ARI", "LAR", "SEA", "SF"],
}
STRENGTH_SD = 3.0
N_SIMS = 10000


def _records(ids, played, div, conf):
    """Wins (a tie is half a win), games, conference and division results, point differential, opponents."""
    r = {t: {"w": 0.0, "g": 0, "cw": 0.0, "cg": 0, "dw": 0.0, "dg": 0, "pd": 0.0, "l": 0, "t": 0, "beat": [], "opp": [], "h2h": {}} for t in ids}
    for g in played.itertuples():
        h, a = str(g.home_id), str(g.away_id)
        if h not in r or a not in r:
            continue
        hw = 1.0 if g.home_pts > g.away_pts else 0.5 if g.home_pts == g.away_pts else 0.0
        for me, you, w, m in ((h, a, hw, g.home_pts - g.away_pts), (a, h, 1 - hw, g.away_pts - g.home_pts)):
            x = r[me]
            x["w"] += w; x["g"] += 1; x["pd"] += m; x["opp"].append(you)
            x["l"] += w == 0; x["t"] += w == 0.5
            if w == 1:
                x["beat"].append(you)
            x["h2h"].setdefault(you, []).append(w)
            if conf[me] == conf[you]:
                x["cw"] += w; x["cg"] += 1
            if div[me] == div[you]:
                x["dw"] += w; x["dg"] += 1
    return r


def _pct(w, g):
    return w / g if g else 0.5


def order_today(group, rec, div, scope):
    """Sort one group of teams by the tiebreak chain. scope 'div' uses division record, 'wc' skips it."""
    def sov(t):
        o = rec[t]["beat"]
        return float(np.mean([_pct(rec[u]["w"], rec[u]["g"]) for u in o])) if o else 0.0

    def sos(t):
        o = rec[t]["opp"]
        return float(np.mean([_pct(rec[u]["w"], rec[u]["g"]) for u in o])) if o else 0.0

    by = {}
    for t in group:
        by.setdefault(round(_pct(rec[t]["w"], rec[t]["g"]), 6), []).append(t)
    out = []
    for p in sorted(by, reverse=True):
        tied = by[p]
        if len(tied) == 1:
            out += tied
            continue

        def h2h(t):
            w = g = 0
            for u in tied:
                if u != t and u in rec[t]["h2h"]:
                    w += sum(rec[t]["h2h"][u]); g += len(rec[t]["h2h"][u])
            return _pct(w, g)
        same_div = len({div[t] for t in tied}) == 1
        key = lambda t: (h2h(t), _pct(rec[t]["dw"], rec[t]["dg"]) if (scope == "div" or same_div) else 0,
                         _pct(rec[t]["cw"], rec[t]["cg"]), sov(t), sos(t), rec[t]["pd"])
        out += sorted(tied, key=key, reverse=True)
    return out


def seeds_today(ids, rec, div, conf, conf_name):
    """Seeds 1-7 for one conference, plus everyone else in order."""
    mine = [t for t in ids if conf[t] == conf_name]
    winners = []
    for d in sorted({div[t] for t in mine}):
        winners.append(order_today([t for t in mine if div[t] == d], rec, div, "div")[0])
    seeds = order_today(winners, rec, div, "wc")
    rest = order_today([t for t in mine if t not in winners], rec, div, "wc")
    return seeds + rest, set(winners)


def simulate(model, tm: pd.DataFrame, played: pd.DataFrame, remaining: pd.DataFrame, post_results: dict | None = None,
             n_sims: int = N_SIMS, seed: int = 21) -> dict:
    abbr = dict(zip(tm.team_id.astype(str), tm.abbr))
    ids = [t for t in tm.team_id.astype(str)]
    divname = {}
    for d, ab in DIVS.items():
        for t in ids:
            if abbr[t] in ab:
                divname[t] = d
    ids = [t for t in ids if t in divname]
    conf = {t: divname[t].split()[0] for t in ids}
    pos = {t: i for i, t in enumerate(ids)}
    n = len(ids)
    rec = _records(ids, played, divname, conf)
    today, winners_now = {}, {}
    for c in ("AFC", "NFC"):
        today[c], winners_now[c] = seeds_today(ids, rec, divname, conf, c)

    idx = model["idx"]
    net = np.array([model["O"][idx[t]] - model["D"][idx[t]] if t in idx else -5.0 for t in ids])
    O = {t: model["O"][idx[t]] for t in ids if t in idx}
    D = {t: model["D"][idx[t]] for t in ids if t in idx}
    hfa, sd = model["hfa"], model["sd"]
    rng = np.random.default_rng(seed)
    shift = rng.normal(0, STRENGTH_SD, (n_sims, n))

    W = np.tile([rec[t]["w"] for t in ids], (n_sims, 1)).astype(float)
    CW = np.tile([rec[t]["cw"] for t in ids], (n_sims, 1)).astype(float)
    DW = np.tile([rec[t]["dw"] for t in ids], (n_sims, 1)).astype(float)
    PD = np.tile([rec[t]["pd"] for t in ids], (n_sims, 1)).astype(float)
    left = 0
    reg = remaining[pd.to_numeric(remaining.season_type, errors="coerce") == 2] if "season_type" in remaining else remaining
    for g in reg.itertuples():
        h, a = str(g.home_id), str(g.away_id)
        if h not in pos or a not in pos:
            continue
        left += 1
        i, j = pos[h], pos[a]
        em = (O.get(h, 0) + D.get(a, 0)) - (O.get(a, 0) + D.get(h, 0)) + (0 if g.neutral else hfa)
        m = em + shift[:, i] - shift[:, j] + rng.normal(0, sd, n_sims)
        hw = (m > 0).astype(float)
        W[:, i] += hw; W[:, j] += 1 - hw
        PD[:, i] += m; PD[:, j] -= m
        if conf[h] == conf[a]:
            CW[:, i] += hw; CW[:, j] += 1 - hw
        if divname[h] == divname[a]:
            DW[:, i] += hw; DW[:, j] += 1 - hw
    noise = rng.random((n_sims, n)) * 1e-12
    key_div = W + 1e-3 * DW + 1e-5 * CW + 1e-9 * PD + noise
    key_wc = W + 1e-3 * CW + 1e-8 * PD + noise

    seed_of = np.zeros((n_sims, n), dtype=int)           # 0 = out
    team_by_seed = {c: np.zeros((n_sims, 8), dtype=int) for c in ("AFC", "NFC")}
    div_win = np.zeros((n_sims, n), dtype=bool)
    sims = np.arange(n_sims)
    for c in ("AFC", "NFC"):
        cidx = [pos[t] for t in ids if conf[t] == c]
        wins = []
        for d, ab in DIVS.items():
            if not d.startswith(c):
                continue
            didx = [pos[t] for t in ids if divname[t] == d]
            k = key_div[:, didx]
            wins.append(np.array(didx)[k.argmax(1)])
        wins = np.stack(wins, 1)                                 # (sims, 4) team positions
        for col in range(4):
            div_win[sims, wins[:, col]] = True
        wk = np.take_along_axis(key_wc, wins, 1)
        order = np.argsort(-wk, 1)
        champs = np.take_along_axis(wins, order, 1)             # seeds 1-4
        k2 = key_wc[:, cidx].copy()
        cpos = np.array(cidx)
        for col in range(4):
            k2[np.arange(n_sims)[:, None], np.searchsorted(cpos, champs[:, col])[:, None]] = -1e9
        top3 = cpos[np.argsort(-k2, 1)[:, :3]]                  # seeds 5-7
        by = np.concatenate([champs, top3], 1)
        for s in range(7):
            seed_of[sims, by[:, s]] = s + 1
            team_by_seed[c][:, s + 1] = by[:, s]

    # ---- play the bracket
    st = net + shift
    known = [(pos[x], pos[y], pos[w]) for pair, w in (post_results or {}).items() for x, y in [sorted(pair)]
             if x in pos and y in pos and w in pos]

    def game(a, b, home_a):
        p = norm.cdf((st[sims, a] - st[sims, b] + (hfa if home_a else 0)) / sd)
        aw = rng.random(n_sims) < p
        for x, y, w in known:
            mask = ((a == x) & (b == y)) | ((a == y) & (b == x))
            aw = np.where(mask, a == w, aw)
        return aw

    champs = {}
    reach = np.zeros((n_sims, n, 4), dtype=bool)               # reached: divisional round, conference final, Super Bowl; won it
    for c in ("AFC", "NFC"):
        T = team_by_seed[c]
        sn = {}
        wc = []
        for hi, lo in ((2, 7), (3, 6), (4, 5)):
            a, b = T[:, hi], T[:, lo]
            aw = game(a, b, True)
            wc.append(np.where(aw, hi, lo))
        wc = np.stack(wc, 1)
        reach[sims, T[:, 1], 0] = True
        for col in range(3):
            reach[sims, T[sims, wc[:, col]], 0] = True
        lowest, highest = wc.max(1), wc.min(1)
        middle = wc.sum(1) - lowest - highest
        pick = lambda s: T[sims, s]
        a1, b1 = T[:, 1], pick(lowest)
        aw = game(a1, b1, True)
        d1 = np.where(aw, 1, lowest)
        hs, ms = highest, middle
        aw2 = game(pick(hs), pick(ms), True)
        d2 = np.where(aw2, hs, ms)
        for sdv in (d1, d2):
            reach[sims, pick(sdv), 1] = True
        fa, fb = np.minimum(d1, d2), np.maximum(d1, d2)
        faw = game(pick(fa), pick(fb), True)
        cf = np.where(faw, fa, fb)
        reach[sims, pick(cf), 2] = True
        champs[c] = pick(cf)
    sbw = game(champs["AFC"], champs["NFC"], False)
    champ = np.where(sbw, champs["AFC"], champs["NFC"])
    reach[sims, champ, 3] = True

    teams = {}
    for t in ids:
        i = pos[t]
        s = seed_of[:, i]
        p_play = float((s > 0).mean())
        teams[t] = {"conf": conf[t], "div": divname[t], "w": int(rec[t]["w"] - 0.5 * rec[t]["t"]), "l": int(rec[t]["l"]), "t": int(rec[t]["t"]), "g": rec[t]["g"],
                    "proj_w": round(float(W[:, i].mean()), 1), "playoff": round(p_play, 4),
                    "div_win": round(float(div_win[:, i].mean()), 4), "bye": round(float((s == 1).mean()), 4),
                    "seeds": [round(float((s == k).mean()), 4) for k in range(1, 8)],
                    "rd2": round(float(reach[:, i, 0].mean()), 4), "cf": round(float(reach[:, i, 1].mean()), 4),
                    "sb": round(float(reach[:, i, 2].mean()), 4), "title": round(float(reach[:, i, 3].mean()), 4)}
    return {"today": today, "winners": {c: sorted(v) for c, v in winners_now.items()}, "teams": teams, "left": left, "rec": rec}
