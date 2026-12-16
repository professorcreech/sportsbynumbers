"""How much should the preseason opinion count, and should it fade?  SBN_LEAGUE=<nfl|ncaaf|nba|ncaam> python -m tests.prior_weight_study

Walk-forward: for each game day, refit on earlier games only and predict that day, for several settings of the
preseason prior's strength.  Prior = last season's final ratings (what tools/replay.py uses).  Paired comparison
against the current setting, on absolute margin error and Brier score.
"""
from __future__ import annotations

import sys
from datetime import date, timedelta

import numpy as np
import pandas as pd

from tools.replay import _games

VARIANTS = {"none": ("x", 0.02), "x0.25": ("x", 0.25), "x0.5": ("x", 0.5), "current": ("x", 1.0), "x2": ("x", 2.0),
            "fade60": ("fade", 60.0), "fade30": ("fade", 30.0)}


def k_eff(kind, v, k, days):
    return k * v if kind == "x" else k * 0.5 ** (days / v)


def run(engine: str, back: int, step: int):
    if engine == "basketball":
        from basketball import config, run as R, teams
        season = config.season_for(date.today()) - back
        tm, games, box, _, prior, _ = R.load(season)
        games = games[games.completed.astype(str).str.lower().eq("true")].copy()
        prior_net = teams.prior_from_last_season(prior, tm.team_id.tolist()) if prior is not None else {}
        k0 = config.TEAM_PRIOR_GAMES
        fit = lambda tr, d, k: teams.fit(tr, box[box.game_id.isin(tr.game_id)], tm, prior_net, as_of=pd.Timestamp(d).date() - timedelta(days=1), prior_games=k)
        pred = lambda m, r: teams.predict(m, r.home_id, r.away_id, bool(r.neutral))
        mind = 20
    else:
        from football import config, run as R, teams
        season = config.season_for(date.today()) - back
        tm = pd.read_csv(config.DATA_DIR / str(season) / "teams.csv", dtype={"team_id": str})
        games = _games(config.DATA_DIR / str(season) / "games")
        pr = R.prior_for(season)
        k0 = config.PRIOR_GAMES
        fit = lambda tr, d, k: teams.fit(tr, tm, pr, as_of=pd.Timestamp(d).date() - timedelta(days=1), prior_games=k)
        pred = lambda m, r: teams.predict(m, r.home_id, r.away_id, bool(r.neutral))
        mind = 0
    games = games.sort_values("date")
    start = pd.Timestamp(games.date.min())
    rows = []
    for i, (day, today) in enumerate(games.groupby("date")):
        before = games[games.date < day]
        if len(before) < mind or i % step:
            continue
        days = (pd.Timestamp(day) - start).days
        for name, (kind, v) in VARIANTS.items():
            m = fit(before, day, k_eff(kind, v, k0, days))
            for r in today.itertuples():
                p = pred(m, r)
                if not p:
                    continue
                a = r.home_pts - r.away_pts
                if a == 0:
                    continue
                rows.append((name, r.game_id, days, abs(a - p["margin"]), float((p["margin"] > 0) == (a > 0)), (p["home_win"] - (a > 0)) ** 2))
    return season, k0, pd.DataFrame(rows, columns=["v", "g", "days", "ae", "hit", "brier"])


def report(df, label):
    base = df[df.v == "current"].set_index("g")
    out = []
    for v in VARIANTS:
        x = df[df.v == v].set_index("g").reindex(base.index)
        d = (x.ae - base.ae); b = (x.brier - base.brier)
        out.append({"variant": v, "n": len(x), "acc%": round(100 * x.hit.mean(), 1), "mae": round(x.ae.mean(), 3), "brier": round(x.brier.mean(), 4),
                    "dMAE": round(d.mean(), 3), "±": round(d.std() / np.sqrt(len(d)), 3), "dBrier": round(b.mean(), 4)})
    print(f"\n-- {label} ({base.shape[0]} games)\n" + pd.DataFrame(out).to_string(index=False))


if __name__ == "__main__":
    import os
    lg = os.environ["SBN_LEAGUE"]
    eng = "basketball" if lg in ("nba", "ncaam") else "football"
    step = 2 if lg == "ncaam" else 1
    for back in (1, 0):
        season, k0, df = run(eng, back, step)
        print(f"\n===== {lg} season {season}, base prior {k0} games")
        report(df, "whole season")
        report(df[df.days < 35], "first 5 weeks")
        report(df[df.days >= 35], "after week 5")
        df.to_csv(f"/tmp/pw_{lg}_{back}.csv", index=False)
