"""NBA playoff picture: seeds if the playoffs started today, plus simulated odds for the rest of the season.

Format: top six in each conference make the playoffs outright (seeds 1-6); seeds 7-10 play in. The 7 and 8 seeds play a
single game for the 7th seed; the 9 and 10 seeds play for the right to face the loser for the 8th seed. Then 1v8, 2v7, 3v6,
4v5 best-of-sevens (2-2-1-1-1, the higher seed hosts), conference semifinals, conference finals and the Finals (the team
with the better record hosts). Division titles no longer guarantee a seed.

"Today" standings break ties by head-to-head, division winner, conference record, then point differential (standing in
for the longer official list). Simulations use conference record and point differential.
"""
from __future__ import annotations

import numpy as np
import pandas as pd
from scipy.stats import norm

from . import teams as T

DIVS = {
    "Atlantic": ["BOS", "BKN", "NY", "PHI", "TOR"], "Central": ["CHI", "CLE", "DET", "IND", "MIL"],
    "Southeast": ["ATL", "CHA", "MIA", "ORL", "WSH"], "Northwest": ["DEN", "MIN", "OKC", "POR", "UTAH"],
    "Pacific": ["GS", "LAC", "LAL", "PHX", "SAC"], "Southwest": ["DAL", "HOU", "MEM", "NO", "SA"],
}
EAST = {"Atlantic", "Central", "Southeast"}
STRENGTH_SD = 2.0
N_SIMS = 10000
HOME = [1, 1, 0, 0, 1, 0, 1]     # games 1-7: does the higher seed host?


def _records(ids, played, div, conf):
    r = {t: {"w": 0, "l": 0, "cw": 0, "cg": 0, "pd": 0.0, "h2h": {}} for t in ids}
    for g in played.itertuples():
        h, a = str(g.home_id), str(g.away_id)
        if h not in r or a not in r or pd.isna(g.home_pts):
            continue
        hw = g.home_pts > g.away_pts
        for me, you, w, m in ((h, a, hw, g.home_pts - g.away_pts), (a, h, not hw, g.away_pts - g.home_pts)):
            x = r[me]
            x["w"] += int(w); x["l"] += int(not w); x["pd"] += m
            x["h2h"].setdefault(you, []).append(int(w))
            if conf[me] == conf[you]:
                x["cw"] += int(w); x["cg"] += 1
    return r


def _pct(w, g):
    return w / g if g else 0.5


def order_today(group, rec, div_leader):
    by = {}
    for t in group:
        by.setdefault(round(_pct(rec[t]["w"], rec[t]["w"] + rec[t]["l"]), 6), []).append(t)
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
        out += sorted(tied, key=lambda t: (h2h(t), t in div_leader, _pct(rec[t]["cw"], rec[t]["cg"]), rec[t]["pd"]), reverse=True)
    return out


def _series(rng, n, p_home, p_away):
    """Best-of-seven win for the higher seed. p_home / p_away: its single-game win chance at home / on the road (arrays)."""
    wins = np.zeros(n)
    for hosts in HOME:
        wins += rng.random(n) < (p_home if hosts else p_away)
    return wins >= 4


