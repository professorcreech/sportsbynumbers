"""Does rest (days since a team's last game) change results beyond what the ratings predict?   python -m tests.rest_study [nfl|football]

Uses the replay predictions (ratings only, from before each game) so rest is not already inside the prediction.
Residual = actual home margin - predicted margin. Tests (1) short rest (<=5 days) for either side, (2) the rest
difference, (3) whether a team's short-rest residual in one season predicts its next (needs two seasons of data).
"""
from __future__ import annotations

import glob
import os
import sys

import numpy as np
import pandas as pd


def load(league: str):
    rows = []
    for f in glob.glob(f"data/{league}/20*/games/*.csv"):
        if os.path.getsize(f) > 40:
            rows.append(pd.read_csv(f, dtype={"game_id": str, "home_id": str, "away_id": str}))
    g = pd.concat(rows).drop_duplicates("game_id", keep="last")
    g = g[g.completed.astype(str).str.lower().eq("true")].copy()
    g["day"] = pd.to_datetime(g.date)
    long = pd.concat([g[["game_id", "day", "home_id"]].rename(columns={"home_id": "team"}),
                      g[["game_id", "day", "away_id"]].rename(columns={"away_id": "team"})]).sort_values(["team", "day"])
    long["rest"] = long.groupby("team").day.diff().dt.days
    long.loc[long.rest > 25, "rest"] = np.nan      # a new season, not a rest period
    r = long.set_index(["game_id", "team"]).rest
    g["h_rest"] = [r.get((a, b), np.nan) for a, b in zip(g.game_id, g.home_id)]
    g["a_rest"] = [r.get((a, b), np.nan) for a, b in zip(g.game_id, g.away_id)]
    p = pd.concat([pd.read_csv(f, dtype={"game_id": str}) for f in sorted(glob.glob(f"data/{league}/replay*.csv"))]).drop_duplicates("game_id", keep="last")
    d = g.merge(p[["game_id", "margin"]], on="game_id", suffixes=("", "_pred"))
    d["res"] = (d.home_pts - d.away_pts) - d.margin
    return d


def ols(y, X):
    X = np.column_stack([np.ones(len(X)), X]); b, *_ = np.linalg.lstsq(X, y, rcond=None)
    e = y - X @ b; cov = np.linalg.inv(X.T @ X) * (e @ e) / (len(y) - X.shape[1])
    return b[1:], np.sqrt(np.diag(cov))[1:]


def long_rest(d: pd.DataFrame) -> None:
    """Long rest by length and by season, one-sided cases only (one team rested, the other on a normal 5-9 days)."""
    n = d.assign(season=d.day.dt.year - (d.day.dt.month < 3))
    def side(rest_col, other):
        return n[other.between(5, 9)]
    rows = []
    for lab, lo, hi in (("8-9 days", 8, 9), ("10-11 days", 10, 11), ("12+ days (bye)", 12, 40)):
        for who in ("home", "away"):
            r, o = (n.h_rest, n.a_rest) if who == "home" else (n.a_rest, n.h_rest)
            m = n[r.between(lo, hi) & o.between(5, 9)]
            if len(m) < 8:
                continue
            e = m.res if who == "home" else -m.res
            rows.append((lab, who, len(m), e.mean(), e.std() / np.sqrt(len(m))))
    print("  one team rested, the other on 5-9 days (points above the ratings' prediction, from the rested team's side):")
    for lab, who, k, mu, se in rows:
        print(f"   {lab:15s} rested team is {who:4s}: n={k:4d}  {mu:+.2f} (SE {se:.2f})")
    allm = pd.concat([n[n.h_rest.between(10, 40) & n.a_rest.between(5, 9)].assign(e=lambda z: z.res),
                      n[n.a_rest.between(10, 40) & n.h_rest.between(5, 9)].assign(e=lambda z: -z.res)])
    print(f"   all 10+ day cases pooled: n={len(allm)}  {allm.e.mean():+.2f} (SE {allm.e.std() / np.sqrt(len(allm)):.2f})")
    for sn, g in allm.groupby("season"):
        if len(g) >= 8:
            print(f"     season {int(sn)}: n={len(g):3d}  {g.e.mean():+.2f} (SE {g.e.std() / np.sqrt(len(g)):.2f})")


def main(league: str) -> None:
    d = load(league)
    d = d[d.h_rest.notna() & d.a_rest.notna()].copy()
    print(f"{league}: {len(d)} games with ratings-only predictions and known rest; residual sd {d.res.std():.1f}")
    d["h_short"] = (d.h_rest <= 5).astype(float); d["a_short"] = (d.a_rest <= 5).astype(float)
    d["h_long"] = (d.h_rest >= 10).astype(float); d["a_long"] = (d.a_rest >= 10).astype(float)
    print(f"  home short rest: {int(d.h_short.sum())}   away short rest: {int(d.a_short.sum())}   home 10+ days: {int(d.h_long.sum())}   away 10+: {int(d.a_long.sum())}")
    both = int(((d.h_short == 1) & (d.a_short == 1)).sum())
    asym = d.h_short != d.a_short
    print(f"  both teams short: {both} games; only one team short: {int(asym.sum())} games")
    if asym.sum() >= 10:
        b, se = ols(d.res.values[asym], (d.h_short - d.a_short).values[asym][:, None])
        print(f"  margin effect when only one side is short (home-short minus away-short): {b[0]:+.2f} pts (SE {se[0]:.2f})")
    if both:
        print(f"  both-short games: mean residual {d.res[(d.h_short == 1) & (d.a_short == 1)].mean():+.2f} (home advantage check; SE {d.res.std() / np.sqrt(both):.2f})")
    X = np.column_stack([d.h_long - d.a_long])
    if X.std() > 0:
        b, se = ols(d.res.values, X)
        print(f"  extra-rest (10+ days, e.g. after a bye): home minus away {b[0]:+.2f} pts (SE {se[0]:.2f})")
    cap = lambda x: x.clip(3, 14)
    b, se = ols(d.res.values, (cap(d.h_rest) - cap(d.a_rest)).values[:, None])
    print(f"  per extra day of rest (home minus away, capped 3-14): {b[0]:+.3f} pts (SE {se[0]:.3f})")
    long_rest(d)
    # does a team's short-rest effect persist? first vs second half of games
    sh = pd.concat([d[d.h_short == 1].assign(team=d.home_id, r=d.res), d[d.a_short == 1].assign(team=d.away_id, r=-d.res)])
    sh = sh.sort_values("day"); sh["k"] = sh.groupby("team").cumcount()
    a, b2 = sh[sh.k % 2 == 0].groupby("team").r.mean(), sh[sh.k % 2 == 1].groupby("team").r.mean()
    j = pd.concat([a, b2], axis=1, keys=["a", "b"]).dropna()
    print(f"  team short-rest residual, odd vs even games: n={len(j)} teams, r={j.a.corr(j.b):+.2f}" if len(j) > 5 else "  too few teams with short-rest games to test persistence")


if __name__ == "__main__":
    for lg in (sys.argv[1:] or ["nfl", "football"]):
        main(lg)
