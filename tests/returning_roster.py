"""College football 2026: returning-production shift built the way it would be used live -- last season's box scores plus this season's roster file
(includes players who never played; not 'who had a play'). Coefficients fit on pbp-based team-seasons through 2025.
SBN_LEAGUE=ncaaf python -m tests.returning_roster"""
import glob
from datetime import timedelta
import numpy as np, pandas as pd
from football import config, run as R, teams
from tools.replay import _games

F = pd.read_csv("/tmp/returning.csv", dtype={"t": str})
bs = pd.concat(pd.read_csv(f, dtype={"team_id": str, "player_id": str}) for f in glob.glob("data/football/2025/players/*.csv.gz") if len(open(f, "rb").read(4)))
bs["y"] = bs[["pass_yds", "rush_yds", "rec_yds"]].fillna(0).clip(lower=0).sum(axis=1)
Y = bs.groupby(["team_id", "player_id"]).y.sum().reset_index()
ro = pd.read_csv("data/football/2026/roster.csv", dtype={"team_id": str, "player_id": str})
rows = []
for t, tot in Y.groupby("team_id").y.sum().items():
    if tot < 1000: continue
    on = ro[ro.team_id == t]; ids = set(on.player_id)
    ret = Y[(Y.team_id == t) & Y.player_id.isin(ids)].y.sum() / tot
    tin = Y[(Y.team_id != t) & Y.player_id.isin(ids)].y.sum() / tot
    rows.append({"t": t, "ret_r": ret, "tin_r": tin})
Fr = pd.DataFrame(rows).merge(F[F.season == 2026][["t", "ret", "tin"]], on="t", how="left")
print(len(Fr), "teams; corr with pbp-based features: ret %.2f tin %.2f" % (Fr[["ret_r", "ret"]].corr().iloc[0, 1], Fr[["tin_r", "tin"]].corr().iloc[0, 1]))
print("means roster-based: ret %.2f tin %.2f | pbp-based: ret %.2f tin %.2f" % (Fr.ret_r.mean(), Fr.tin_r.mean(), Fr.ret.mean(), Fr.tin.mean()))
tr = F[F.season < 2026]
X = np.column_stack([np.ones(len(tr)), tr.prev, tr.ret, tr.tin]); c, *_ = np.linalg.lstsq(X, tr.rating, rcond=None)
mr, mt = tr.ret.mean(), tr.tin.mean()
season = 2026
tm = pd.read_csv(config.DATA_DIR / "2026" / "teams.csv", dtype={"team_id": str})
games = _games(config.DATA_DIR / "2026" / "games").sort_values("date")
tmp, gp, _ = R.load(2025); base = teams.last_season_prior(gp, tmp)
cur = Fr.set_index("t")
def shifted(scale, a, b, m1, m2):
    out = {}
    for t, v in base.items():
        out[t] = (v[0] + scale * (c[2] * (cur.at[t, a] - m1) + c[3] * (cur.at[t, b] - m2)), v[1]) if t in cur.index and not np.isnan(cur.at[t, a]) else v
    return out
# center on this season's mean (as training did) so the average team is unchanged
priors = {"current": base, "roster shift x0.5": shifted(.5, "ret_r", "tin_r", Fr.ret_r.mean(), Fr.tin_r.mean()),
          "roster shift x1": shifted(1., "ret_r", "tin_r", Fr.ret_r.mean(), Fr.tin_r.mean())}
rows = []
for day, today in games.groupby("date"):
    before = games[games.date < day]
    for name, pr in priors.items():
        m = teams.fit(before, tm, pr, as_of=pd.Timestamp(day).date() - timedelta(days=1))
        for r in today.itertuples():
            p = teams.predict(m, r.home_id, r.away_id, bool(r.neutral)); a = r.home_pts - r.away_pts
            if p and a: rows.append((name, r.game_id, pd.Timestamp(day), abs(a - p["margin"]), float((p["margin"] > 0) == (a > 0)), (p["home_win"] - (a > 0)) ** 2))
df = pd.DataFrame(rows, columns=["v", "g", "day", "ae", "hit", "brier"]); s0 = df.day.min()
for label, sub in (("whole season", df), ("first 5 weeks", df[df.day < s0 + pd.Timedelta(days=35)])):
    b = sub[sub.v == "current"].set_index("g"); out = []
    for v in priors:
        x = sub[sub.v == v].set_index("g").reindex(b.index); d = x.ae - b.ae
        out.append({"variant": v, "n": len(x), "acc%": round(100 * x.hit.mean(), 1), "mae": round(x.ae.mean(), 3), "brier": round(x.brier.mean(), 4), "dMAE": round(d.mean(), 3), "±": round(d.std() / np.sqrt(len(d)), 3), "dBrier": round((x.brier - b.brier).mean(), 4)})
    print(f"-- {label}\n" + pd.DataFrame(out).to_string(index=False))
