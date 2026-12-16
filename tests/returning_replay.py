"""College football: walk-forward game predictions with the preseason prior shifted by returning production and incoming transfers.
SBN_LEAGUE=ncaaf python -m tests.returning_replay   (needs /tmp/returning.csv from tests/returning_study.py)
Shift coefficients are fit on seasons before the one being predicted."""
from datetime import date, timedelta
import numpy as np, pandas as pd
from football import config, run as R, teams
from tools.replay import _games

F = pd.read_csv("/tmp/returning.csv", dtype={"t": str})
for back in (1, 0):
    season = config.season_for(date.today()) - back
    tm = pd.read_csv(config.DATA_DIR / str(season) / "teams.csv", dtype={"team_id": str})
    games = _games(config.DATA_DIR / str(season) / "games").sort_values("date")
    tmp, gp, _ = R.load(season - 1)
    base = teams.last_season_prior(gp, tmp)
    tr = F[F.season < season]
    X = np.column_stack([np.ones(len(tr)), tr.prev, tr.ret, tr.tin]); c, *_ = np.linalg.lstsq(X, tr.rating, rcond=None)
    mr, mt = tr.ret.mean(), tr.tin.mean()
    cur = F[F.season == season].set_index("t")
    print(f"\n== {season}: coef ret {c[2]:.1f}, tin {c[3]:.1f}; {len(cur)} teams with features")
    def shifted(scale):
        out = {}
        for t, v in base.items():
            if t in cur.index:
                sh = scale * (c[2] * (cur.at[t, "ret"] - mr) + c[3] * (cur.at[t, "tin"] - mt))
                out[t] = (v[0] + sh, v[1])
            else:
                out[t] = v
        return out
    priors = {"current": base, "shift x0.5": shifted(0.5), "shift x1": shifted(1.0)}
    rows = []
    for day, today in games.groupby("date"):
        before = games[games.date < day]
        for name, pr in priors.items():
            m = teams.fit(before, tm, pr, as_of=pd.Timestamp(day).date() - timedelta(days=1))
            for r in today.itertuples():
                p = teams.predict(m, r.home_id, r.away_id, bool(r.neutral)); a = r.home_pts - r.away_pts
                if p and a:
                    rows.append((name, r.game_id, pd.Timestamp(day), abs(a - p["margin"]), float((p["margin"] > 0) == (a > 0)), (p["home_win"] - (a > 0)) ** 2))
    df = pd.DataFrame(rows, columns=["v", "g", "day", "ae", "hit", "brier"])
    start = df.day.min()
    for label, sub in (("whole season", df), ("first 5 weeks", df[df.day < start + pd.Timedelta(days=35)])):
        b = sub[sub.v == "current"].set_index("g"); out = []
        for v in priors:
            x = sub[sub.v == v].set_index("g").reindex(b.index); d = x.ae - b.ae
            out.append({"variant": v, "n": len(x), "acc%": round(100 * x.hit.mean(), 1), "mae": round(x.ae.mean(), 3), "brier": round(x.brier.mean(), 4), "dMAE": round(d.mean(), 3), "±": round(d.std() / np.sqrt(len(d)), 3), "dBrier": round((x.brier - b.brier).mean(), 4)})
        print(f"-- {label}\n" + pd.DataFrame(out).to_string(index=False), flush=True)
