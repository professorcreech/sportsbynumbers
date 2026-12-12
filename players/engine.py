"""Shared pieces for player ratings: data loading, sparse ridge, walk-forward holdout test."""
import glob, os, numpy as np, pandas as pd, scipy.sparse as sp
from sklearn.linear_model import Ridge

ABBR = {"LA": "LAR", "WAS": "WSH", "OAK": "LV", "SD": "LAC", "STL": "LAR"}
POSMAP = {"QB": "QB", "RB": "RB", "FB": "RB", "WR": "WR", "TE": "TE", "T": "OT", "OT": "OT", "G": "IOL", "C": "IOL", "OL": "IOL",
          "DE": "EDGE", "OLB": "EDGE", "DT": "DT", "NT": "DT", "DL": "DT", "LB": "LB", "ILB": "LB", "MLB": "LB",
          "CB": "CB", "DB": "CB", "FS": "S", "SS": "S", "S": "S", "SAF": "S", "K": "K", "P": "P"}
HL = 1.5

def load_pbp(d, cols):
    fr = []
    for f in sorted(glob.glob(f"{d}/pbp_20*.csv.gz")):
        fr.append(pd.read_csv(f, usecols=lambda c: c in cols, low_memory=False))
    P = pd.concat(fr)
    return P[P.season_type == "REG"].copy()

def load_players(d):
    q = pd.read_csv(f"{d}/players.csv", usecols=["gsis_id", "display_name", "position", "latest_team", "last_season"]).dropna(subset=["gsis_id"])
    q["grp"] = q.position.map(POSMAP)
    q["team"] = q.latest_team.map(lambda t: ABBR.get(t, t))
    return q.set_index("gsis_id")

def onehot(vals, scale=1.0, cats=None):
    c = pd.Categorical(vals, categories=sorted(pd.unique(vals)) if cats is None else cats)
    ok = c.codes >= 0
    m = sp.csr_matrix((np.full(ok.sum(), scale), (np.nonzero(ok)[0], c.codes[ok])), shape=(len(vals), len(c.categories)))
    return m, list(c.categories)

def ridge(blocks, y, w, lam):
    """blocks: list of csr matrices (first = players). Returns coefficients of the first block and the weighted mean used."""
    X = sp.hstack(blocks).tocsr()
    mu = np.average(y, weights=w)
    r = Ridge(alpha=lam, fit_intercept=False, solver="sparse_cg", tol=1e-5, max_iter=400).fit(X, y - mu, sample_weight=w)
    return r.coef_[:blocks[0].shape[1]], mu

def holdout(season, y, player_cols, build, lams, years, minn=60):
    """Walk-forward. build(mask, now) -> (list of blocks, player names list) for rows in mask; player block first.
    Predict each player's raw next-season mean y from effects fitted on seasons <= t. Returns {lam: (mse_gain_pct, corr, n)}."""
    res = {l: [] for l in lams}
    for t in years:
        tr = season <= t; te = season == t + 1
        blocks, names = build(tr)
        w = 0.5 ** ((t - season[tr]) / HL)
        # actual next-season player means from the player block rebuilt on test rows
        Xt, nt = build(te)
        Xtp = Xt[0]
        Xb = Xtp.copy(); Xb.data[:] = 1
        cnt = np.asarray(Xb.sum(0)).ravel(); tot = np.asarray(Xb.T @ y[te]).ravel()
        act = pd.Series(np.where(cnt > 0, tot / np.maximum(cnt, 1), np.nan), index=nt)[pd.Series(cnt, index=nt) >= minn]
        for l in lams:
            coef, mu = ridge(blocks, y[tr], w.values if hasattr(w, "values") else w, l)
            est = pd.Series(coef, index=names)
            # collapse pass/run duplicated names if any
            est = est.groupby(level=0).mean()
            common = act.index.intersection(est.index)
            if len(common) < 5: continue
            a = act[common] - y[te].mean(); p = est[common]
            res[l].append((((a - 0) ** 2).sum(), ((a - p) ** 2).sum(), len(common), np.corrcoef(a, p)[0, 1]))
    out = {}
    for l, v in res.items():
        if not v: continue
        b = sum(x[0] for x in v); m = sum(x[1] for x in v)
        out[l] = (round(100 * (1 - m / b), 1), round(float(np.mean([x[3] for x in v])), 2), int(sum(x[2] for x in v)))
    return out

def load_part(d):
    """Participation: one row per play with lists of offense and defense player ids (2016+; the current season may be missing)."""
    fr = []
    for f in sorted(glob.glob(f"{d}/part_20*.csv")):
        if os.path.getsize(f) < 1000: continue   # a missing season is saved as a short error file
        p = pd.read_csv(f, usecols=["nflverse_game_id", "play_id", "offense_players", "defense_players"]).dropna(subset=["offense_players", "defense_players"])
        fr.append(p)
    p = pd.concat(fr); p["play_id"] = p.play_id.astype(int)
    return p.rename(columns={"nflverse_game_id": "game_id"})

def multihot(id_lists, keep_ids, pass_flag):
    """id_lists: list of lists of player ids per row. Columns: [pass block | run block], keep_ids: ordered list of players kept.
    Returns csr (rows x 2n)."""
    idx = {p: i for i, p in enumerate(keep_ids)}; n = len(keep_ids)
    indptr = [0]; ind = []
    for lst, ps in zip(id_lists, pass_flag):
        off = 0 if ps else n
        for p in lst:
            j = idx.get(p)
            if j is not None: ind.append(j + off)
        indptr.append(len(ind))
    return sp.csr_matrix((np.ones(len(ind)), np.array(ind), np.array(indptr)), shape=(len(id_lists), 2 * n))
