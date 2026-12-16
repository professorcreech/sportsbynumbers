"""Weekly player-impact history for basketball player pages: site/<league>/data/player_trend.json
SBN_LEAGUE=<nba|ncaam> python -m tools.player_trend
Each point refits every player's impact on the stints played through that date (fixed shrinkage, same preseason carry as the live fit);
the last point is replaced by today's published impact. Only players with enough possessions get a line."""
from __future__ import annotations

import json
from datetime import date

import pandas as pd

from tools.trend import _dates


def main():
    from basketball import config, preseason, players, run
    season = config.season_for(date.today())
    tm, games, box, stints, prior, rosters = run.load(season)
    g = games[games.completed.astype(str).str.lower().eq("true")].sort_values("date")
    stints = stints.astype({"home_players": str, "away_players": str})
    _, info = preseason.build_prior(season, rosters, box)
    proj, cw = info.get("player_proj"), config.PLAYER_CARRY_WEIGHT
    live = {str(p["id"]): p for p in json.loads((config.SITE_DATA_DIR / "players.json").read_text())}
    cuts = [d for d in _dates(g.date.unique())[1:] if (g.date.astype(str) < d.strftime("%Y-%m-%d")).sum() >= 20]
    series = {}
    for k, d in enumerate(cuts):
        ids = set(g[g.date.astype(str) < d.strftime("%Y-%m-%d")].game_id)
        p = players.fit(stints[stints.game_id.isin(ids)], box[box.game_id.isin(ids)], config.PLAYER_LAMBDA, carry=proj, carry_weight=cw)
        for r in p.itertuples():
            if str(r.player_id) in live:
                series.setdefault(str(r.player_id), {})[k] = round(float(r.total), 2)
    out, n = {}, len(cuts)
    for pid, v in series.items():
        lp = live[pid]
        if lp["poss"] < (150 if config.IS_NBA else 200) or (n - 1) not in v:
            continue
        s = min(v)
        vals = [v.get(i, v[s]) for i in range(s, n)]
        vals[-1] = lp["total"]
        out[pid] = {"s": s, "v": vals}
    (config.SITE_DATA_DIR / "player_trend.json").write_text(json.dumps({"dates": [d.strftime("%Y-%m-%d") for d in cuts], "p": out}, separators=(",", ":")))
    print(f"player trend {config.SITE_DATA_DIR.parent.name}: {len(out)} players x {n} weeks")


if __name__ == "__main__":
    main()
