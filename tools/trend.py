"""Weekly rating history per team for the team-page trend chart: site/<league>/data/trend.json
SBN_LEAGUE=<nfl|ncaaf|nba|ncaam> python -m tools.trend --engine <football|basketball>
Each point is the model refit on games through that date (walk-forward; basketball uses last season's results as its prior).
The last point is replaced by today's published rating so the line ends where the Teams table says it does."""
from __future__ import annotations

import argparse
import json
from datetime import date, timedelta

import pandas as pd

from tools.replay import _games


def _dates(days):
    days = sorted(days)
    out, last = [], None
    for d in days:
        d = pd.Timestamp(d)
        if last is None or (d - last).days >= 7:
            out.append(d); last = d
    return out


def football():
    from football import config, run, teams
    season = config.season_for(date.today())
    tm = pd.read_csv(config.DATA_DIR / str(season) / "teams.csv", dtype={"team_id": str})
    g = _games(config.DATA_DIR / str(season) / "games").sort_values("date")
    prior = run.prior_for(season)
    cuts = _dates(g.date.unique())[1:]
    out = {}
    for d in cuts:
        m = teams.fit(g[g.date.astype(str) < d.strftime("%Y-%m-%d")], tm, prior, as_of=d.date() - timedelta(days=1))
        for t, i in m["idx"].items():
            out.setdefault(t, []).append(round(float(m["O"][i] - m["D"][i]), 2))
    return config.SITE_DATA_DIR, [d.strftime("%Y-%m-%d") for d in cuts], out


def basketball():
    from basketball import config, run, teams
    season = config.season_for(date.today())
    tm, games, box, _, prior, _ = run.load(season)
    g = games[games.completed.astype(str).str.lower().eq("true")].sort_values("date")
    pn = teams.prior_from_last_season(prior, tm.team_id.tolist()) if prior is not None else {}
    cuts = [d for d in _dates(g.date.unique())[1:] if (g.date.astype(str) < d.strftime("%Y-%m-%d")).sum() >= 20]
    out = {}
    for d in cuts:
        b = g[g.date.astype(str) < d.strftime("%Y-%m-%d")]
        m = teams.fit(b, box[box.game_id.isin(b.game_id)], tm, pn, as_of=d.date() - timedelta(days=1))
        for r in m["table"].itertuples():
            out.setdefault(str(r.team_id), []).append(round(float(r.net), 1))
    return config.SITE_DATA_DIR, [d.strftime("%Y-%m-%d") for d in cuts], out


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--engine", choices=["basketball", "football"], required=True)
    a = ap.parse_args()
    site, dates, series = (basketball if a.engine == "basketball" else football)()
    live = {str(t["id"]): t["net"] for t in json.loads((site / "teams.json").read_text())}
    keep = {}
    for t, v in series.items():
        if t in live and len(v) == len(dates):
            keep[t] = v[:-1] + [live[t]]
    (site / "trend.json").write_text(json.dumps({"dates": dates, "t": keep}, separators=(",", ":")))
    print(f"trend {site.parent.name}: {len(keep)} teams x {len(dates)} weeks")


if __name__ == "__main__":
    main()
