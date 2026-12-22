"""NFL contract value vs. production -> site/nfl/data/value.json.

Contracts: OverTheCap data republished daily by nflverse (nflverse-data release "contracts").
Production: our shrunk player ratings (site/nfl/data/players.json): points of EPA added this season over a replacement-level player at the position.
Replacement level for a position = what the players paid close to the league minimum have actually produced there (volume-weighted).
Price of a point = spending above the minimum on rated players / points added above replacement.
A player below replacement level is valued at zero (a team can swap him out for the minimum), so surplus is never worse than minus his pay above the minimum.
"""
import json, sys, urllib.request
from pathlib import Path
import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parent.parent
URL = "https://github.com/nflverse/nflverse-data/releases/download/contracts/historical_contracts.parquet"
CACHE = Path("/tmp/nflverse/historical_contracts.parquet")
OUT_CSV = ROOT / "data" / "nfl" / "contracts_active.csv"
MIN_CAP = 1.0        # $M: roughly the league minimum; pay above it is what buys production
LOW_PAY = 1.5        # $M: players at or below this define replacement level
GAMES = 17


def load_contracts(season):
    CACHE.parent.mkdir(parents=True, exist_ok=True)
    if not CACHE.exists():
        req = urllib.request.Request(URL, headers={"User-Agent": "sportsbynumbers"})
        CACHE.write_bytes(urllib.request.urlopen(req, timeout=180).read())
    d = pd.read_parquet(CACHE)
    a = d[(d.is_active == True) & d.gsis_id.notna()].sort_values("year_signed").drop_duplicates("gsis_id", keep="last")
    rows = []
    for r in a.itertuples():
        cap = None
        for h in (r.season_history if r.season_history is not None else []):
            if str(h.get("year")) == str(season) and h.get("cap_number") is not None:
                cap = float(h["cap_number"])
        rows.append({"gsis_id": r.gsis_id, "player": r.player, "otc_pos": r.position, "otc_team": r.team, "year_signed": int(r.year_signed),
                     "years": None if pd.isna(r.years) else float(r.years), "value": r.value, "apy": r.apy, "guaranteed": r.guaranteed, "cap": cap})
    c = pd.DataFrame(rows)
    OUT_CSV.parent.mkdir(parents=True, exist_ok=True)
    c.to_csv(OUT_CSV, index=False)
    return c


def main():
    P = json.loads((ROOT / "site/nfl/data/players.json").read_text())
    season = int(P["through"])
    teams = json.loads((ROOT / "site/nfl/data/teams.json").read_text())
    tid = {t["abbr"]: t["id"] for t in teams}
    for a, b in (("LA", "LAR"), ("LAR", "LA"), ("WSH", "WAS"), ("WAS", "WSH"), ("JAC", "JAX"), ("JAX", "JAC")):
        if a not in tid and b in tid:
            tid[a] = tid[b]
    games = {t["id"]: max(1, t["w"] + t["l"] + (t.get("t") or 0)) for t in teams}
    C = load_contracts(season).set_index("gsis_id")
    rows = []
    for pos, lst in P["groups"].items():
        tier = P["meta"][pos]["tier"]
        for r in lst:
            vol = sum((c.get("n_now") or 0) for c in r["comps"])
            if r["id"] not in C.index or r["team"] not in tid:
                continue
            c = C.loc[r["id"]]
            if pd.isna(c.cap) or vol <= 0:
                continue
            thru = int(c.year_signed + (c.years or 1) - 1)
            rows.append({"id": r["id"], "name": r["name"], "pos": pos, "team": tid[r["team"]], "tier": tier, "rating": r["rating"], "lo": r["lo"], "hi": r["hi"],
                         "vol": int(vol), "pts": r["pts"], "cap": round(float(c.cap), 2),
                         "apy": None if pd.isna(c.apy) else round(float(c.apy), 2), "guar": None if pd.isna(c.guaranteed) else round(float(c.guaranteed), 1),
                         "total": None if pd.isna(c.value) else round(float(c.value), 1), "signed": int(c.year_signed), "thru": thru})
    df = pd.DataFrame(rows)
    # replacement level by position: volume-weighted rating of near-minimum-paid players
    repl = {}
    for pos, g in df.groupby("pos"):
        low = g[g.cap <= LOW_PAY]
        if len(low) >= 6 and low.vol.sum() > 0:
            repl[pos] = float(np.average(low.rating, weights=low.vol))
        else:
            repl[pos] = float(g.rating.quantile(0.25))
    df["repl"] = df.pos.map(repl)
    df["vorp"] = (df.rating - df.repl) / 100 * df.vol                  # EPA points over replacement, season to date
    df["pace"] = df.vorp * GAMES / df.team.map(games)                  # full-season pace
    paid = (df.cap - MIN_CAP).clip(lower=0).sum()
    per_pt = paid / df.pace.clip(lower=0).sum()
    df["surplus"] = df.pace.clip(lower=0) * per_pt - (df.cap - MIN_CAP).clip(lower=0)   # below replacement level is worth zero: the team could swap him out for the minimum
    teams_v = []
    for t, g in df.groupby("team"):
        pos_pace = g.pace.clip(lower=0).sum()
        teams_v.append({"id": t, "payroll": round(float(g.cap.sum()), 1), "pace": round(float(g.pace.sum()), 1), "n": len(g),
                        "per_pt": round(float((g.cap - MIN_CAP).clip(lower=0).sum() / pos_pace), 2) if pos_pace > 0 else None,
                        "surplus": round(float(g.surplus.sum()), 1)})
    players = [{**{k: r[k] for k in ("id", "name", "pos", "team", "tier", "cap", "apy", "guar", "total", "signed", "thru", "vol")},
                "rating": round(r.rating, 2), "repl": round(r.repl, 2), "pace": round(float(r.pace), 1), "surplus": round(float(r.surplus), 1)} for _, r in df.iterrows()]
    out = {"season": season, "updated": P["updated"], "unit": "$M", "per_pt": round(float(per_pt), 3), "min_cap": MIN_CAP, "games": GAMES,
           "replacement": {k: round(v, 2) for k, v in repl.items()}, "tiers": {k: v["tier"] for k, v in P["meta"].items()},
           "labels": {k: v["label"] for k, v in P["meta"].items()}, "players": players, "teams": teams_v,
           "source": "OverTheCap contract data via nflverse"}
    (ROOT / "site/nfl/data/value.json").write_text(json.dumps(out, separators=(",", ":")))
    print(f"{len(players)} players with contracts and ratings; ${per_pt:.2f}M per EPA point over replacement; replacement:", out["replacement"])
    s = df.sort_values("surplus", ascending=False)
    print("best:", [(r.name, r.pos, r.cap, round(r.pace, 1), round(r.surplus, 1)) for r in s.head(8).itertuples()])
    print("worst:", [(r.name, r.pos, r.cap, round(r.pace, 1), round(r.surplus, 1)) for r in s.tail(8).itertuples()])


if __name__ == "__main__":
    main()
