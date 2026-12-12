"""Do player ratings improve game predictions out of sample?
Ratings for test season t are fit only on seasons < t; the baseline is the existing team model's logged prediction.
Usage: python -m players.impact_test <nflverse dir>"""
import sys, json, numpy as np, pandas as pd
from players.engine import *
d = sys.argv[1]
cols = {"game_id","play_id","game_date","home_team","away_team","season","season_type","week","posteam","defteam","epa","qb_dropback","qb_scramble","sack","pass_attempt","rush_attempt","passer_player_id","receiver_player_id"}
P = load_pbp(d, cols); P = P[P.epa.notna()].copy()
PL = load_players(d)
P["o"] = P.posteam + P.season.astype(str); P["df"] = P.defteam + P.season.astype(str)
PT = load_part(d)
D_ = P[(P.qb_dropback == 1) | ((P.rush_attempt == 1) & (P.qb_scramble == 0))].copy(); D_["pass"] = D_.qb_dropback == 1
D_ = D_.merge(PT, on=["game_id", "play_id"]).reset_index(drop=True)
TESTS = [2024, 2025]
print("plays with lineups", len(D_), D_.season.value_counts().sort_index().to_dict(), flush=True)

def ridge_series(df, pid_vals, ctxcols, lam, now, cut):
    m = df.season <= cut; s = df[m]
    pm, names = onehot(pid_vals[m.values]); bl = [pm] + [onehot(s[c].fillna("none").values, sc)[0] for c, sc in ctxcols]
    w = 0.5 ** ((now - s.season.values) / HL); coef, _ = ridge(bl, s.epa.values, w, lam)
    return pd.Series(coef, index=names)

def onfield_fit(groups, side, lam, sign, cut):
    m = (D_.season <= cut).values; S = D_[m]
    lists = [[x for x in s.split(";") if PL.grp.get(x) in groups] for s in S[side]]
    cnt = pd.Series([x for l in lists for x in l]).value_counts(); keep = sorted(cnt[cnt >= 100].index); n = len(keep)
    X = multihot(lists, keep, S["pass"].values); y = sign * S.epa.values; w = 0.5 ** ((cut - S.season.values) / HL)
    ctx = [onehot(S.passer_player_id.fillna("none").values, .5)[0], onehot(S.o.values, .35 if sign > 0 else .6)[0], onehot(S.df.values, .6 if sign > 0 else .35)[0]]
    coef, _ = ridge([X] + ctx, y, w, lam)
    vw = np.asarray(X.T @ w).ravel(); comb = (coef[:n] * vw[:n] + coef[n:] * vw[n:]) / np.maximum(vw[:n] + vw[n:], 1e-9)
    return pd.Series(comb, index=keep)

def side_sum(lists_col, eff, groups):
    """per-play sum of effects of on-field players in the given groups"""
    out = np.zeros(len(lists_col))
    for i, s in enumerate(lists_col):
        t = 0.0
        for x in s.split(";"):
            v = eff.get(x)
            if v is not None and PL.grp.get(x) in groups: t += v
        out[i] = t
    return out

feats = []
for T in TESTS:
    cut = T - 1; print("fitting ratings through", cut, flush=True)
    dbk = P[(P.qb_dropback == 1) & P.passer_player_id.notna()]; recv = P[(P.pass_attempt == 1) & P.receiver_player_id.notna() & (P.sack == 0)]
    recv = recv[recv.receiver_player_id.map(PL.grp).isin(["WR", "TE", "RB"])]
    qb = ridge_series(dbk, dbk.passer_player_id.values, [("o", .35), ("df", .6)], 300, cut, cut)
    rc = ridge_series(recv, recv.receiver_player_id.values, [("passer_player_id", .5), ("o", .35), ("df", .6)], 150, cut, cut)
    ol = onfield_fit(["OT", "IOL"], "offense_players", 1500, 1, cut)
    de = onfield_fit(["EDGE", "DT", "LB", "CB", "S"], "defense_players", 3000, -1, cut)
    S = D_[D_.season == T].copy()
    S["f_ol"] = side_sum(S.offense_players.values, ol, ["OT", "IOL"])
    S["f_skill"] = side_sum(S.offense_players.values, rc, ["WR", "TE", "RB"])
    for g in ("EDGE", "DT", "LB", "CB", "S"): S["d_" + g] = side_sum(S.defense_players.values, de, [g])
    S["qbeff"] = S.passer_player_id.map(qb)
    # team-game offense features
    off = S.groupby(["game_id", "posteam"]).agg(n=("epa", "size"), ol=("f_ol", "mean"), skill=("f_skill", "mean"), week=("week", "first"), date=("game_date", "first"), home=("home_team", "first"), away=("away_team", "first")).reset_index()
    qbg = S[S.qb_dropback == 1].groupby(["game_id", "posteam", "passer_player_id"]).size().rename("k").reset_index().sort_values("k").groupby(["game_id", "posteam"]).tail(1)
    qbg["qb"] = qbg.passer_player_id.map(qb).fillna(0); off = off.merge(qbg[["game_id", "posteam", "qb"]], on=["game_id", "posteam"], how="left").fillna({"qb": 0})
    de_ = S.groupby(["game_id", "defteam"])[[c for c in S.columns if c.startswith("d_")]].mean().reset_index().rename(columns={"defteam": "posteam"})
    off = off.merge(de_, on=["game_id", "posteam"], how="left")   # defense of that team in same game (merge key posteam=team)
    off["team"] = off.posteam; PLAYS = 65
    for c in ["ol", "skill", "qb"] + [c for c in off.columns if c.startswith("d_")]: off[c] = off[c] * (1 if c == "qb" else PLAYS) if c != "qb" else off[c]
    off["qb"] = off["qb"] * 40    # about 40 dropbacks per game
    off["season"] = T; feats.append(off)
