"""Holdout tests for linemen and defenders (on-field ridge using participation data). python -m players.line_test <dir> <ol|def>"""
import sys, time, numpy as np, pandas as pd, scipy.sparse as sp
from players.engine import *
d, which = sys.argv[1], sys.argv[2]
cols = {"game_id","play_id","season","season_type","posteam","defteam","epa","qb_dropback","qb_scramble","sack","rush_attempt","passer_player_id"}
P = load_pbp(d, cols); P = P[P.epa.notna()]
P = P[(P.qb_dropback == 1) | ((P.rush_attempt == 1) & (P.qb_scramble == 0))].copy()
P["pass"] = (P.qb_dropback == 1)
PT = load_part(d)
P = P.merge(PT, on=["game_id", "play_id"]).reset_index(drop=True)
PL = load_players(d)
groups = ["OT", "IOL"] if which == "ol" else ["EDGE", "DT", "LB", "CB", "S"]
side = "offense_players" if which == "ol" else "defense_players"
lists = [[x for x in s.split(";") if PL.grp.get(x) in groups] for s in P[side]]
cnt = pd.Series([x for l in lists for x in l]).value_counts()
keep = sorted(cnt[cnt >= 150].index)
print(which, "plays", len(P), "players kept", len(keep), flush=True)
X = multihot(lists, keep, P["pass"].values)
y = (P.epa.values if which == "ol" else -P.epa.values); season = P.season.values
P["o"] = P.posteam + P.season.astype(str); P["df"] = P.defteam + P.season.astype(str)
ctx = [onehot(P.passer_player_id.fillna("none").values, .5)[0], onehot(P.o.values, .35 if which == "ol" else .6)[0], onehot(P.df.values, .6 if which == "ol" else .35)[0]]
n = len(keep)
for lam in (400, 1500, 5000, 15000):
    t0 = time.time(); res = []
    for t in (2019, 2021, 2023, 2024):
        tr = season <= t; te = season == t + 1
        w = 0.5 ** ((t - season[tr]) / HL)
        coef, mu = ridge([X[tr]] + [c[tr] for c in ctx], y[tr], w, lam)
        Xt = X[tr].copy(); Xt.data[:] = 1; vol = np.asarray(Xt.sum(0)).ravel(); vp, vr = vol[:n], vol[n:]
        comb = (coef[:n] * vp + coef[n:] * vr) / np.maximum(vp + vr, 1)
        Xe = X[te]; Xb = Xe[:, :n] + Xe[:, n:]; c = np.asarray(Xb.sum(0)).ravel(); tot = np.asarray(Xb.T @ y[te]).ravel()
        ok = (c >= 150) & ((vp + vr) >= 100)
        a = tot[ok] / c[ok] - y[te].mean(); p = comb[ok]
        res.append((np.sum(a ** 2), np.sum((a - p) ** 2), ok.sum(), np.corrcoef(a, p)[0, 1]))
    b = sum(r[0] for r in res); m = sum(r[1] for r in res)
    print(f"lam={lam}: gain {100*(1-m/b):.1f}%  corr {np.mean([r[3] for r in res]):.2f}  n={sum(r[2] for r in res)}  ({time.time()-t0:.0f}s)", flush=True)
