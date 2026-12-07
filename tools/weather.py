"""Historical game-time weather for football games, from Open-Meteo's free archive (no key, no account).

ESPN keeps weather only for games that haven't been played, so this fills in what the weather actually was:
temperature, wind, gusts, precipitation and snowfall at the game's city for the three hours from kickoff.
Only the city name, a date range and the kickoff hours are sent; nothing about the site or its owner.

  python -m tools.weather            (nfl and college football)   -> data/<league>/weather.csv

Dome games are marked indoor and left blank. Where ESPN didn't say whether a stadium is covered, known NFL domes
and roofs are filled in from the list below (retractable roofs count as indoor: they are normally closed in bad weather).
Games are skipped, not guessed, if a city can't be located.
"""
from __future__ import annotations

import glob
import os
import sys
import time

import numpy as np
import pandas as pd
import requests

ROOT = "data"
GEO = "https://geocoding-api.open-meteo.com/v1/search"
ARCH = "https://archive-api.open-meteo.com/v1/archive"
STATES = {"AL": "Alabama", "AK": "Alaska", "AZ": "Arizona", "AR": "Arkansas", "CA": "California", "CO": "Colorado", "CT": "Connecticut",
          "DE": "Delaware", "DC": "District of Columbia", "FL": "Florida", "GA": "Georgia", "HI": "Hawaii", "ID": "Idaho", "IL": "Illinois",
          "IN": "Indiana", "IA": "Iowa", "KS": "Kansas", "KY": "Kentucky", "LA": "Louisiana", "ME": "Maine", "MD": "Maryland",
          "MA": "Massachusetts", "MI": "Michigan", "MN": "Minnesota", "MS": "Mississippi", "MO": "Missouri", "MT": "Montana",
          "NE": "Nebraska", "NV": "Nevada", "NH": "New Hampshire", "NJ": "New Jersey", "NM": "New Mexico", "NY": "New York",
          "NC": "North Carolina", "ND": "North Dakota", "OH": "Ohio", "OK": "Oklahoma", "OR": "Oregon", "PA": "Pennsylvania",
          "RI": "Rhode Island", "SC": "South Carolina", "SD": "South Dakota", "TN": "Tennessee", "TX": "Texas", "UT": "Utah",
          "VT": "Vermont", "VA": "Virginia", "WA": "Washington", "WV": "West Virginia", "WI": "Wisconsin", "WY": "Wyoming"}
NFL_ROOFS = {("Detroit", "MI"), ("Minneapolis", "MN"), ("Indianapolis", "IN"), ("New Orleans", "LA"), ("Atlanta", "GA"), ("Houston", "TX"),
             ("Arlington", "TX"), ("Glendale", "AZ"), ("Inglewood", "CA"), ("Las Vegas", "NV")}
MAX_SECONDS = 240   # wall-clock cap: weather must never hold up the site; leftover games wait for the next run
BUDGET = 7000   # Open-Meteo's free tier is ~10,000 weighted calls a day; a call costs about days/28. Leftover games wait for the next run.
COLS = ["game_id", "temp", "wind", "gust", "precip", "snow", "indoor"]
_SESSION = requests.Session()


def _get(url, params, tries=4):
    for k in range(tries):
        try:
            r = _SESSION.get(url, params=params, timeout=45)
            if r.status_code == 200:
                return r.json()
            if r.status_code == 429:
                time.sleep(20 * (k + 1))
        except requests.RequestException:
            time.sleep(3 * (k + 1))
    return None


def locate(city: str, state: str):
    j = _get(GEO, {"name": city, "count": 10, "country_code": "US", "language": "en", "format": "json"})
    for h in (j or {}).get("results", []):
        if h.get("admin1") == STATES.get(state, state):
            return h["latitude"], h["longitude"]
    return None


def games(league: str) -> pd.DataFrame:
    rows = []
    for f in glob.glob(f"{ROOT}/{league}/20*/games/*.csv"):
        if os.path.getsize(f) > 40:
            rows.append(pd.read_csv(f, dtype={"game_id": str}))
    g = pd.concat(rows).drop_duplicates("game_id", keep="last")
    g = g[g.completed.astype(str).str.lower().eq("true") & g.city.notna() & g.start.notna()].copy()
    g["kick"] = pd.to_datetime(g.start, utc=True)
    return g


def run(league: str) -> None:
    out = f"{ROOT}/{league}/weather.csv"
    have = pd.read_csv(out, dtype={"game_id": str}) if os.path.exists(out) else pd.DataFrame(columns=COLS)
    g = games(league)
    g = g[~g.game_id.isin(have.game_id)]
    if league == "nfl":
        roof = [(c, s) in NFL_ROOFS for c, s in zip(g.city, g.state)]
        g["indoor"] = g.get("indoor", pd.Series(False, index=g.index)).fillna(False).astype(bool) | pd.Series(roof, index=g.index)
    else:
        g["indoor"] = g.get("indoor", pd.Series(False, index=g.index)).fillna(False).astype(bool)
    rows = [{"game_id": r.game_id, "temp": np.nan, "wind": np.nan, "gust": np.nan, "precip": np.nan, "snow": np.nan, "indoor": True}
            for r in g[g.indoor].itertuples()]
    outdoor = g[~g.indoor]
    coords: dict = {}
    spent = 0.0
    t0 = time.time()
    for (city, state), grp in outdoor.groupby(["city", "state"]):
        if time.time() - t0 > MAX_SECONDS:
            break
        if (city, state) not in coords:
            coords[(city, state)] = locate(city, state)
            time.sleep(0.15)
        xy = coords[(city, state)]
        if not xy:
            continue
        d0, d1 = grp.kick.min().date().isoformat(), grp.kick.max().date().isoformat()
        cost = max(1.0, ((grp.kick.max() - grp.kick.min()).days + 2) / 28)
        if spent + cost > BUDGET:
            break
        spent += cost
        j = _get(ARCH, {"latitude": xy[0], "longitude": xy[1], "start_date": d0, "end_date": (pd.Timestamp(d1) + pd.Timedelta(days=1)).date().isoformat(),
                        "hourly": "temperature_2m,wind_speed_10m,wind_gusts_10m,precipitation,snowfall", "temperature_unit": "fahrenheit",
                        "wind_speed_unit": "mph", "precipitation_unit": "inch", "timezone": "UTC"})
        time.sleep(0.3)
        if not j or "hourly" not in j:
            continue
        h = pd.DataFrame(j["hourly"]); h["time"] = pd.to_datetime(h.time, utc=True)
        h = h.set_index("time")
        for r in grp.itertuples():
            w = h.loc[r.kick.floor("h"): r.kick.floor("h") + pd.Timedelta(hours=3)]
            if not len(w):
                continue
            rows.append({"game_id": r.game_id, "temp": w.temperature_2m.mean(), "wind": w.wind_speed_10m.mean(), "gust": w.wind_gusts_10m.max(),
                         "precip": w.precipitation.sum(), "snow": w.snowfall.sum(), "indoor": False})
    new = pd.DataFrame(rows, columns=COLS)
    if len(new):
        pd.concat([have, new]).drop_duplicates("game_id", keep="last").round(2).to_csv(out, index=False)
    print(f"{league}: {len(new)} games added ({int(new.indoor.sum()) if len(new) else 0} indoor), {len(g) - len(new)} skipped, {len(have)} already had")


if __name__ == "__main__":
    for lg in (sys.argv[1:] or ["nfl", "football"]):
        run(lg)
