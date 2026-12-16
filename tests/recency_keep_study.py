"""Recency half-life (all leagues) and how much of last season carries over (football). SBN_LEAGUE=<nfl|ncaaf|nba|ncaam>
Walk-forward like tests/prior_weight_study.py; paired against the current setting."""
from __future__ import annotations
import os
from datetime import date, timedelta
import numpy as np, pandas as pd
from tools.replay import _games

lg = os.environ["SBN_LEAGUE"]
BB = lg in ("nba", "ncaam")
if BB:
    from basketball import config, run as R, teams
    HL = {"hl30": 30, "hl45": 45, "hl90": 90, "hl120": 120, "hl180": 180}
    CUR = ("current", config.TEAM_HALF_LIFE_DAYS)
else:
    from football import config, run as R, teams
    HL = {"hl60": 60, "hl90": 90, "hl180": 180, "hl365": 365}
    CUR = ("current", config.HALF_LIFE_DAYS)
KEEP = {} if BB else ({"keep.15": .15, "keep.45": .45, "keep.6": .6} if lg == "nfl" else {"keep.7": .7, "keep.8": .8, "keep1": 1.0})

def run(back, step):
    season = config.season_for(date.today()) - back
    if BB:
        tm, games, box, _, prior, _ = R.load(season)
        games = games[games.completed.astype(str).str.lower().eq("true")].copy()
        pn = teams.prior_from_last_season(prior, tm.team_id.tolist()) if prior is not None else {}
        def fit(tr, d, hl, pr):
            config.TEAM_HALF_LIFE_DAYS = hl
            return teams.fit(tr, box[box.game_id.isin(tr.game_id)], tm, pn, as_of=pd.Timestamp(d).date() - timedelta(days=1))
        priors = {None: pn}; mind = 20
    else:
        tm = pd.read_csv(config.DATA_DIR / str(season) / "teams.csv", dtype={"team_id": str})
        games = _games(config.DATA_DIR / str(season) / "games")
        tmp, gp, _ = R.load(season - 1)
        priors = {None: teams.last_season_prior(gp, tmp)}
        for n, k in KEEP.items():
            priors[n] = teams.last_season_prior(gp, tmp, keep=k)
        def fit(tr, d, hl, pr):
            return teams.fit(tr, tm, priors[pr], as_of=pd.Timestamp(d).date() - timedelta(days=1), half_life=hl)
        mind = 0
    games = games.sort_values("date")
    var = {CUR[0]: (CUR[1], None)}
    var.update({n: (h, None) for n, h in HL.items()}); var.update({n: (CUR[1], n) for n in KEEP})
    rows = []
    for i, (day, today) in enumerate(games.groupby("date")):
        before = games[games.date < day]
        if len(before) < mind or i % step:
            continue
        for name, (hl, pr) in var.items():
            m = fit(before, day, hl, pr)
            for r in today.itertuples():
                p = teams.predict(m, r.home_id, r.away_id, bool(r.neutral))
                a = r.home_pts - r.away_pts
                if p and a:
                    rows.append((name, r.game_id, abs(a - p["margin"]), float((p["margin"] > 0) == (a > 0)), (p["home_win"] - (a > 0)) ** 2))
    if BB:
        config.TEAM_HALF_LIFE_DAYS = CUR[1]
    return season, pd.DataFrame(rows, columns=["v", "g", "ae", "hit", "brier"])

for back in (1, 0):
    s, df = run(back, 2 if lg == "ncaam" else 1)
    b = df[df.v == "current"].set_index("g"); out = []
    for v in df.v.unique():
        x = df[df.v == v].set_index("g").reindex(b.index); d = x.ae - b.ae
        out.append({"variant": v, "n": len(x), "acc%": round(100 * x.hit.mean(), 1), "mae": round(x.ae.mean(), 3), "brier": round(x.brier.mean(), 4),
                    "dMAE": round(d.mean(), 3), "±": round(d.std() / np.sqrt(len(d)), 3), "dBrier": round((x.brier - b.brier).mean(), 4)})
    print(f"\n===== {lg} season {s}\n" + pd.DataFrame(out).to_string(index=False), flush=True)
