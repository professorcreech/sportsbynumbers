"""Held-out test: does a wind/temperature adjustment improve the model's own projected total?   python -m tests.weather_total

Replays each season day by day (ratings only), keeps the pre-game projected total (home + away points), and compares
the error of that total with and without a weather term whose coefficients are fit on the OTHER seasons (leave-one-season-out).
"""
from __future__ import annotations

import os
import sys
from datetime import timedelta

import numpy as np
import pandas as pd


def replay_totals(back: int) -> pd.DataFrame:
    from football import config, run, teams
    from tools import replay
    season = config.season_for(__import__("datetime").date.today()) - back
    tm = pd.read_csv(config.DATA_DIR / str(season) / "teams.csv", dtype={"team_id": str})
    games = replay._games(config.DATA_DIR / str(season) / "games")
    prior = run.prior_for(season)
    rows = []
    for day, today in games.groupby("date"):
        before = games[games.date < day]
        if len(before) < 20:
            continue
        m = teams.fit(before, tm, prior, as_of=pd.Timestamp(day).date() - timedelta(days=1))
        for r in today.itertuples():
            p = teams.predict(m, r.home_id, r.away_id, bool(r.neutral))
            if p:
                rows.append({"game_id": str(r.game_id), "pred_total": p["home_score"] + p["away_score"], "total": r.home_pts + r.away_pts, "season": season})
    return pd.DataFrame(rows)


def main(league: str, backs: list[int]) -> None:
    d = pd.concat([replay_totals(b) for b in backs])
    w = pd.read_csv(f"data/{'nfl' if league == 'nfl' else 'football'}/weather.csv", dtype={"game_id": str})
    d = d.merge(w, on="game_id")
    d = d[(~d.indoor.astype(bool)) & d.temp.notna()].copy()
    d["err"] = d.total - d.pred_total
    X = np.column_stack([np.ones(len(d)), (d.gust.clip(0, 40) - 10).clip(lower=0) / 10, (d.temp.clip(20, 80) - 60) / 10])
    base = mse = 0.0
    print(f"{league}: {len(d)} outdoor games with weather; mean error (actual - projected total) {d.err.mean():+.2f}, sd {d.err.std():.1f}")
    for s in sorted(d.season.unique()):
        tr, te = d.season != s, d.season == s
        b, *_ = np.linalg.lstsq(X[tr], d.err.values[tr], rcond=None)
        e0 = d.err.values[te] - d.err.values[tr].mean()          # baseline: fix only the average bias
        e1 = d.err.values[te] - X[te] @ b
        base += (e0 ** 2).sum(); mse += (e1 ** 2).sum()
        print(f"  {int(s)}: n={int(te.sum()):4d}  gust {b[1]:+.2f}/10mph  temp {b[2]:+.2f}/10F   MSE {np.mean(e0 ** 2):.1f} -> {np.mean(e1 ** 2):.1f}")
    print(f"  all held-out: MSE {base / len(d):.2f} -> {mse / len(d):.2f}")
    b, *_ = np.linalg.lstsq(X, d.err.values, rcond=None)
    print(f"  fit on everything: gust above 10 mph {b[1]:+.2f} per 10 mph, temp {b[2]:+.2f} per 10F, baseline {b[0]:+.2f}")


if __name__ == "__main__":
    lg = sys.argv[1] if len(sys.argv) > 1 else "nfl"      # the engine reads its league at import, so run one league per process
    os.environ["SBN_LEAGUE"] = lg
    main(lg, [0, 1, 2] if lg == "nfl" else [0, 1, 2, 3, 4])
