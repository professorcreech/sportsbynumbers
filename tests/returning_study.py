"""Does college football's returning offensive production (and incoming transfers' production) explain the change in a team's rating?
python -m tests.returning_study /tmp/claude-0/cf
Team rating = ridge on final-score margins per season (points/game). Features known before a season:
  ret  = share of last season's offensive yards (rush+rec+pass, by team) from players who are on the same team this season
  tin  = last-season yards (at their old schools) of players who arrive from other teams, as a share of this team's last-season yards
(roster of the season is taken from who has a play that season -- a stand-in for the preseason roster).
Leave-one-season-out: fit on other seasons, predict held-out season's rating from last season's rating (+ features).
"""
import sys, numpy as np, pandas as pd, pyarrow.parquet as pq
d = sys.argv[1]
COLS = ["season", "game_id", "season_type", "pos_team_id", "def_pos_team_id", "pos_team_score", "def_pos_team_score", "rusher_player_id", "receiver_player_id", "passer_player_id", "yds_rushed", "yds_receiving", "yds_sacked", "rush", "pass_attempt", "completion", "yds_gained"]
frames = []
for y in range(2016, 2027):
    cols = [c for c in COLS if c in pq.ParquetFile(f"{d}/espn_{y}.parquet").schema.names]
    frames.append(pq.read_table(f"{d}/espn_{y}.parquet", columns=cols).to_pandas())
P = pd.concat(frames, ignore_index=True)
P = P[P.season_type.astype(str) == "regular"]
for c in ("pos_team_id", "def_pos_team_id"):
    P[c] = pd.to_numeric(P[c], errors="coerce").astype("Int64").astype("string")
print("plays", len(P), "seasons", sorted(P.season.unique())[:3], "...")
# final scores per game and team
sc = pd.concat([P[["season", "game_id", "pos_team_id", "pos_team_score"]].rename(columns={"pos_team_id": "t", "pos_team_score": "s"}),
                P[["season", "game_id", "def_pos_team_id", "def_pos_team_score"]].rename(columns={"def_pos_team_id": "t", "def_pos_team_score": "s"})])
sc = sc.dropna().groupby(["season", "game_id", "t"]).s.max().reset_index()
g = sc.merge(sc, on=["season", "game_id"]); g = g[g.t_x < g.t_y].rename(columns={"t_x": "a", "s_x": "sa", "t_y": "b", "s_y": "sb"})
g["m"] = g.sa - g.sb
R = {}
for s, x in g.groupby("season"):
    ts = sorted(set(x.a) | set(x.b)); ix = {t: i for i, t in enumerate(ts)}
    X = np.zeros((len(x), len(ts)))
    X[np.arange(len(x)), x.a.map(ix)] += 1; X[np.arange(len(x)), x.b.map(ix)] -= 1
    c = np.linalg.solve(X.T @ X + 3 * np.eye(len(ts)), X.T @ x.m.to_numpy())
    cnt = pd.concat([x.a, x.b]).value_counts()
    for t in ts:
        if cnt[t] >= 8: R[(s, t)] = c[ix[t]]
# player-team-season offensive yards
def pid(col, yds, tcol="pos_team_id"):
    x = P[[ "season", tcol, col, yds]].dropna(); x.columns = ["season", "t", "p", "y"]; x["p"] = pd.to_numeric(x.p, errors="coerce").astype("Int64").astype("string"); return x.dropna()
Y = pd.concat([pid("rusher_player_id", "yds_rushed"), pid("receiver_player_id", "yds_receiving"), pid("passer_player_id", "yds_receiving")])
Y["y"] = pd.to_numeric(Y.y, errors="coerce").fillna(0).clip(lower=0)
Y = Y.groupby(["season", "t", "p"]).y.sum().reset_index()
rows = []
for (s, t), r in R.items():
    if s < 2017 or (s - 1, t) not in R: continue
    prev = Y[(Y.season == s - 1) & (Y.t == t)]; cur = Y[(Y.season == s) & (Y.t == t)]
    tot = prev.y.sum()
    if tot < 1000: continue
    ret = prev[prev.p.isin(set(cur.p))].y.sum() / tot
    # arrivals: on this team now, had yards last season at a different team
    last_elsewhere = Y[(Y.season == s - 1) & (Y.t != t) & Y.p.isin(set(cur.p))].groupby("p").y.sum()
    tin = last_elsewhere.sum() / tot
    rows.append({"season": s, "t": t, "rating": r, "prev": R[(s - 1, t)], "ret": ret, "tin": tin})
D = pd.DataFrame(rows); print(len(D), "team-seasons; mean ret %.2f tin %.2f" % (D.ret.mean(), D.tin.mean()))
def design(df, feats): return np.column_stack([np.ones(len(df)), df.prev] + [df[f] for f in feats])
for feats in ([], ["ret"], ["ret", "tin"]):
    err = []
    for s in sorted(D.season.unique()):
        tr, te = D[D.season != s], D[D.season == s]
        c, *_ = np.linalg.lstsq(design(tr, feats), tr.rating, rcond=None)
        err += list(te.rating - design(te, feats) @ c)
    err = np.array(err); c, *_ = np.linalg.lstsq(design(D, feats), D.rating, rcond=None)
    print(f"{'prev only' if not feats else '+ ' + ' + '.join(feats):16s} out-of-sample RMSE {np.sqrt((err**2).mean()):.3f}  coefs {np.round(c,2)}")
D.to_csv("/tmp/returning.csv", index=False)
print("sd ret %.2f, sd tin %.2f; corr(ret, residual of prev-only) %.2f" % (D.ret.std(), D.tin.std(), np.corrcoef(D.ret, D.rating - np.polyval(np.polyfit(D.prev, D.rating, 1), D.prev))[0, 1]))
