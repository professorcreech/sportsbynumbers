"""Does a quarterback change move a team's next-season rating because it is a change, or because of the QB's skill?
PYTHONPATH=. python -m tests.qb_change_study /tmp/claude-0/nv
For each team-season 2017+: residual = this season's team rating - keep * last season's team rating.
Regressors known before the season: change flag (Week-1 starter is not last season's main passer), and
dQB = (incoming starter's pre-season rating) - (outgoing main passer's pre-season rating), both from data before the season.
"""
import sys, numpy as np, pandas as pd
from players.engine import load_pbp, ABBR

d = sys.argv[1]
P = load_pbp(d, {"season", "season_type", "week", "game_id", "posteam", "home_team", "away_team", "home_score", "away_score",
                 "qb_dropback", "passer_player_id", "epa", "game_seconds_remaining", "play_type"})
P["posteam"] = P.posteam.map(lambda t: ABBR.get(t, t))
# --- team ratings by season from final scores (ridge, home advantage)
G = P.drop_duplicates("game_id")[["season", "game_id", "home_team", "away_team", "home_score", "away_score"]].dropna().copy()
for c in ("home_team", "away_team"):
    G[c] = G[c].map(lambda t: ABBR.get(t, t))
R = {}
for s, g in G.groupby("season"):
    ts = sorted(set(g.home_team) | set(g.away_team)); ix = {t: i for i, t in enumerate(ts)}
    X = np.zeros((len(g), len(ts) + 1))
    for k, r in enumerate(g.itertuples()):
        X[k, ix[r.home_team]] += 1; X[k, ix[r.away_team]] -= 1; X[k, -1] = 1
    y = (g.home_score - g.away_score).to_numpy()
    A = X.T @ X + np.diag([3.0] * len(ts) + [0.0]); b = X.T @ y
    c = np.linalg.solve(A, b)
    for t in ts:
        R[(s, t)] = c[ix[t]]
# --- QB pre-season ratings: shrunk EPA per dropback from seasons before, recency half-life 1.5, K=300
Q = P[(P.qb_dropback == 1) & P.passer_player_id.notna() & P.epa.notna()]
K, HLQ = 300.0, 1.5
lg = Q.epa.mean()
def qbval(pid, season):
    x = Q[(Q.passer_player_id == pid) & (Q.season < season)]
    if x.empty:
        return lg - 0.05  # no prior NFL data: slightly below average
    w = 0.5 ** ((season - 1 - x.season) / HLQ)
    return lg + (w * (x.epa - lg)).sum() / (w.sum() + K * (1))  # shrink: K plays of weight 1
rows = []
for (s, t) in R:
    if s < 2017 or (s - 1, t) not in R:
        continue
    q = Q[(Q.posteam == t)]
    last = q[q.season == s - 1].passer_player_id.value_counts()
    cur = q[q.season == s]
    wk1 = cur[cur.week == cur.week.min()].passer_player_id.value_counts()
    if last.empty or wk1.empty:
        continue
    out_q, in_q = last.index[0], wk1.index[0]
    rows.append({"season": s, "team": t, "rating": R[(s, t)], "prev": R[(s - 1, t)], "chg": int(out_q != in_q),
                 "dqb": 38 * (qbval(in_q, s) - qbval(out_q, s))})
D = pd.DataFrame(rows)
print(len(D), "team-seasons;", int(D.chg.sum()), "with a QB change")
def ols(X, y):
    X = np.column_stack([np.ones(len(y))] + X); c, *_ = np.linalg.lstsq(X, y, rcond=None)
    r = y - X @ c; s2 = r @ r / (len(y) - X.shape[1]); se = np.sqrt(np.diag(s2 * np.linalg.inv(X.T @ X)))
    return c, se, 1 - r @ r / ((y - y.mean()) @ (y - y.mean()))
y = D.rating.to_numpy()
for name, X in (("last season only", [D.prev]), ("+ change flag", [D.prev, D.chg]), ("+ dQB (skill difference)", [D.prev, D.dqb]),
                ("+ both", [D.prev, D.chg, D.dqb])):
    c, se, r2 = ols([x.to_numpy(float) for x in X], y)
    print(f"{name:28s} R2={r2:.3f} coef={np.round(c[1:],2)} se={np.round(se[1:],2)}")
print("\nsd of dQB (points/game) among changed teams:", round(D[D.chg == 1].dqb.std(), 2), " mean:", round(D[D.chg == 1].dqb.mean(), 2))
print("residual (rating - 0.3*prev) mean, unchanged vs changed:", round((D[D.chg == 0].rating - .3 * D[D.chg == 0].prev).mean(), 2), round((D[D.chg == 1].rating - .3 * D[D.chg == 1].prev).mean(), 2))
D.to_csv("/tmp/qb_change.csv", index=False)
