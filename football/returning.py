"""College football starting belief: returning production and incoming transfers.

Each team's preseason rating is nudged by (a) the share of last season's offensive yards (passing + rushing + receiving)
produced by players on this season's roster who were already on the team, and (b) the last-season yards, at their old
schools, of players who arrive from other teams, as a share of the team's last-season yards.
tests/returning_study.py (1,215 team-seasons, 2017-2026, leave-one-season-out): adding both cuts the error of next season's
rating from 7.25 to 6.93 points. tests/returning_roster.py (2026 games, roster file + last season's box scores, coefficients
fit before 2026): average miss -0.05 points over the season and -0.17 in the first five weeks at half strength (about 2.8 SE
early); full strength was slightly worse on Brier, so half is used. Only the preseason belief moves; its weight fades as games
are played. Skipped where the roster or last season's box scores are missing, and for the NFL (no test).
"""
from __future__ import annotations

import glob

import pandas as pd

from . import config

COEF_RET, COEF_TIN = 9.5, 9.5     # rating points per 100% share, fit on team-seasons before 2026 (tests/returning_study.py)
STRENGTH = 0.5
MIN_TEAMS = 100


def features(season: int) -> pd.DataFrame | None:
    files = [f for f in glob.glob(str(config.DATA_DIR / str(season - 1) / "players" / "*.csv.gz"))]
    ro_f = config.DATA_DIR / str(season) / "roster.csv"
    if not files or not ro_f.exists():
        return None
    bs = pd.concat(pd.read_csv(f, dtype={"team_id": str, "player_id": str}) for f in files)
    for c in ("pass_yds", "rush_yds", "rec_yds"):
        if c not in bs:
            return None
    bs["y"] = bs[["pass_yds", "rush_yds", "rec_yds"]].fillna(0).clip(lower=0).sum(axis=1)
    Y = bs.groupby(["team_id", "player_id"]).y.sum().reset_index()
    ro = pd.read_csv(ro_f, dtype={"team_id": str, "player_id": str})
    rows = []
    for t, tot in Y.groupby("team_id").y.sum().items():
        if tot < 1000:
            continue
        ids = set(ro[ro.team_id == t].player_id)
        rows.append({"team": t, "ret": Y[(Y.team_id == t) & Y.player_id.isin(ids)].y.sum() / tot,
                     "tin": Y[(Y.team_id != t) & Y.player_id.isin(ids)].y.sum() / tot})
    f = pd.DataFrame(rows)
    return f if len(f) >= MIN_TEAMS else None


def apply(prior: dict, season: int) -> dict:
    """Shift each team's prior offense by the roster-turnover adjustment (centered so the average team is unchanged)."""
    if config.IS_NFL or not prior:
        return prior
    f = features(season)
    if f is None:
        return prior
    f = f.set_index("team")
    mr, mt = f.ret.mean(), f.tin.mean()
    out = {}
    for t, v in prior.items():
        if t in f.index:
            sh = STRENGTH * (COEF_RET * (f.at[t, "ret"] - mr) + COEF_TIN * (f.at[t, "tin"] - mt))
            out[t] = (v[0] + sh, v[1])
        else:
            out[t] = v
    return out