def simulate(model, tm: pd.DataFrame, played: pd.DataFrame, remaining: pd.DataFrame, n_sims: int = N_SIMS, seed: int = 31) -> dict:
    abbr = dict(zip(tm.team_id.astype(str), tm.abbr))
    divname = {}
    for d, ab in DIVS.items():
        for t, a in abbr.items():
            if a in ab:
                divname[t] = d
    ids = [t for t in tm.team_id.astype(str) if t in divname]
    conf = {t: "East" if divname[t] in EAST else "West" for t in ids}
    pos = {t: i for i, t in enumerate(ids)}
    n = len(ids)
    rec = _records(ids, played, divname, conf)
    idx = model["idx"]
    gi = np.array([idx[t] for t in ids])
    O, D, Tm = np.asarray(model["O"]), np.asarray(model["D"]), np.asarray(model["T"])
    mu, tau, hca, sd = model["mu"], model["tau"], model["hca"], model["sd"]
    rng = np.random.default_rng(seed)
    shift = rng.normal(0, STRENGTH_SD, (n_sims, n))

    def exp_margin(hi, ai, home_flag):
        return T.predict_margin_raw(hi, ai, home_flag, O, D, Tm, mu, tau, hca)

    W = np.tile([rec[t]["w"] for t in ids], (n_sims, 1)).astype(float)
    CW = np.tile([rec[t]["cw"] for t in ids], (n_sims, 1)).astype(float)
    PD = np.tile([rec[t]["pd"] for t in ids], (n_sims, 1)).astype(float)
    left = 0
    reg = remaining
    if "season_type" in reg:
        reg = reg[pd.to_numeric(reg.season_type, errors="coerce").fillna(2) == 2]
    for g in reg.itertuples():
        h, a = str(g.home_id), str(g.away_id)
        if h not in pos or a not in pos:
            continue
        left += 1
        i, j = pos[h], pos[a]
        em = exp_margin(gi[i], gi[j], 0.0 if getattr(g, "neutral", False) else 1.0)
        m = em + shift[:, i] - shift[:, j] + rng.normal(0, sd, n_sims)
        hw = (m > 0).astype(float)
        W[:, i] += hw; W[:, j] += 1 - hw
        PD[:, i] += m; PD[:, j] -= m
        if conf[h] == conf[a]:
            CW[:, i] += hw; CW[:, j] += 1 - hw
    key = W + 1e-4 * CW + 1e-8 * PD + rng.random((n_sims, n)) * 1e-12
    sims = np.arange(n_sims)

    def game_p(a, b, host_a):
        """Single-game win chance for team a (arrays of positions), with a at home if host_a else on the road."""
        m = exp_margin(gi[a], gi[b], 1.0) if host_a else -exp_margin(gi[b], gi[a], 1.0)
        return norm.cdf((m + shift[sims, a] - shift[sims, b]) / sd)

    seed_of = np.zeros((n_sims, n), dtype=int)
    by_seed = {}
    for c in ("East", "West"):
        cpos = np.array([pos[t] for t in ids if conf[t] == c])
        order = cpos[np.argsort(-key[:, cpos], 1)]            # (sims, 15) team positions, best first
        for s in range(10):
            seed_of[sims, order[:, s]] = s + 1
        by_seed[c] = order

    reach = np.zeros((n_sims, n, 6), dtype=bool)   # made playoffs, won round 1, round 2, conf final, won title (index 5 unused)
    finalists = {}
    for c in ("East", "West"):
        S = by_seed[c]
        reach[sims, S[:, 0], 0] = True
        for k in range(1, 6):
            reach[sims, S[:, k], 0] = True
        # play-in
        a7, a8, a9, a10 = S[:, 6], S[:, 7], S[:, 8], S[:, 9]
        w78 = rng.random(n_sims) < game_p(a7, a8, True)
        s7 = np.where(w78, a7, a8); l78 = np.where(w78, a8, a7)
        w910 = rng.random(n_sims) < game_p(a9, a10, True)
        w9 = np.where(w910, a9, a10)
        w8 = rng.random(n_sims) < game_p(l78, w9, True)
        s8 = np.where(w8, l78, w9)
        reach[sims, s7, 0] = True; reach[sims, s8, 0] = True
        seeds = np.stack([S[:, 0], S[:, 1], S[:, 2], S[:, 3], S[:, 4], S[:, 5], s7, s8], 1)   # index 0..7 = seed 1..8
        def ser(hi, lo):
            ph, pa = game_p(hi, lo, True), 1 - game_p(lo, hi, True)
            return np.where(_series(rng, n_sims, ph, pa), hi, lo)
        r1 = [ser(seeds[:, 0], seeds[:, 7]), ser(seeds[:, 3], seeds[:, 4]), ser(seeds[:, 1], seeds[:, 6]), ser(seeds[:, 2], seeds[:, 5])]
        for w in r1:
            reach[sims, w, 1] = True
        def better(x, y):
            return np.where(key[sims, x] >= key[sims, y], x, y), np.where(key[sims, x] >= key[sims, y], y, x)
        def ser2(x, y):
            hi, lo = better(x, y)
            ph, pa = game_p(hi, lo, True), 1 - game_p(lo, hi, True)
            return np.where(_series(rng, n_sims, ph, pa), hi, lo)
        r2 = [ser2(r1[0], r1[1]), ser2(r1[2], r1[3])]
        for w in r2:
            reach[sims, w, 2] = True
        cf = ser2(r2[0], r2[1])
        reach[sims, cf, 3] = True
        finalists[c] = cf
    hi, lo = np.where(key[sims, finalists["East"]] >= key[sims, finalists["West"]], finalists["East"], finalists["West"]), None
    lo = np.where(hi == finalists["East"], finalists["West"], finalists["East"])
    champ = np.where(_series(rng, n_sims, game_p(hi, lo, True), 1 - game_p(lo, hi, True)), hi, lo)
    reach[sims, champ, 4] = True

    teams = {}
    for t in ids:
        i = pos[t]
        s = seed_of[:, i]
        teams[t] = {"conf": conf[t], "div": divname[t], "w": rec[t]["w"], "l": rec[t]["l"],
                    "proj_w": round(float(W[:, i].mean()), 1),
                    "direct": round(float((s.clip(0) > 0).__and__(s <= 6).mean()), 4),
                    "playin": round(float(((s >= 7) & (s <= 10)).mean()), 4),
                    "playoff": round(float(reach[:, i, 0].mean()), 4),
                    "seed1": round(float((s == 1).mean()), 4),
                    "seeds": [round(float((s == k).mean()), 4) for k in range(1, 11)],
                    "rd2": round(float(reach[:, i, 1].mean()), 4), "cf": round(float(reach[:, i, 2].mean()), 4),
                    "finals": round(float(reach[:, i, 3].mean()), 4), "title": round(float(reach[:, i, 4].mean()), 4)}
    div_leader = set()
    for d in DIVS:
        grp = [t for t in ids if divname[t] == d]
        div_leader.add(order_today(grp, rec, set())[0])
    today = {c: order_today([t for t in ids if conf[t] == c], rec, div_leader) for c in ("East", "West")}
    return {"today": today, "teams": teams, "left": left}


def build(model, tm, played, remaining) -> dict:
    from datetime import datetime, timezone
    out = simulate(model, tm, played, remaining)
    return {"updated": datetime.now(timezone.utc).strftime("%Y-%m-%d"), "sims": N_SIMS, "left": out["left"], "official": out["left"] == 0,
            "conf": {c: {"order": out["today"][c]} for c in ("East", "West")}, "teams": out["teams"]}