F = pd.concat(feats)
# trailing-8-game 'normal lineup' level per team (availability change), within and across the previous games
F = F.sort_values(["team", "date"]); FC = ["ol", "skill", "qb"] + [c for c in F.columns if c.startswith("d_")]
for c in FC: F["a_" + c] = F[c] - F.groupby("team")[c].transform(lambda s: s.shift(1).rolling(8, min_periods=3).mean())
# home/away wide
H = F[F.team == F.home].set_index("game_id"); A = F[F.team == F.away].set_index("game_id"); idx = H.index.intersection(A.index)
W = pd.DataFrame({"season": H.loc[idx, "season"], "date": H.loc[idx, "date"], "home": H.loc[idx, "home"], "away": H.loc[idx, "away"]})
for c in FC + ["a_" + c for c in FC]: W[c] = H.loc[idx, c] - A.loc[idx, c]
# attach the team model's logged prediction
teams = {str(t["id"]): t["abbr"] for t in json.load(open("site/nfl/data/teams.json"))}
rp = pd.concat([pd.read_csv(f"data/nfl/{f}.csv") for f in ("replay", "replay_b2", "replay_now")] + [pd.read_csv("data/nfl/ledger.csv")]).drop_duplicates("game_id")
rp["h"] = rp.home.astype(str).map(teams).map(lambda t: {"WSH": "WAS", "LAR": "LA"}.get(t, t)); rp["a"] = rp.away.astype(str).map(teams).map(lambda t: {"WSH": "WAS", "LAR": "LA"}.get(t, t))
rp["day"] = (pd.to_datetime(rp.start, utc=True) - pd.Timedelta(hours=8)).dt.tz_localize(None).dt.normalize()
W = W.reset_index(); W["day"] = pd.to_datetime(W.date)
M = W.merge(rp[["h", "a", "day", "margin", "home_pts", "away_pts"]], left_on=["home", "away"], right_on=["h", "a"]); M = M[(M.day_x - M.day_y).abs() <= pd.Timedelta(days=1)]
M["y"] = (M.home_pts - M.away_pts) - M.margin
print("games matched", len(M), M.season.value_counts().to_dict(), " baseline RMSE", round(np.sqrt((M.y ** 2).mean()), 3), flush=True)
M.to_csv("/tmp/claude-0/impact_games.csv", index=False)

def evaluate(name, cols, level="x"):
    """fit coefficients on one season, test on the other; also fixed beta=1 on the summed composite"""
    se0 = se1 = 0; n = 0; diffs = []
    for T in TESTS:
        tr = M[M.season != T]; te = M[M.season == T]
        X = tr[cols].values; beta = np.linalg.lstsq(X.T @ X + 50 * np.eye(len(cols)), X.T @ tr.y.values, rcond=None)[0]
        p = te[cols].values @ beta; d0 = te.y.values ** 2; d1 = (te.y.values - p) ** 2
        se0 += d0.sum(); se1 += d1.sum(); n += len(te); diffs += list(d0 - d1)
    diffs = np.array(diffs)
    print(f"{name:28s} MSE gain {100*(1-se1/se0):5.1f}%   mean diff {diffs.mean():6.2f} (SE {diffs.std()/np.sqrt(len(diffs)):.2f}) n={n}", flush=True)
D = [c for c in FC if c.startswith("d_")]
for nm, cc in (("QB level", ["qb"]), ("skill level", ["skill"]), ("OL level", ["ol"]), ("defense level", D), ("all levels (sum)", None),
               ("QB availability", ["a_qb"]), ("skill availability", ["a_skill"]), ("OL availability", ["a_ol"]), ("defense availability", ["a_" + c for c in D]), ("all availability (sum)", None)):
    if cc is None:
        pre = "a_" if "avail" in nm else ""; M["sum_" + pre] = sum(M[pre + c] for c in (["qb", "skill", "ol"] + D)); cc = ["sum_" + pre]
    MM = M.dropna(subset=cc + ["y"]);
    if len(MM) < len(M) * 0.5: print(nm, "too few rows"); continue
    M_ = M; M = MM; evaluate(nm, cc); M = M_
# fixed-weight version: add 1.0 x summed lineup-change points
for k in (0.5, 1.0):
    MM = M.dropna(subset=["sum_a_"]); e0 = (MM.y ** 2).mean(); e1 = ((MM.y - k * MM.sum_a_) ** 2).mean(); print(f"fixed beta={k} on availability change: RMSE {np.sqrt(e0):.3f} -> {np.sqrt(e1):.3f}")
