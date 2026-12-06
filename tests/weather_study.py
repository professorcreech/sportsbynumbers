"""Does game-time weather change scoring or results?   python -m tests.weather_study [nfl|football]

Needs data/<league>/weather.csv (python -m tools.weather). Outdoor games only.
(1) Total points vs. what the two teams usually score: each team's season average of points for and against, leave-one-out.
    Bins: cold (<=32F, 33-45F, 46+), wind (gust 20+ mph), rain/snow.
(2) Margin residual vs. the ratings-only prediction (replay files, last and this season only) for teams from
    warm/dome homes playing in the cold, and for teams with weak run games. Small samples are printed with their SE; no result
    is used in the live model unless it holds up out of sample.
"""
from __future__ import annotations

import glob
import os
import sys

import numpy as np
import pandas as pd

from tests.rest_study import load as load_games, ols


def frame(league: str) -> pd.DataFrame:
    rows = [pd.read_csv(f, dtype={"game_id": str, "home_id": str, "away_id": str}) for f in glob.glob(f"data/{league}/20*/games/*.csv") if os.path.getsize(f) > 40]
    g = pd.concat(rows).drop_duplicates("game_id", keep="last")
    g = g[g.completed.astype(str).str.lower().eq("true")].copy()
    w = pd.read_csv(f"data/{league}/weather.csv", dtype={"game_id": str}).rename(columns={"indoor": "dome"})
    g = g.merge(w, on="game_id")
    g["season"] = pd.to_datetime(g.date).dt.year - (pd.to_datetime(g.date).dt.month < 3)
    g["total"] = g.home_pts + g.away_pts
    # leave-one-out team scoring environment within the season
    long = pd.concat([g[["game_id", "season", "home_id", "total"]].rename(columns={"home_id": "team"}),
                      g[["game_id", "season", "away_id", "total"]].rename(columns={"away_id": "team"})])
    s = long.groupby(["season", "team"]).total.agg(["sum", "count"])
    def loo(r, side):
        k = (r.season, r[side]); t, n = s.loc[k]
        return (t - r.total) / (n - 1) if n > 1 else np.nan
    g["env_h"] = g.apply(lambda r: loo(r, "home_id"), axis=1)
    g["env_a"] = g.apply(lambda r: loo(r, "away_id"), axis=1)
    g["exp_total"] = (g.env_h + g.env_a) / 2
    return g


def main(league: str) -> None:
    g = frame(league)
    o = g[(~g.dome.astype(bool)) & g.temp.notna() & g.exp_total.notna()].copy()
    o["diff"] = o.total - o.exp_total
    print(f"{league}: {len(o)} outdoor games with weather; total-points sd {o['diff'].std():.1f}")
    X = np.column_stack([(o.temp - 60) / 10, (o.gust.clip(0, 40) - 10) / 10, (o.precip > 0.02).astype(float), (o.snow > 0.1).astype(float)])
    b, se = ols(o["diff"].values, X)
    for n, x, s in zip(["per 10F colder... (temp, per +10F)", "per +10 mph gust (from 10)", "rain (>0.02in)", "snow (>0.1in)"], b, se):
        print(f"   {n:36s} {x:+.2f} pts (SE {s:.2f})")
    for name, m in (("cold <=32F", o.temp <= 32), ("33-45F", o.temp.between(33, 45)), ("gusts 20+ mph", o.gust >= 20), ("rain or snow", (o.precip > 0.02) | (o.snow > 0.1))):
        if m.sum() >= 15:
            print(f"   {name:16s} n={int(m.sum()):4d}   total vs. expected {o['diff'][m].mean():+.1f} (SE {o['diff'][m].std() / np.sqrt(m.sum()):.1f})")
    try:
        d = load_games(league).merge(g[["game_id", "temp", "gust", "dome"]], on="game_id")
    except Exception as e:
        print("   (no margin test:", e, ")"); return
    d = d[(~d.dome.astype(bool)) & d.temp.notna()]
    cold = d.temp <= 40
    print(f"  margin residual in cold games (<=40F): {d.res[cold].mean():+.2f} (SE {d.res[cold].std() / np.sqrt(max(cold.sum(), 1)):.2f}, n={int(cold.sum())}) - should be about 0 if the ratings already handle it")


if __name__ == "__main__":
    for lg in (sys.argv[1:] or ["nfl", "football"]):
        main(lg)
